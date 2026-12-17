"""Uji pencarian RAG FAQ dengan embedding Gemini asli, lalu memilih RAG_MIN_SCORE dari datanya.

Pertanyaan uji ditulis dengan kata yang berbeda dari judul FAQ (bukan salinan), supaya yang diuji benar-benar
pencarian berdasarkan makna. Ada dua jenis:
- dapat dijawab   : jawabannya ada di FAQ; dicatat apakah potongan yang benar ketemu di urutan 1 dan di 3 teratas.
- tidak ada di FAQ: jawabannya memang tidak ada; RAG seharusnya TIDAK menjawab (skornya di bawah ambang).

Selain pencarian, skrip ini juga memeriksa jalur chat yang sebenarnya, tanpa panggilan API tambahan: apakah model intent
menebak tanya_panduan (dengan confidence di atas ambang) dan apakah pengaman topik meloloskannya. RAG hanya dipakai bila
keduanya lolos, jadi pertanyaan yang gagal di sini tidak akan sampai ke RAG saat owner bertanya lewat chat.

Butuh LLM_API_KEY dan knowledge/faq_index.npz. Ada 32 pertanyaan (26 dapat dijawab, 6 tidak ada di FAQ); satu
pertanyaan = satu panggilan embedding, jadi 32 panggilan. Opsi --jawab menambah, per pertanyaan, satu panggilan
embedding lagi (di dalam FaqRag.jawab) dan satu panggilan Flash-Lite bila ada potongan dengan skor minimal
RAG_MIN_SCORE: paling banyak 64 panggilan tambahan.

Jalankan dari folder ai-service:
    python training/uji_rag.py
    python training/uji_rag.py --jawab
Hasil ditulis ke training/hasil_rag.md.
"""
import argparse
import asyncio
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

from app.config import settings  # noqa: E402
from app.domain_guard import lolos_topik  # noqa: E402
from app.llm_client import LLMClient  # noqa: E402
from app.rag import TOP_K, muat_rag  # noqa: E402
from app.stub import classify  # noqa: E402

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


async def jalankan(jawab: bool) -> list[dict]:
    llm = LLMClient(settings.llm_api_key, settings.llm_model, settings.llm_thinking, settings.llm_timeout_s)
    rag, alasan = muat_rag(llm=llm)
    if rag is None:
        await llm.aclose()
        raise SystemExit(f"RAG tidak bisa dimuat: {alasan}")
    baris = []
    try:
        for teks, file, awal in PERTANYAAN:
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
            intent, confidence = classify(teks)   # model intent lokal, tanpa API
            if confidence < settings.intent_threshold:
                jalur = f"bertanya balik ({intent} {confidence:.2f})"
            elif intent != "tanya_panduan":
                jalur = f"intent lain ({intent} {confidence:.2f})"
            elif not lolos_topik(intent, teks):
                jalur = "ditolak pengaman topik"
            else:
                jalur = "sampai ke RAG"
            b = {"teks": teks, "dapat_dijawab": file is not None, "skor": temuan[0][1],
                 "teratas": rag.potongan[temuan[0][0]].judul, "peringkat": peringkat, "jawaban": "", "jalur": jalur}
            if jawab:
                mulai = time.perf_counter()
                hasil = await rag.jawab(teks)
                b["detik"] = time.perf_counter() - mulai   # embedding + LLM, seperti satu permintaan owner
                b["status"] = hasil.status
                b["jawaban"] = hasil.teks or f"(tautan FAQ, status {hasil.status})"
            baris.append(b)
            await asyncio.sleep(1)
    finally:
        await llm.aclose()
    return baris


def tulis(baris: list[dict]) -> None:
    bisa = [b for b in baris if b["dapat_dijawab"]]
    tidak = [b for b in baris if not b["dapat_dijawab"]]
    top1 = sum(b["peringkat"] == 1 for b in bisa)
    top3 = sum(b["peringkat"] is not None for b in bisa)
    isi = [
        "# Hasil uji RAG FAQ\n",
        f"Dibuat otomatis oleh `training/uji_rag.py` pada {datetime.now().astimezone().isoformat(timespec='seconds')}. "
        f"Model embedding {settings.embedding_model}, dimensi {settings.embedding_dim}.\n",
        "## Ketepatan pencarian (pertanyaan yang jawabannya ada di FAQ)\n",
        "| Ukuran | Hasil |", "|---|---:|",
        f"| Potongan benar di urutan 1 | {top1} dari {len(bisa)} |",
        f"| Potongan benar di {TOP_K} teratas | {top3} dari {len(bisa)} |", "",
        "## Jalur chat (model intent dan pengaman topik)\n",
        f"Pertanyaan yang sampai ke RAG lewat /v1/chat: {sum(b['jalur'] == 'sampai ke RAG' for b in bisa)} dari "
        f"{len(bisa)} pertanyaan FAQ. Rinciannya di kolom Jalur chat.\n",
        "## Pilihan ambang skor (RAG_MIN_SCORE)\n",
        "| Ambang | Pertanyaan FAQ yang dijawab | Pertanyaan di luar FAQ yang ikut dijawab |", "|---:|---:|---:|",
    ]
    for a in AMBANG:
        isi.append(f"| {a:.2f} | {sum(b['skor'] >= a for b in bisa)} dari {len(bisa)} | "
                   f"{sum(b['skor'] >= a for b in tidak)} dari {len(tidak)} |")
    isi += ["", "## Rincian\n",
            "| Pertanyaan | Ada di FAQ? | Jalur chat | Skor teratas | Potongan teratas | Peringkat potongan benar |"
            + (" Jawaban |" if any(b["jawaban"] for b in baris) else ""),
            "|---|---|---|---:|---|---:|" + ("---|" if any(b["jawaban"] for b in baris) else "")]
    for b in baris:
        ada = "ya" if b["dapat_dijawab"] else "tidak"
        kolom = (f"| {b['teks']} | {ada} | {b['jalur']} | {b['skor']:.3f} | {b['teratas']} | "
                 f"{b['peringkat'] or '-'} |")
        if b["jawaban"]:
            kolom += " " + b["jawaban"].replace("|", "/").replace("\n", " ") + " |"
        isi.append(kolom)
    waktu = [b["detik"] for b in baris if "detik" in b]
    if waktu:
        batas = settings.llm_timeout_s
        ringkas = (f"Waktu jawab (embedding + LLM): median {statistics.median(waktu):.1f} detik, terlama "
                   f"{max(waktu):.1f} detik, {sum(w > batas for w in waktu)} dari {len(waktu)} melewati batas LLM "
                   f"{batas:.0f} detik. Status: " + ", ".join(
                       f"{s} {sum(b.get('status') == s for b in baris)}" for s in sorted({b['status'] for b in baris})))
        isi += ["", "## Waktu jawab\n", ringkas]
        print(ringkas)
        for b in baris:
            print(f"  {b['detik']:5.1f} s  {b['status']:<15} {b['teks']}")
    LAPORAN.write_text("\n".join(isi) + "\n", encoding="utf-8")
    print(f"Urutan 1: {top1}/{len(bisa)}, {TOP_K} teratas: {top3}/{len(bisa)}")
    print(f"Sampai ke RAG lewat chat: {sum(b['jalur'] == 'sampai ke RAG' for b in bisa)}/{len(bisa)} pertanyaan FAQ")
    for b in baris:
        if b["jalur"] != "sampai ke RAG":
            print(f"  {b['jalur']:<32} {b['teks']}")
    for a in AMBANG:
        print(f"ambang {a:.2f}: FAQ dijawab {sum(b['skor'] >= a for b in bisa)}/{len(bisa)}, "
              f"di luar FAQ ikut dijawab {sum(b['skor'] >= a for b in tidak)}/{len(tidak)}")
    print(f"Laporan ditulis: {LAPORAN}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--jawab", action="store_true", help="ikut memanggil LLM untuk menulis jawaban")
    args = ap.parse_args()
    if not settings.llm_api_key:
        raise SystemExit("LLM_API_KEY di .env masih kosong.")
    tulis(asyncio.run(jalankan(args.jawab)))


if __name__ == "__main__":
    main()
