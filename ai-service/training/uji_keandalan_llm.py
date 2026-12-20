"""Mengukur keandalan model Gemini untuk layanan AI: berapa persen panggilan berhasil, dan berapa lama.

Latar belakang: uji RAG Tahap 3 (17 Des 21.40-22.00 WIB) mencatat 35-38% panggilan Gemini gagal, kebanyakan HTTP 503
dan sisanya batas waktu 8 detik. Skrip ini membandingkan beberapa model pada jam yang sama, dengan pengaturan yang sama
seperti layanan, supaya pilihan LLM_MODEL (dan LLM_MODEL_CADANGAN) didasarkan pada data.

Cara kerja:
- Setiap permintaan dikirim lewat LLMClient.write (app/llm_client.py), jadi batas waktu LLM_TIMEOUT_SECONDS,
  LLM_THINKING, temperature, LLM_MODEL_CADANGAN, LLM_HEDGE_SECONDS, dan aturan percobaan kedua sama persis dengan
  layanan.
- Isinya prompt ringkasan penjualan seperti app/ringkasan.py (ATURAN_RINGKASAN + siapkan_fakta), dengan fakta contoh
  yang dikarang (bukan data toko), supaya ukuran permintaan sama dengan ringkasan sungguhan.
- Jeda antarpermintaan 1 detik (bisa diubah dengan --jeda).
- Yang dicatat per panggilan hanya kategori, detik, jumlah percobaan, model, alasan percobaan kedua (server, kuota,
  atau lambat; masing-masing dihitung di kolom sendiri), dan percobaan yang menang. Isi prompt dan jawaban tidak
  dicatat.
- Model yang menolak pengaturan (kategori konfigurasi, misalnya thinking tidak didukung) dihentikan setelah panggilan
  pertama dan dicatat apa adanya; pengaturannya tidak diubah.
- Mode pembanding (--banding): untuk setiap model, permintaan berselang-seling antara tanpa hedging
  (LLM_HEDGE_SECONDS=0) dan dengan hedging (--hedge, bawaan 3,5 detik), supaya kedua mode mengalami beban server yang
  sebanding. Kedua mode memakai satu klien Gemini (koneksi yang sama). n berlaku per mode.

Butuh LLM_API_KEY di .env. Satu model = n panggilan LLM (bawaan 20), dan setiap panggilan paling banyak dua permintaan
ke Gemini. Mode pembanding: 2n panggilan per model.

Jalankan dari folder ai-service:
    python training/uji_keandalan_llm.py --daftar
    python training/uji_keandalan_llm.py                                   # model LLM_MODEL, n = 20
    python training/uji_keandalan_llm.py --model gemini-a gemini-b --n 20
    python training/uji_keandalan_llm.py --banding --n 30                  # tanpa vs dengan hedging, n = 30 per mode
Hasil DITAMBAHKAN ke bawah training/hasil_keandalan_llm.md, supaya hasil dari jam yang berbeda bisa dibandingkan.
"""
import argparse
import asyncio
import json
import statistics
import sys
import time
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

AI_SERVICE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AI_SERVICE))

from app.config import settings  # noqa: E402
from app.llm_client import LLMClient  # noqa: E402
from app.periods import WIB, now_wib  # noqa: E402
from app.ringkasan import ATURAN_RINGKASAN, siapkan_fakta  # noqa: E402
from app.schemas import BranchSales, SalesFacts, SummaryData, SummaryPeriod, TopProduct  # noqa: E402

LAPORAN = AI_SERVICE / "training" / "hasil_keandalan_llm.md"
KATEGORI = ("ok", "server", "lambat", "kuota", "konfigurasi", "jaringan", "kosong")
BULAN = ("Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des")


# ---------- Isi permintaan: ringkasan penjualan dengan fakta karangan ----------

def permintaan_contoh() -> tuple[str, str]:
    """(system_instruction, content) persis seperti tulis_ringkasan di app/ringkasan.py. Semua angka dan nama dikarang."""
    kemarin = datetime(2026, 12, 16, tzinfo=WIB)
    data = SummaryData(
        type="sales",
        period=SummaryPeriod(name="kemarin", from_=kemarin, to=kemarin + timedelta(days=1) - timedelta(milliseconds=1)),
        facts=SalesFacts(
            transactions=64, total_items=213, revenue=2_486_500, revenue_change_pct=-6.4,
            top_products=[TopProduct(sku="CTH-1", name="Produk contoh A 1 kg", qty=27),
                          TopProduct(sku="CTH-2", name="Produk contoh B 500 ml", qty=19),
                          TopProduct(sku="CTH-3", name="Produk contoh C sachet", qty=16)],
            by_branch={"alfiamart1": BranchSales(revenue=1_402_000, total_items=118),
                       "alfiamart2": BranchSales(revenue=1_084_500, total_items=95)},
        ),
        text="-",
        generated_at=kemarin + timedelta(days=1),
    )
    fakta, _, tugas = siapkan_fakta(data)
    return ATURAN_RINGKASAN, f"DATA:\n{json.dumps(fakta, ensure_ascii=False, indent=2)}\n\n{tugas}"


# ---------- Daftar model ----------

async def daftar_model() -> list[str]:
    """Model yang tersedia untuk kunci ini, mendukung generateContent, dan namanya memuat "flash".

    Memakai client milik LLMClient, supaya hanya app/llm_client.py yang meng-import google.genai.
    """
    llm = LLMClient(settings.llm_api_key, settings.llm_model)
    nama = []
    try:
        async for m in await llm._client.aio.models.list(config={"page_size": 100}):
            aksi = m.supported_actions or []
            if "generateContent" in aksi and "flash" in (m.name or ""):
                nama.append(m.name.removeprefix("models/"))
    finally:
        await llm.aclose()
    return sorted(nama)


# ---------- Pengukuran ----------

def buat_klien(model: str, hedge_s: float | None = None, client: Any = None) -> LLMClient:
    """LLMClient dengan pengaturan layanan (termasuk LLM_MODEL_CADANGAN).

    hedge_s None = LLM_HEDGE_SECONDS dari .env. client diisi untuk berbagi klien Gemini (koneksi) antarmode.
    """
    return LLMClient(settings.llm_api_key, model, settings.llm_thinking, settings.llm_timeout_s, client=client,
                     model_cadangan=settings.llm_model_cadangan,
                     hedge_s=settings.llm_hedge_s if hedge_s is None else hedge_s)


def _angka(x: float) -> str:
    return f"{x:g}".replace(".", ",")


def label_mode(model: str, hedge_s: float) -> str:
    return f"{model}, tanpa hedging" if hedge_s == 0 else f"{model}, hedging {_angka(hedge_s)} s"


async def panggil(llm: LLMClient, label: str, i: int, n: int, aturan: str, isi: str) -> dict:
    """Satu panggilan write(). Yang dicatat hanya angka dan kategori, tanpa isi prompt atau jawaban."""
    mulai = time.perf_counter()
    hasil = await llm.write(aturan, isi, trace=f"uji-keandalan-{i}")
    detik = time.perf_counter() - mulai
    p = {"kategori": hasil.category, "detik": detik, "percobaan": hasil.percobaan, "model": hasil.model,
         "menang": hasil.menang, "alasan": hasil.alasan}
    kedua = f"  percobaan 2 karena {hasil.alasan}" if hasil.alasan else ""
    print(f"  {label:<44} {i:>3}/{n}  {p['kategori']:<12} {detik:5.2f} s  menang={p['menang']}{kedua}")
    return p


def berhenti_konfigurasi(label: str, panggilan: list[dict]) -> bool:
    """Model yang menolak pengaturan sejak awal dihentikan; pengaturannya tidak diubah."""
    if panggilan[-1]["kategori"] == "konfigurasi" and not any(x["kategori"] == "ok" for x in panggilan):
        print(f"  {label}: kategori konfigurasi, dihentikan (pesan Google ada di log di atas)")
        return True
    return False


async def ukur(model: str, n: int, jeda: float, aturan: str, isi: str) -> list[dict]:
    llm = buat_klien(model)
    panggilan = []
    try:
        for i in range(1, n + 1):
            panggilan.append(await panggil(llm, model, i, n, aturan, isi))
            if berhenti_konfigurasi(model, panggilan):
                break
            if i < n:
                await asyncio.sleep(jeda)
    finally:
        await llm.aclose()
    return panggilan


async def ukur_banding(model: str, n: int, jeda: float, hedge_s: float, aturan: str,
                       isi: str) -> tuple[list[dict], list[dict]]:
    """Berselang-seling: tanpa hedging, dengan hedging, tanpa, dengan, ... sampai n panggilan per mode.

    Kedua mode memakai satu klien Gemini, jadi perbedaannya hanya LLM_HEDGE_SECONDS.
    """
    tanpa = buat_klien(model, hedge_s=0.0)
    dengan = buat_klien(model, hedge_s=hedge_s, client=tanpa._client)
    mode = [(label_mode(model, 0.0), tanpa, []), (label_mode(model, hedge_s), dengan, [])]
    try:
        for i in range(1, n + 1):
            for urutan, (label, llm, panggilan) in enumerate(mode):
                panggilan.append(await panggil(llm, label, i, n, aturan, isi))
                if berhenti_konfigurasi(label, panggilan):
                    return mode[0][2], mode[1][2]
                if i < n or urutan < len(mode) - 1:
                    await asyncio.sleep(jeda)
    finally:
        await tanpa.aclose()   # cukup sekali: kedua mode berbagi klien Gemini
    return mode[0][2], mode[1][2]


def p90(x: list[float]) -> float:
    """Persentil 90 dengan interpolasi linear (sama dengan numpy.percentile)."""
    return statistics.quantiles(x, n=10, method="inclusive")[-1] if len(x) > 1 else x[0]


def ringkas(label: str, n: int, panggilan: list[dict]) -> dict:
    hitung = Counter(p["kategori"] for p in panggilan)
    detik_ok = [p["detik"] for p in panggilan if p["kategori"] == "ok"]
    alasan = Counter(p["alasan"] for p in panggilan if p["alasan"])
    menang = Counter(p["menang"] for p in panggilan if p["menang"])
    return {
        "label": label, "n": n, "dikirim": len(panggilan),
        "persen_ok": 100 * hitung["ok"] / len(panggilan) if panggilan else 0.0,
        "hitung": hitung,
        "median": statistics.median(detik_ok) if detik_ok else None,
        "p90": p90(detik_ok) if detik_ok else None,
        "maks": max(detik_ok) if detik_ok else None,
        "kedua_server": alasan["server"], "kedua_kuota": alasan["kuota"], "kedua_lambat": alasan["lambat"],
        "menang_1": menang[1], "menang_2": menang[2],
    }


def _detik(x: float | None) -> str:
    return "-" if x is None else f"{x:.2f}".replace(".", ",")


def tulis(mulai: datetime, selesai: datetime, args: argparse.Namespace, isi: str, hasil: list[dict]) -> None:
    contoh = buat_klien(settings.llm_model)
    cadangan = settings.llm_model_cadangan or "(kosong: model yang sama)"
    model = ", ".join(args.model)
    if args.banding:
        cakupan = (f"- Mode pembanding: {model}. Permintaan berselang-seling tanpa hedging (LLM_HEDGE_SECONDS=0) dan "
                   f"dengan hedging ({_angka(args.hedge)} detik), satu klien Gemini untuk kedua mode; n = {args.n} "
                   f"per mode, jeda {_angka(args.jeda)} detik.")
    else:
        hedging = (f"hedging {_angka(settings.llm_hedge_s)} detik" if settings.llm_hedge_s else
                   "hedging mati (LLM_HEDGE_SECONDS=0)")
        cakupan = f"- Model: {model}; n = {args.n} per model, jeda {_angka(args.jeda)} detik, {hedging}."
    baris = [
        f"## {mulai.day} {BULAN[mulai.month - 1]} {mulai.year} {mulai:%H.%M}-{selesai:%H.%M} WIB\n",
        cakupan,
        f"- Pengaturan: LLM_THINKING={settings.llm_thinking or '(kosong)'}, LLM_TIMEOUT_SECONDS="
        f"{settings.llm_timeout_s:g}, temperature {contoh._config('x', 1).temperature:g} (dari kode), "
        f"max_output_tokens 512.",
        f"- Isi: prompt ringkasan penjualan {len(ATURAN_RINGKASAN) + len(isi)} karakter (fakta karangan).",
        f"- Percobaan kedua (P2) memakai model {cadangan}. Dimulai karena error server (sisa waktu minimal 2,5 detik); "
        "bila model cadangan diisi dan berbeda dari model yang diukur, juga karena kuota (HTTP 429, aturan sisa waktu "
        "yang sama) dan, bila hedging aktif, karena percobaan pertama (P1) belum selesai setelah LLM_HEDGE_SECONDS.",
        "",
        "| Model / mode | Berhasil | " + " | ".join(KATEGORI[1:])
        + " | P2 karena server | P2 karena kuota | P2 karena lambat | Menang P1 | Menang P2 | Median (s) | P90 (s) | "
        "Maks (s) |",
        "|---|---:|" + "---:|" * (len(KATEGORI) - 1) + "---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for h in hasil:
        dihentikan = f" (dihentikan setelah {h['dikirim']})" if h["dikirim"] < h["n"] else ""
        baris.append(
            f"| {h['label']}{dihentikan} | {h['persen_ok']:.0f}% ({h['hitung']['ok']}/{h['dikirim']}) | "
            + " | ".join(str(h["hitung"][k]) for k in KATEGORI[1:])
            + f" | {h['kedua_server']} | {h['kedua_kuota']} | {h['kedua_lambat']} | "
            f"{h['menang_1']} | {h['menang_2']} | {_detik(h['median'])} | {_detik(h['p90'])} | {_detik(h['maks'])} |")
    baris.append("\nKategori adalah hasil akhir per panggilan (setelah percobaan kedua bila ada). Waktu dihitung dari "
                 "panggilan yang berhasil saja, dari awal panggilan sampai jawaban dipakai.\n")

    awal = "" if LAPORAN.exists() else (
        "# Hasil uji keandalan LLM\n\nDibuat oleh `training/uji_keandalan_llm.py`. Setiap kali skrip dijalankan, "
        "hasilnya ditambahkan di bawah.\n\n")
    with LAPORAN.open("a", encoding="utf-8") as f:
        f.write(awal + "\n".join(baris) + "\n")
    print(f"Hasil ditambahkan ke {LAPORAN}")


async def utama(args: argparse.Namespace) -> None:
    if args.daftar:
        for nama in await daftar_model():
            print(nama)
        return
    aturan, isi = permintaan_contoh()
    mulai = now_wib()
    hasil = []
    for model in args.model:
        if args.banding:
            print(f"Membandingkan {model}: tanpa hedging dan hedging {_angka(args.hedge)} detik, berselang-seling ...")
            tanpa, dengan = await ukur_banding(model, args.n, args.jeda, args.hedge, aturan, isi)
            hasil += [ringkas(label_mode(model, 0.0), args.n, tanpa),
                      ringkas(label_mode(model, args.hedge), args.n, dengan)]
        else:
            print(f"Mengukur {model} ...")
            hasil.append(ringkas(model, args.n, await ukur(model, args.n, args.jeda, aturan, isi)))
    selesai = now_wib()
    for h in hasil:
        print(f"{h['label']}: berhasil {h['persen_ok']:.0f}%, kategori {dict(h['hitung'])}, "
              f"P2 server {h['kedua_server']}, P2 kuota {h['kedua_kuota']}, P2 lambat {h['kedua_lambat']}, "
              f"menang P1 {h['menang_1']}, menang P2 {h['menang_2']}, "
              f"median {_detik(h['median'])} s, p90 {_detik(h['p90'])} s, maks {_detik(h['maks'])} s")
    tulis(mulai, selesai, args, isi, hasil)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--daftar", action="store_true", help="tampilkan model flash yang mendukung generateContent")
    ap.add_argument("--model", nargs="+", default=[settings.llm_model], help="model yang diukur (bawaan LLM_MODEL)")
    ap.add_argument("--n", type=int, default=20, help="jumlah panggilan per model, atau per mode dengan --banding "
                                                      "(bawaan 20)")
    ap.add_argument("--jeda", type=float, default=1.0, help="jeda antarpanggilan dalam detik (bawaan 1)")
    ap.add_argument("--banding", action="store_true",
                    help="bandingkan tanpa hedging (LLM_HEDGE_SECONDS=0) dan dengan hedging, berselang-seling")
    ap.add_argument("--hedge", type=float, default=3.5, help="LLM_HEDGE_SECONDS untuk mode dengan hedging (bawaan 3,5)")
    args = ap.parse_args()
    if not settings.llm_api_key:
        raise SystemExit("LLM_API_KEY di .env masih kosong.")
    if args.n < 1:
        raise SystemExit("--n minimal 1")
    if args.banding and not 0 < args.hedge < settings.llm_timeout_s:
        raise SystemExit("--hedge harus lebih dari 0 dan lebih kecil dari LLM_TIMEOUT_SECONDS")
    asyncio.run(utama(args))


if __name__ == "__main__":
    main()
