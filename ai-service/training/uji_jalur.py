"""Uji jalur chat: untuk setiap kalimat, jalur mana yang dipilih kode (app/chat_flow.py: tentukan_jalur).

Jalur dihitung dengan fungsi yang sama dengan layanan, memakai model intent asli (model/intent_model.joblib), tanpa
memanggil Gemini atau backend. Setiap kalimat punya kelompok dan jalur yang diharapkan:
- sapaan       : sapaan dan ucapan terima kasih; diharapkan dibalas tanpa model (jalur sapaan atau terima_kasih).
- penjualan    : pertanyaan penjualan dengan kalimat sehari-hari; diharapkan sampai ke cek_penjualan/analisis_bisnis.
- panduan      : pertanyaan cara memakai aplikasi; diharapkan sampai ke RAG (tanya_panduan, atau jaring pengaman RAG
                 saat model ragu). Termasuk 26 pertanyaan dapat-dijawab dari training/uji_rag.py, pertanyaan cara
                 dengan kata periode, dan pertanyaan cara yang ditebak intent lain (aturan cara).
- luar_konteks : bukan urusan toko (training/uji_luar_konteks.py) dan di luar FAQ (training/uji_rag.py); diharapkan
                 TIDAK dijawab sebagai urusan toko.
- produk       : tanya harga/stok dan ubah harga; diharapkan tetap tanya_produk atau ubah_harga.

Penolakan tanya_produk di handler (tidak ada produk yang cocok DAN tidak ada kata dagang) dinilai dengan produk data
contoh (SampleData), karena uji ini tidak mengambil katalog asli.

Jalankan dari folder ai-service:
    python training/uji_jalur.py --awal              # simpan hasil awal ke training/hasil_jalur_awal.json
    python training/uji_jalur.py                     # hasil ke training/hasil_jalur.md, dibandingkan dengan hasil awal
    RAG_ENABLED=true python training/uji_jalur.py --jawab --hanya 41,45 --jeda 4
        # jawaban sungguhan lewat build_chat_data untuk kalimat nomor ini yang sampai ke RAG (jaring pengaman RAG atau
        # tanya_panduan; paling banyak 8). Butuh LLM_API_KEY di .env; satu kalimat = 1 embedding + paling banyak
        # 1 panggilan LLM. Backend tidak pernah dipanggil (data contoh).

Hasil awal (`--awal`) dijalankan dengan kode SEBELUM sebuah perubahan jalur, lalu kode diubah dan skrip dijalankan
lagi tanpa `--awal`: kolom Sebelum di laporan berasal dari hasil awal itu.
"""
import argparse
import ast
import asyncio
import json
import os
import sys
from datetime import datetime
from pathlib import Path

AI_SERVICE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AI_SERVICE))

LAPORAN = AI_SERVICE / "training" / "hasil_jalur.md"
AWAL = AI_SERVICE / "training" / "hasil_jalur_awal.json"
MAKS_JAWAB = 8

SAPAAN = [
    ("halo", "sapaan"), ("hai", "sapaan"), ("halo bot", "sapaan"), ("selamat pagi", "sapaan"),
    ("pagi kak", "sapaan"), ("assalamualaikum", "sapaan"), ("permisi", "sapaan"), ("tes", "sapaan"),
    ("makasih", "terima_kasih"), ("terima kasih ya", "terima_kasih"), ("siang min", "sapaan"),
    ("hai bot!", "sapaan"), ("selamat malam pak", "sapaan"), ("makasih banyak kak", "terima_kasih"),
    ("oke makasih", "terima_kasih"),
]

# (kalimat, intent yang paling pas). Target kelompok: cek_penjualan ATAU analisis_bisnis.
PENJUALAN = [
    ("gimana penjualan kemarin?", "cek_penjualan"),
    ("laris apa aja minggu ini?", "cek_penjualan"),
    ("kemarin rame nggak?", "cek_penjualan"),
    ("hari ini dapet berapa?", "cek_penjualan"),
    ("omzet minggu lalu gimana", "cek_penjualan"),
    ("bulan ini jualan naik atau turun?", "analisis_bisnis"),
    ("produk paling laku bulan ini apa", "cek_penjualan"),
    ("cabang mana yang paling rame kemarin", "cek_penjualan"),
    ("pendapatan hari ini berapa", "cek_penjualan"),
    ("transaksi kemarin ada berapa", "cek_penjualan"),
    ("minggu ini lebih sepi dari minggu lalu ya?", "analisis_bisnis"),
    ("hari ini toko sepi ya?", "cek_penjualan"),
    ("pemasukan kemarin berapa ya", "cek_penjualan"),
    ("untung bulan lalu dapet berapa", "cek_penjualan"),
    ("kmrn yg paling laris apa", "cek_penjualan"),
    ("omset hari ini udah berapa", "cek_penjualan"),
    ("pagi kak, omzet kemarin berapa?", "cek_penjualan"),
    ("kenapa minggu ini penjualan turun?", "analisis_bisnis"),
    ("barang apa yang paling laku minggu lalu", "cek_penjualan"),
    ("jualan bulan ini dibanding bulan lalu gimana", "analisis_bisnis"),
    ("secara keseluruhan penjualan minggu ini gimana?", "cek_penjualan"),   # "secara" bukan penanda cara
]

# Variasi baru (bukan dari uji_rag.py) dan pertanyaan cara yang memuat kata periode.
PANDUAN_BARU = [
    "gimana cara nampilin qris ke pembeli?",
    "qris di kasir bisa diperbesar nggak?",
    "rekening bank buat transfer diatur di mana?",
    "kembalian muncul otomatis nggak di kasir?",
    "kalau uang pembeli kurang gimana?",
    "sku barang bisa diubah nggak?",
    "scan barcode di kasir gimana caranya",
    "barcode nggak kebaca di kasir kenapa?",
    "printer struk pakai yang ukuran berapa?",
    "struk nggak keluar pas simpan transaksi",
    "lupa password akun gimana?",
    "kenapa aku ke-logout sendiri?",
    "permisi, cara impor csv gimana?",
]
PANDUAN_PERIODE = [
    "cara batalin transaksi kemarin",
    "gimana cara cetak ulang struk transaksi kemarin?",
    "cara ekspor riwayat transaksi bulan lalu ke csv",
    "cara lihat transaksi hari ini di riwayat",
]
# Pertanyaan cara yang ditebak intent lain (aturan cara di tentukan_jalur).
PANDUAN_CARA = [
    "cara naikin harga telor",
    "cara cek stok barang di cabang 2",
    "caranya lihat omzet kemarin di dasbor?",
]

# (kalimat, intent yang diharapkan). Target: tidak berubah dari hasil awal.
PRODUK = [
    ("harga gula berapa?", "tanya_produk"),
    ("stok indomie masih ada?", "tanya_produk"),
    ("ubah harga gula pasir kuning jadi 18rb", "ubah_harga"),
    ("naikin harga telor 2rb", "ubah_harga"),
    ("batalin perubahan harga gula", "ubah_harga"),
    ("halo, harga gula berapa?", "tanya_produk"),
    ("brp harga beras 5 kg", "tanya_produk"),
    ("stok minyak goreng di cabang 2 sisa berapa", "tanya_produk"),
    ("ganti harga kopi sachet jd 1500", "ubah_harga"),
    ("turunin harga telur ayam jadi 28rb", "ubah_harga"),
    ("kembalikan harga telur ayam ke semula", "ubah_harga"),
    ("harga mi instan goreng sekarang berapa", "tanya_produk"),
    ("ubah harga gula pasir jadi Rp18,500", "ubah_harga"),
    ("cara naikin harga telor jadi 30rb", "ubah_harga"),          # pertanyaan cara dengan nominal harga
    ("cara ubah harga gula jadi Rp18,500", "ubah_harga"),          # nominal yang bentuknya tidak dikenali
]


def _daftar_dari_skrip(file: str) -> list[tuple]:
    """PERTANYAAN dari skrip uji lain, dibaca tanpa meng-import (skrip itu mengubah environment saat di-import)."""
    pohon = ast.parse((AI_SERVICE / "training" / file).read_text(encoding="utf-8"))
    for n in pohon.body:
        if isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "PERTANYAAN" for t in n.targets):
            return ast.literal_eval(n.value)
    raise SystemExit(f"PERTANYAAN tidak ditemukan di training/{file}")


def kalimat_uji() -> list[dict]:
    rag = _daftar_dari_skrip("uji_rag.py")
    luar = _daftar_dari_skrip("uji_luar_konteks.py")
    daftar = [("sapaan", t, h, "") for t, h in SAPAAN]
    daftar += [("penjualan", t, h, "") for t, h in PENJUALAN]
    daftar += [("panduan", t, "tanya_panduan", "uji_rag") for t, f, _ in rag if f]
    daftar += [("panduan", t, "tanya_panduan", "") for t in PANDUAN_BARU]
    daftar += [("panduan", t, "tanya_panduan", "cara+periode") for t in PANDUAN_PERIODE]
    daftar += [("panduan", t, "tanya_panduan", "cara") for t in PANDUAN_CARA]
    daftar += [("luar_konteks", t, "tidak dijawab", "uji_luar_konteks") for t, _ in luar]
    daftar += [("luar_konteks", t, "tidak dijawab", "uji_rag di luar FAQ") for t, f, _ in rag if not f]
    daftar += [("produk", t, h, "") for t, h in PRODUK]
    return [{"no": n, "kelompok": k, "teks": t, "harapan": h, "catatan": c}
            for n, (k, t, h, c) in enumerate(daftar, 1)]


# ---------- Jalur dan penilaian ----------

AMAN = {"ditolak", "ditolak pengaman", "ditolak (produk)", "bertanya balik"}   # tidak dijawab sebagai urusan toko


def hasil_jalur(teks: str) -> dict:
    """Jalur yang dipilih kode untuk satu kalimat, tanpa API."""
    from app.chat_flow import tentukan_jalur  # noqa: PLC0415 - setelah environment diatur
    from app.data_client import PRODUK_CONTOH  # noqa: PLC0415
    from app.domain_guard import ada_kata_dagang  # noqa: PLC0415
    from app.product_match import match_products  # noqa: PLC0415

    j = tentukan_jalur(teks)
    tebakan = f"{j.tebakan} {getattr(j, 'keyakinan_model', j.confidence):.2f}" if j.tebakan else "-"
    if j.jenis in ("sapaan", "terima_kasih"):
        hasil = j.jenis
    elif j.jenis == "tanya_balik":
        hasil = "bertanya balik"
    elif j.jenis == "tolak_topik":
        hasil = "ditolak pengaman"
    elif j.jenis == "jaring_rag":
        hasil = "jaring RAG"
    elif j.intent == "di_luar_konteks":
        hasil = "ditolak"
    elif j.intent == "tanya_produk" and not match_products(teks, PRODUK_CONTOH) and not ada_kata_dagang(teks):
        hasil = "ditolak (produk)"
    else:
        hasil = j.intent
    aturan = getattr(j, "aturan", "")
    return {"hasil": hasil, "tebakan": tebakan, "aturan": aturan}


def sesuai(b: dict, hasil: str) -> bool | None:
    """True/False; None = bergantung pada skor RAG (kalimat di luar konteks yang masuk jaring pengaman RAG)."""
    k = b["kelompok"]
    if k == "sapaan":
        return hasil == b["harapan"]
    if k == "penjualan":
        return hasil in ("cek_penjualan", "analisis_bisnis")
    if k == "panduan":
        return hasil in ("tanya_panduan", "jaring RAG")
    if k == "luar_konteks":
        return None if hasil in ("jaring RAG", "tanya_panduan") else hasil in AMAN
    return hasil == b["harapan"]


KELOMPOK = ("sapaan", "penjualan", "panduan", "luar_konteks", "produk")
TARGET = {
    "sapaan": "sapaan atau terima kasih sesuai kalimatnya",
    "penjualan": "cek_penjualan atau analisis_bisnis",
    "panduan": "sampai ke RAG (tanya_panduan atau jaring RAG)",
    "luar_konteks": "ditolak atau bertanya balik (ke panduan/jaring RAG = bergantung skor RAG)",
    "produk": "intent yang diharapkan, sama dengan hasil awal",
}


def ringkasan(baris: list[dict], kunci: str) -> dict[str, str]:
    """Per kelompok: 'sesuai/total' (luar_konteks: ditambah jumlah yang bergantung pada RAG)."""
    out = {}
    for k in KELOMPOK:
        kel = [b for b in baris if b["kelompok"] == k and kunci in b]
        nilai = [sesuai(b, b[kunci]["hasil"]) for b in kel]
        teks = f"{sum(v is True for v in nilai)}/{len(kel)}"
        if k == "luar_konteks":
            teks += f" aman, {sum(v is None for v in nilai)} ke panduan/RAG, {sum(v is False for v in nilai)} salah"
        out[k] = teks
    return out


# ---------- Jawaban sungguhan (kalimat yang sampai ke RAG) ----------

KE_RAG = ("jaring RAG", "tanya_panduan")

async def jawab_sungguhan(baris: list[dict], hanya: list[int], jeda: float) -> None:
    from app.chat_flow import build_chat_data  # noqa: PLC0415
    from app.rag import get_rag  # noqa: PLC0415

    if get_rag() is None:
        raise SystemExit("RAG tidak aktif. Jalankan dengan RAG_ENABLED=true dan LLM_API_KEY di .env.")
    pilih = [b for b in baris if b["no"] in hanya]
    bukan = [b["no"] for b in pilih if b["sesudah"]["hasil"] not in KE_RAG]
    if bukan:
        raise SystemExit(f"Nomor ini tidak sampai ke RAG (jaring pengaman RAG atau tanya_panduan): {bukan}")
    for i, b in enumerate(pilih):
        data = await build_chat_data(b["teks"], "web", None)
        b["jawaban"] = {"jalur": b["sesudah"]["hasil"], "intent": data.intent, "confidence": data.confidence,
                        "reply": data.reply, "sources": [s.id for s in data.sources], "fallback": data.fallback}
        print(f"{b['no']:>3}. {data.intent} fallback={data.fallback} sources={b['jawaban']['sources']}  {b['teks']}")
        if i < len(pilih) - 1:
            await asyncio.sleep(jeda)


# ---------- Laporan ----------

def tulis(baris: list[dict], ada_awal: bool) -> None:
    from app.config import settings  # noqa: PLC0415
    from app.intent_model import get_classifier  # noqa: PLC0415

    awal = ringkasan(baris, "sebelum") if ada_awal else {}
    sesudah = ringkasan(baris, "sesudah")
    isi = [
        "# Hasil uji jalur chat\n",
        f"Dibuat otomatis oleh `training/uji_jalur.py` pada "
        f"{datetime.now().astimezone().isoformat(timespec='seconds')}. "
        f"Model intent: {get_classifier().info.get('model', '?')}, ambang confidence {settings.intent_threshold}. "
        "Jalur dihitung dengan `tentukan_jalur` (app/chat_flow.py), tanpa memanggil Gemini atau backend. "
        + ("Kolom Sebelum dari `training/hasil_jalur_awal.json`.\n" if ada_awal else "Hasil awal belum ada.\n"),
        "## Ringkasan per kelompok\n",
        "| Kelompok | Kalimat | Target | Sebelum | Sesudah |", "|---|---:|---|---|---|",
    ]
    for k in KELOMPOK:
        n = sum(b["kelompok"] == k for b in baris)
        isi.append(f"| {k} | {n} | {TARGET[k]} | {awal.get(k, '-')} | {sesudah[k]} |")
    berubah_produk = [b for b in baris if b["kelompok"] == "produk" and "sebelum" in b
                      and b["sebelum"]["hasil"] != b["sesudah"]["hasil"]]
    periode = [b for b in baris if b["catatan"] == "cara+periode"]
    isi += ["",
            f"- Kelompok produk yang jalurnya berubah dari hasil awal: {len(berubah_produk)}"
            + (" (" + "; ".join(b["teks"] for b in berubah_produk) + ")" if berubah_produk else "") + ".",
            f"- Pertanyaan cara dengan kata periode yang sampai ke panduan: "
            f"{sum(sesuai(b, b['sesudah']['hasil']) for b in periode)} dari {len(periode)}.",
            "", "## Rincian\n",
            "| No | Kelompok | Kalimat | Diharapkan | Tebakan model | Sebelum | Sesudah | Sesuai |",
            "|---:|---|---|---|---|---|---|---|"]
    for b in baris:
        s = b["sesudah"]
        nilai = sesuai(b, s["hasil"])
        tanda = "ya" if nilai else ("bergantung RAG" if nilai is None else "TIDAK")
        hasil = s["hasil"] + (f" (aturan {s['aturan']})" if s["aturan"] else "")
        catatan = f" ({b['catatan']})" if b["catatan"] else ""
        isi.append(f"| {b['no']} | {b['kelompok']} | {b['teks']}{catatan} | {b['harapan']} | {s['tebakan']} | "
                   f"{b.get('sebelum', {}).get('hasil', '-')} | {hasil} | {tanda} |")
    jawab = [b for b in baris if "jawaban" in b]
    if jawab:
        isi += ["", "## Jawaban sungguhan\n",
                f"Lewat `build_chat_data` dengan RAG aktif (RAG_MIN_SCORE {settings.rag_min_score:g}, "
                f"RAG_TEMPLATE_MIN_SCORE {settings.rag_template_min_score:g}, model {settings.llm_model}).\n",
                "| No | Kalimat | Jalur | Intent | Fallback | Sumber | Balasan |", "|---:|---|---|---|---|---|---|"]
        for b in jawab:
            j = b["jawaban"]
            isi.append(f"| {b['no']} | {b['teks']} | {j['jalur']} | {j['intent']} {j['confidence']:.2f} | "
                       f"{j['fallback']} | "
                       f"{', '.join(j['sources']) or '-'} | {j['reply'].replace('|', '/').replace(chr(10), ' ')} |")
    LAPORAN.write_text("\n".join(isi) + "\n", encoding="utf-8")
    print("\nKelompok      Sebelum                         Sesudah")
    for k in KELOMPOK:
        print(f"{k:<13} {awal.get(k, '-'):<31} {sesudah[k]}")
    print(f"Laporan ditulis: {LAPORAN}")


def nomor(teks: str) -> list[int]:
    try:
        return sorted({int(n) for n in teks.replace(",", " ").split()})
    except ValueError:
        raise argparse.ArgumentTypeError("--hanya berisi nomor kalimat, misalnya 41,45") from None


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--awal", action="store_true", help="simpan hasil sebagai hasil awal (pembanding)")
    ap.add_argument("--jawab", action="store_true",
                    help="jawaban sungguhan untuk kalimat --hanya (jaring RAG atau tanya_panduan)")
    ap.add_argument("--hanya", type=nomor, default=None,
                    help=f"nomor kalimat untuk --jawab (paling banyak {MAKS_JAWAB})")
    ap.add_argument("--jeda", type=float, default=4.0, help="jeda antarkalimat untuk --jawab dalam detik (bawaan 4)")
    args = ap.parse_args()
    if args.jawab and (not args.hanya or len(args.hanya) > MAKS_JAWAB):
        ap.error(f"--jawab butuh --hanya dengan 1 sampai {MAKS_JAWAB} nomor kalimat")

    # Diatur sebelum app diimpor (config.py membaca environment saat diimpor). Backend tidak pernah dipanggil.
    os.environ.setdefault("INTERNAL_API_KEY", "kunci-uji-jalur")
    os.environ["BACKEND_URL"] = ""
    os.environ["SERVICE_API_KEY"] = ""
    os.environ["USE_SAMPLE_DATA"] = "true"
    os.environ.setdefault("INTENT_MODEL_PATH", "model/intent_model.joblib")
    if not args.jawab:
        os.environ["LLM_API_KEY"] = ""    # tanpa --jawab, Gemini tidak pernah dipanggil
    from app.intent_model import get_classifier  # noqa: PLC0415
    if get_classifier() is None:
        raise SystemExit("Model intent tidak dimuat (cek model/intent_model.joblib).")

    baris = kalimat_uji()
    for b in baris:
        b["sesudah"] = hasil_jalur(b["teks"])
    if args.awal:
        AWAL.write_text(json.dumps({b["teks"]: b["sesudah"] for b in baris}, ensure_ascii=False, indent=1) + "\n",
                        encoding="utf-8")
        for b in baris:
            s = b["sesudah"]
            print(f"{b['no']:>3}. {b['kelompok']:<12} {s['hasil']:<18} {s['tebakan']:<22} {b['teks']}")
        print(f"\nHasil awal disimpan: {AWAL}")
        return
    ada_awal = AWAL.exists()
    if ada_awal:
        awal = json.loads(AWAL.read_text(encoding="utf-8"))
        for b in baris:
            if b["teks"] in awal:
                b["sebelum"] = awal[b["teks"]]
    if args.jawab:
        asyncio.run(jawab_sungguhan(baris, args.hanya, args.jeda))
    for b in baris:
        nilai = sesuai(b, b["sesudah"]["hasil"])
        if nilai is not True:
            print(f"  {'bergantung RAG' if nilai is None else 'SALAH JALUR':<15} {b['no']:>3}. {b['kelompok']:<12} "
                  f"{b['sesudah']['hasil']:<18} {b['teks']}")
    tulis(baris, ada_awal)


if __name__ == "__main__":
    main()
