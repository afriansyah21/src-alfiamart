"""Mengukur keandalan model Gemini untuk layanan AI: berapa persen panggilan berhasil, dan berapa lama.

Latar belakang: uji RAG Tahap 3 (17 Des 21.40-22.00 WIB) mencatat 35-38% panggilan Gemini gagal, kebanyakan HTTP 503
dan sisanya batas waktu 8 detik. Skrip ini membandingkan beberapa model pada jam yang sama, dengan pengaturan yang sama
seperti layanan, supaya pilihan LLM_MODEL (dan LLM_MODEL_CADANGAN) didasarkan pada data.

Cara kerja:
- Setiap permintaan dikirim lewat LLMClient.write (app/llm_client.py), jadi batas waktu LLM_TIMEOUT_SECONDS,
  LLM_THINKING, temperature, dan aturan percobaan ulang sama persis dengan layanan.
- Isinya prompt ringkasan penjualan seperti app/ringkasan.py (ATURAN_RINGKASAN + siapkan_fakta), dengan fakta contoh
  yang dikarang (bukan data toko), supaya ukuran permintaan sama dengan ringkasan sungguhan.
- Jeda antarpermintaan 1 detik (bisa diubah dengan --jeda).
- Yang dicatat per panggilan hanya kategori, detik, jumlah percobaan, dan model. Isi prompt dan jawaban tidak dicatat.
- Model yang menolak pengaturan (kategori konfigurasi, misalnya thinking tidak didukung) dihentikan setelah panggilan
  pertama dan dicatat apa adanya; pengaturannya tidak diubah.

Butuh LLM_API_KEY di .env. Satu model = n panggilan LLM (bawaan 20); bila ulang-sekali aktif, paling banyak 2n.

Jalankan dari folder ai-service:
    python training/uji_keandalan_llm.py --daftar
    python training/uji_keandalan_llm.py                                   # model LLM_MODEL, n = 20
    python training/uji_keandalan_llm.py --model gemini-a gemini-b --n 20
Hasil DITAMBAHKAN ke bawah training/hasil_keandalan_llm.md, supaya hasil dari jam yang berbeda bisa dibandingkan.
"""
import argparse
import asyncio
import inspect
import json
import statistics
import sys
import time
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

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

def buat_klien(model: str) -> LLMClient:
    """LLMClient dengan pengaturan layanan. LLM_MODEL_CADANGAN ikut dipasang bila LLMClient mendukungnya."""
    kwargs = {}
    if "model_cadangan" in inspect.signature(LLMClient).parameters:
        kwargs["model_cadangan"] = getattr(settings, "llm_model_cadangan", "")
    return LLMClient(settings.llm_api_key, model, settings.llm_thinking, settings.llm_timeout_s, **kwargs)


async def ukur(model: str, n: int, jeda: float, aturan: str, isi: str) -> list[dict]:
    llm = buat_klien(model)
    panggilan = []
    try:
        for i in range(1, n + 1):
            mulai = time.perf_counter()
            hasil = await llm.write(aturan, isi, trace=f"uji-keandalan-{i}")
            detik = time.perf_counter() - mulai
            p = {"kategori": hasil.category, "detik": detik,
                 "percobaan": getattr(hasil, "percobaan", 1), "model": getattr(hasil, "model", model)}
            panggilan.append(p)
            print(f"  {model:<32} {i:>3}/{n}  {p['kategori']:<12} {detik:5.2f} s  percobaan={p['percobaan']}")
            if hasil.category == "konfigurasi" and not any(x["kategori"] == "ok" for x in panggilan):
                print(f"  {model}: kategori konfigurasi, model ini dihentikan (pesan Google ada di log di atas)")
                break
            if i < n:
                await asyncio.sleep(jeda)
    finally:
        await llm.aclose()
    return panggilan


def p90(x: list[float]) -> float:
    """Persentil 90 dengan interpolasi linear (sama dengan numpy.percentile)."""
    return statistics.quantiles(x, n=10, method="inclusive")[-1] if len(x) > 1 else x[0]


def ringkas(model: str, n: int, panggilan: list[dict]) -> dict:
    hitung = Counter(p["kategori"] for p in panggilan)
    detik_ok = [p["detik"] for p in panggilan if p["kategori"] == "ok"]
    diulang = [p for p in panggilan if p["percobaan"] > 1]
    return {
        "model": model, "n": n, "dikirim": len(panggilan),
        "persen_ok": 100 * hitung["ok"] / len(panggilan) if panggilan else 0.0,
        "hitung": hitung,
        "median": statistics.median(detik_ok) if detik_ok else None,
        "p90": p90(detik_ok) if detik_ok else None,
        "maks": max(detik_ok) if detik_ok else None,
        "diulang": len(diulang),
        "diulang_ok": sum(p["kategori"] == "ok" for p in diulang),
    }


def _detik(x: float | None) -> str:
    return "-" if x is None else f"{x:.2f}".replace(".", ",")


def tulis(mulai: datetime, selesai: datetime, n: int, jeda: float, isi: str, hasil: list[dict]) -> None:
    contoh = buat_klien(settings.llm_model)
    ulang = "model_cadangan" in inspect.signature(LLMClient).parameters
    cadangan = getattr(settings, "llm_model_cadangan", "") or "(kosong: model yang sama)"
    baris = [
        f"## {mulai.day} {BULAN[mulai.month - 1]} {mulai.year} {mulai:%H.%M}-{selesai:%H.%M} WIB\n",
        f"- Model: {', '.join(h['model'] for h in hasil)}; n = {n} per model, jeda {jeda:g} detik.",
        f"- Pengaturan: LLM_THINKING={settings.llm_thinking or '(kosong)'}, LLM_TIMEOUT_SECONDS="
        f"{settings.llm_timeout_s:g}, temperature {contoh._config('x', 1).temperature:g} (dari kode), "
        f"max_output_tokens 512.",
        f"- Isi: prompt ringkasan penjualan {len(ATURAN_RINGKASAN) + len(isi)} karakter (fakta karangan).",
        "- Ulang-sekali untuk error server: " + (f"aktif, model percobaan kedua {cadangan}." if ulang else
                                                  "belum ada (LLMClient.write tanpa percobaan ulang)."),
        "",
        "| Model | Berhasil | " + " | ".join(KATEGORI[1:]) + " | Diulang (berhasil) | Median (s) | P90 (s) | Maks (s) |",
        "|---|---:|" + "---:|" * (len(KATEGORI) - 1) + "---:|---:|---:|---:|",
    ]
    for h in hasil:
        dihentikan = f" (dihentikan setelah {h['dikirim']})" if h["dikirim"] < h["n"] else ""
        baris.append(
            f"| {h['model']}{dihentikan} | {h['persen_ok']:.0f}% ({h['hitung']['ok']}/{h['dikirim']}) | "
            + " | ".join(str(h["hitung"][k]) for k in KATEGORI[1:])
            + f" | {h['diulang']} ({h['diulang_ok']}) | {_detik(h['median'])} | {_detik(h['p90'])} | "
            f"{_detik(h['maks'])} |")
    baris.append("\nWaktu dihitung dari panggilan yang berhasil saja, termasuk percobaan kedua bila ada.\n")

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
        print(f"Mengukur {model} ...")
        hasil.append(ringkas(model, args.n, await ukur(model, args.n, args.jeda, aturan, isi)))
    selesai = now_wib()
    for h in hasil:
        print(f"{h['model']}: berhasil {h['persen_ok']:.0f}%, kategori {dict(h['hitung'])}, "
              f"median {_detik(h['median'])} s, p90 {_detik(h['p90'])} s, maks {_detik(h['maks'])} s")
    tulis(mulai, selesai, args.n, args.jeda, isi, hasil)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--daftar", action="store_true", help="tampilkan model flash yang mendukung generateContent")
    ap.add_argument("--model", nargs="+", default=[settings.llm_model], help="model yang diukur (bawaan LLM_MODEL)")
    ap.add_argument("--n", type=int, default=20, help="jumlah permintaan per model (bawaan 20)")
    ap.add_argument("--jeda", type=float, default=1.0, help="jeda antarpermintaan dalam detik (bawaan 1)")
    args = ap.parse_args()
    if not settings.llm_api_key:
        raise SystemExit("LLM_API_KEY di .env masih kosong.")
    if args.n < 1:
        raise SystemExit("--n minimal 1")
    asyncio.run(utama(args))


if __name__ == "__main__":
    main()
