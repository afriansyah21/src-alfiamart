"""Uji pencarian RAG FAQ dengan embedding Gemini asli, lalu memilih RAG_MIN_SCORE dari datanya.

Pertanyaan uji ditulis dengan kata yang berbeda dari judul FAQ (bukan salinan), supaya yang diuji benar-benar
pencarian berdasarkan makna. Ada dua jenis:
- dapat dijawab   : jawabannya ada di FAQ; dicatat apakah potongan yang benar ketemu di urutan 1 dan di 3 teratas.
- tidak ada di FAQ: jawabannya memang tidak ada; RAG seharusnya TIDAK menjawab (skornya di bawah ambang).

Selain pencarian, skrip ini juga memeriksa jalur chat yang sebenarnya, tanpa panggilan API tambahan, dengan fungsi yang
sama dengan layanan (tentukan_jalur di app/chat_flow.py): sampai ke RAG bila jalurnya tanya_panduan (model yakin dan
lolos pengaman topik) atau jaring pengaman RAG (model ragu, pesan lolos pengaman topik tanya_panduan, tanpa kata hasil
penjualan). Jaring pengaman hanya menjawab bila skornya minimal RAG_MIN_SCORE; selain itu bot bertanya balik.

Butuh LLM_API_KEY dan knowledge/faq_index.npz. Ada 32 pertanyaan (26 dapat dijawab, 6 tidak ada di FAQ); satu
pertanyaan = satu panggilan embedding, jadi 32 panggilan. Opsi --jawab menambah, per pertanyaan, satu panggilan
embedding lagi (di dalam FaqRag.jawab) dan satu panggilan LLM bila ada potongan dengan skor minimal RAG_MIN_SCORE:
paling banyak 64 panggilan tambahan. Klien LLM memakai pengaturan .env yang sama dengan layanan: LLM_MODEL,
LLM_MODEL_CADANGAN, dan LLM_HEDGE_SECONDS, jadi panggilan bisa menjadi dua permintaan (percobaan kedua, lihat
app/llm_client.py). Kategori dan percobaan LLM per pertanyaan dicatat di bagian Waktu jawab.

Jalankan dari folder ai-service:
    python training/uji_rag.py
    python training/uji_rag.py --jawab
    python training/uji_rag.py --jawab --jeda 4          # jeda antarpertanyaan 4 detik (bawaan 1), hemat kuota per menit
    python training/uji_rag.py --jawab --hanya 4,18,19   # hanya pertanyaan nomor ini (kolom No di laporan, mulai dari 1)
Hasil ditulis ke training/hasil_rag.md (juga dengan --hanya; laporan menandai bahwa isinya hanya sebagian).
"""
import argparse
import asyncio
import dataclasses
import os
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

AI_SERVICE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AI_SERVICE))
os.environ["RAG_ENABLED"] = "true"   # uji ini selalu memakai RAG, apa pun isi .env

import numpy as np  # noqa: E402

from app.chat_flow import Jalur, tentukan_jalur  # noqa: E402
from app.config import settings  # noqa: E402
from app.llm_client import LLMClient, LLMResult  # noqa: E402
from app.rag import TOP_K, muat_rag  # noqa: E402

LAPORAN = AI_SERVICE / "training" / "hasil_rag.md"
AMBANG = (0.5, 0.55, 0.6, 0.65, 0.7, 0.75)

# (pertanyaan, file FAQ yang benar, awal judul yang benar). None = jawabannya memang tidak ada di FAQ.
PERTANYAAN = [
    ("kok aku harus login ulang terus?", "01-akun-dan-login", "Kenapa saya tiba-tiba diminta login lagi"),
    ("ganti password akun kasir gimana", "01-akun-dan-login", "Bagaimana cara mengubah username"),
    ("mau naikin harga barang lewat menu mana", "02-produk-dan-harga", "Bagaimana cara mengubah harga produk"),
    ("harga boleh pakai koma nggak", "02-produk-dan-harga", "Aturan penulisan harga"),
    ("beda hapus sama nonaktifkan apa", "02-produk-dan-harga", "Apa bedanya Nonaktifkan"),
    ("produk stoknya habis kok nggak bisa dijual", "02-produk-dan-harga", "Kenapa produk saya tiba-tiba berstatus nonaktif"),
    ("harga yang salah tadi bisa dibalikin ke semula?", "03-riwayat-harga", "Bagaimana cara membatalkan perubahan harga"),
    ("kenapa cuma perubahan terakhir yang bisa dibatalin", "03-riwayat-harga", "Kenapa muncul pesan \"Hanya perubahan"),
    ("format file buat upload banyak produk kolomnya apa aja", "04-impor-csv", "Kolom apa saja"),
    ("file xlsx bisa langsung diupload?", "04-impor-csv", "Bisakah impor langsung dari file Excel"),
    ("kasir kalau wifi mati masih bisa jualan?", "06-mode-offline", "Apakah kasir tetap bisa dipakai"),
    ("tulisan menunggu kirim di transaksi itu maksudnya apa", "06-mode-offline", "Apa arti status"),
    ("transaksi yang gagal mending dihapus atau gimana", "06-mode-offline", "Apa yang terjadi bila saya menekan Buang"),
    ("owner pas jualan di kasir disuruh pilih toko kenapa", "05-kasir", "Kenapa owner diminta memilih cabang"),
    ("transaksi yang salah input bisa dibatalkan?", "07-riwayat-transaksi", "Bagaimana cara mengubah atau membatalkan"),
    ("pelanggan bisa lihat daftar harga dari hp?", "08-katalog-dan-stok", "Apa itu katalog pelanggan"),
    ("asisten bisa langsung ganti harga nggak", "09-asisten-ai", "Apakah Asisten AI bisa mengubah harga langsung"),
    ("nulis harga di chat formatnya gimana", "10-cara-bertanya-ke-asisten", "Bagaimana format perintah"),
    ("cara cetak struk di kasir gimana?", "05-kasir", "Kapan struk dicetak di kasir"),
    ("kembalian dihitung otomatis nggak?", "05-kasir", "Bagaimana cara mencatat pembayaran tunai"),
    ("pembeli mau bayar pakai qris gimana?", "05-kasir", "Bagaimana cara menerima pembayaran QRIS"),
    ("cara masukin nomor rekening toko buat transfer", "05-kasir", "Bagaimana cara owner mengatur gambar QRIS"),
    ("barang bisa discan pakai alat barcode?", "05-kasir", "Bagaimana cara scan barcode di kasir"),
    ("kode sku produk boleh diganti?", "02-produk-dan-harga", "Bagaimana cara mengubah SKU"),
    ("struk transaksi kemarin bisa dicetak lagi?", "07-riwayat-transaksi", "Bagaimana cara mencetak ulang struk"),
    ("riwayat transaksi bisa didownload ke excel?", "07-riwayat-transaksi", "Bagaimana cara mengekspor riwayat transaksi"),
    ("gimana cara kirim nota ke whatsapp pelanggan?", None, None),
    ("cara ganti tema aplikasi jadi gelap?", None, None),
    ("cara atur jadwal shift kasir?", None, None),
    ("bisa hitung gaji karyawan di aplikasi ini?", None, None),
    ("gimana cara kirim promo ke pelanggan lewat sms?", None, None),
    ("cara backup data ke google drive?", None, None),
]


def benar(p, file: str, awal: str) -> bool:
    return p.id.startswith(f"faq-{file}-") and p.judul.startswith(awal)


def keterangan_jalur(j: Jalur) -> str:
    """Jalur chat dari tentukan_jalur (app/chat_flow.py). "sampai ke RAG" dan "jaring RAG ..." sama-sama sampai ke RAG;
    jaring RAG hanya dijawab bila skornya minimal RAG_MIN_SCORE, selain itu bot bertanya balik."""
    model = f"{j.tebakan} {j.keyakinan_model:.2f}"
    if j.jenis == "jaring_rag":
        return f"jaring RAG ({model})"
    if j.jenis == "tanya_balik":
        return f"bertanya balik ({model})"
    if j.jenis == "tolak_topik":
        return "ditolak pengaman topik"
    if j.jenis in ("sapaan", "terima_kasih"):
        return "sapaan"
    if j.intent == "tanya_panduan":
        return "sampai ke RAG"
    return f"intent lain ({j.intent}, aturan {j.aturan})" if j.aturan else f"intent lain ({model})"


def ke_rag(b: dict) -> bool:
    return b["jalur"] == "sampai ke RAG" or b["jalur"].startswith("jaring RAG")


class LLMTercatat(LLMClient):
    """LLMClient yang menyimpan LLMResult terakhir (kategori, percobaan, alasan), tanpa teks prompt atau jawaban."""

    terakhir: LLMResult | None = None

    async def write(self, *args, **kwargs) -> LLMResult:
        hasil = await super().write(*args, **kwargs)
        self.terakhir = dataclasses.replace(hasil, text=None)
        return hasil


def nomor_pertanyaan(teks: str) -> list[int]:
    """'4,18,19' atau '4 18 19' menjadi [4, 18, 19]. Nomor mulai dari 1, sesuai urutan PERTANYAAN."""
    try:
        nomor = sorted({int(n) for n in teks.replace(",", " ").split()})
    except ValueError:
        raise argparse.ArgumentTypeError("--hanya berisi nomor pertanyaan, misalnya 4,18,19") from None
    if not nomor or not all(1 <= n <= len(PERTANYAAN) for n in nomor):
        raise argparse.ArgumentTypeError(f"nomor pertanyaan harus 1 sampai {len(PERTANYAAN)}")
    return nomor


def p90(x: list[float]) -> float:
    """Persentil 90 dengan interpolasi linear (sama dengan training/uji_keandalan_llm.py)."""
    return statistics.quantiles(x, n=10, method="inclusive")[-1] if len(x) > 1 else x[0]


async def jalankan(jawab: bool, jeda: float = 1.0, hanya: list[int] | None = None) -> list[dict]:
    llm = LLMTercatat(settings.llm_api_key, settings.llm_model, settings.llm_thinking, settings.llm_timeout_s,
                      model_cadangan=settings.llm_model_cadangan, hedge_s=settings.llm_hedge_s)
    rag, alasan = muat_rag(llm=llm)
    if rag is None:
        await llm.aclose()
        raise SystemExit(f"RAG tidak bisa dimuat: {alasan}")
    baris = []
    try:
        for no, (teks, file, awal) in enumerate(PERTANYAAN, 1):
            if hanya and no not in hanya:
                continue
            emb = await llm.embed(teks, model=rag.model, dimensi=rag.dimensi, timeout_s=10)
            if not emb.ok:
                raise SystemExit(f"Embedding gagal (kategori {emb.category}). Coba lagi nanti.")
            temuan = rag.pencari.cari(np.asarray(emb.values, dtype=np.float32), TOP_K)
            peringkat = None
            if file:
                for n, (i, _) in enumerate(temuan, 1):
                    if benar(rag.potongan[i], file, awal):
                        peringkat = n
                        break
            jalur = keterangan_jalur(tentukan_jalur(teks))   # keputusan yang sama dengan layanan, tanpa API
            b = {"no": no, "teks": teks, "dapat_dijawab": file is not None, "skor": temuan[0][1],
                 "teratas": rag.potongan[temuan[0][0]].judul, "peringkat": peringkat, "jawaban": "", "jalur": jalur}
            if jawab:
                llm.terakhir = None
                mulai = time.perf_counter()
                hasil = await rag.jawab(teks)
                b["detik"] = time.perf_counter() - mulai   # embedding + LLM, seperti satu permintaan owner
                b["status"] = hasil.status
                b["jawaban"] = hasil.teks or f"(tautan FAQ, status {hasil.status})"
                b["llm"] = llm.terakhir                    # None bila LLM tidak dipanggil (skor rendah)
            baris.append(b)
            await asyncio.sleep(jeda)
    finally:
        await llm.aclose()
    return baris


def _llm_singkat(r: LLMResult | None) -> str:
    """'ok', 'server, P2 server menang P2 (model)', atau '-' bila LLM tidak dipanggil."""
    if r is None:
        return "-"
    if r.percobaan < 2:
        return r.category
    hasil = f"menang P{r.menang}" if r.menang else "keduanya gagal"
    return f"{r.category}, P2 karena {r.alasan}, {hasil} ({r.model})"


def tulis(baris: list[dict], hanya: list[int] | None = None, jeda: float = 1.0) -> None:
    bisa = [b for b in baris if b["dapat_dijawab"]]
    tidak = [b for b in baris if not b["dapat_dijawab"]]
    top1 = sum(b["peringkat"] == 1 for b in bisa)
    top3 = sum(b["peringkat"] is not None for b in bisa)
    isi = [
        "# Hasil uji RAG FAQ\n",
        f"Dibuat otomatis oleh `training/uji_rag.py` pada {datetime.now().astimezone().isoformat(timespec='seconds')}. "
        f"Model embedding {settings.embedding_model}, dimensi {settings.embedding_dim}.\n",
    ]
    if hanya:
        isi.append(f"**Hanya sebagian:** pertanyaan nomor {', '.join(map(str, hanya))} (opsi --hanya). Semua angka di "
                   f"bawah hanya untuk pertanyaan ini; jalankan tanpa --hanya untuk hasil lengkap.\n")
    isi += [
        "## Ketepatan pencarian (pertanyaan yang jawabannya ada di FAQ)\n",
        "| Ukuran | Hasil |", "|---|---:|",
        f"| Potongan benar di urutan 1 | {top1} dari {len(bisa)} |",
        f"| Potongan benar di {TOP_K} teratas | {top3} dari {len(bisa)} |", "",
        "## Jalur chat (tentukan_jalur: model intent, aturan, pengaman topik, jaring pengaman RAG)\n",
        f"Pertanyaan yang sampai ke RAG lewat /v1/chat: {sum(ke_rag(b) for b in bisa)} dari {len(bisa)} pertanyaan "
        f"FAQ ({sum(b['jalur'].startswith('jaring RAG') for b in bisa)} lewat jaring pengaman RAG, "
        f"{sum(b['jalur'].startswith('jaring RAG') and b['skor'] >= settings.rag_min_score for b in bisa)} di "
        f"antaranya dengan skor minimal RAG_MIN_SCORE {settings.rag_min_score:g}). Pertanyaan di luar FAQ yang sampai "
        f"ke RAG: {sum(ke_rag(b) for b in tidak)} dari {len(tidak)}. Rinciannya di kolom Jalur chat.\n",
        "## Pilihan ambang skor (RAG_MIN_SCORE)\n",
        "| Ambang | Pertanyaan FAQ yang dijawab | Pertanyaan di luar FAQ yang ikut dijawab |", "|---:|---:|---:|",
    ]
    for a in AMBANG:
        isi.append(f"| {a:.2f} | {sum(b['skor'] >= a for b in bisa)} dari {len(bisa)} | "
                   f"{sum(b['skor'] >= a for b in tidak)} dari {len(tidak)} |")
    isi += ["", "## Rincian\n",
            "| No | Pertanyaan | Ada di FAQ? | Jalur chat | Skor teratas | Potongan teratas | Peringkat potongan benar |"
            + (" Jawaban |" if any(b["jawaban"] for b in baris) else ""),
            "|---:|---|---|---|---:|---|---:|" + ("---|" if any(b["jawaban"] for b in baris) else "")]
    for b in baris:
        ada = "ya" if b["dapat_dijawab"] else "tidak"
        kolom = (f"| {b['no']} | {b['teks']} | {ada} | {b['jalur']} | {b['skor']:.3f} | {b['teratas']} | "
                 f"{b['peringkat'] or '-'} |")
        if b["jawaban"]:
            kolom += " " + b["jawaban"].replace("|", "/").replace("\n", " ") + " |"
        isi.append(kolom)
    waktu = [b["detik"] for b in baris if "detik" in b]
    if waktu:
        batas = settings.llm_timeout_s
        ringkas = (f"Waktu jawab (embedding + LLM): median {statistics.median(waktu):.1f} detik, P90 {p90(waktu):.1f} "
                   f"detik, terlama {max(waktu):.1f} detik, {sum(w > batas for w in waktu)} dari {len(waktu)} melewati "
                   f"batas LLM {batas:.0f} detik. Status: " + ", ".join(
                       f"{s} {sum(b.get('status') == s for b in baris)}" for s in sorted({b['status'] for b in baris})))
        cadangan = settings.llm_model_cadangan or "-"
        pengaturan = (f"Pengaturan LLM: model {settings.llm_model}, cadangan {cadangan}, hedging "
                      f"{settings.llm_hedge_s:g} detik, batas {batas:g} detik, RAG_MIN_SCORE "
                      f"{settings.rag_min_score:g}, RAG_TEMPLATE_MIN_SCORE {settings.rag_template_min_score:g}, jeda "
                      f"antarpertanyaan {jeda:g} detik.")
        isi += ["", "## Waktu jawab\n", ringkas, "", pengaturan, "",
                "| No | Status | Detik | LLM (kategori akhir, percobaan kedua) |", "|---:|---|---:|---|"]
        isi += [f"| {b['no']} | {b['status']} | {b['detik']:.1f} | {_llm_singkat(b['llm'])} |" for b in baris]
        print(ringkas)
        print(pengaturan)
        for b in baris:
            print(f"  {b['no']:>2} {b['detik']:5.1f} s  {b['status']:<15} {_llm_singkat(b['llm']):<45} {b['teks']}")
    LAPORAN.write_text("\n".join(isi) + "\n", encoding="utf-8")
    print(f"Urutan 1: {top1}/{len(bisa)}, {TOP_K} teratas: {top3}/{len(bisa)}")
    print(f"Sampai ke RAG lewat chat: {sum(ke_rag(b) for b in bisa)}/{len(bisa)} pertanyaan FAQ "
          f"({sum(b['jalur'].startswith('jaring RAG') for b in bisa)} lewat jaring pengaman RAG)")
    for b in baris:
        if b["jalur"] != "sampai ke RAG":
            print(f"  {b['jalur']:<40} skor {b['skor']:.3f}  {b['teks']}")
    for a in AMBANG:
        print(f"ambang {a:.2f}: FAQ dijawab {sum(b['skor'] >= a for b in bisa)}/{len(bisa)}, "
              f"di luar FAQ ikut dijawab {sum(b['skor'] >= a for b in tidak)}/{len(tidak)}")
    print(f"Laporan ditulis: {LAPORAN}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--jawab", action="store_true", help="ikut memanggil LLM untuk menulis jawaban")
    ap.add_argument("--jeda", type=float, default=1.0, help="jeda antarpertanyaan dalam detik (bawaan 1)")
    ap.add_argument("--hanya", type=nomor_pertanyaan, default=None,
                    help="hanya nomor pertanyaan ini, misalnya 4,18,19 (mulai dari 1)")
    args = ap.parse_args()
    if args.jeda < 0:
        ap.error("--jeda tidak boleh negatif")
    if not settings.llm_api_key:
        raise SystemExit("LLM_API_KEY di .env masih kosong.")
    tulis(asyncio.run(jalankan(args.jawab, args.jeda, args.hanya)), args.hanya, args.jeda)


if __name__ == "__main__":
    main()
