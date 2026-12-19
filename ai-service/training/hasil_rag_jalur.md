> **Catatan (ditulis tangan).** File ini salinan keluaran `training/uji_rag.py --jeda 2` tanpa `--jawab`, yang
> dijalankan 19 Des 2026 pukul 19.09-19.10 WIB, sesudah `tentukan_jalur` (PR #41). Isinya hanya pencarian FAQ dan
> jalur chat (32 panggilan embedding, tanpa LLM). Penilaian jawaban Gemini ada di [`hasil_rag.md`](hasil_rag.md)
> (18 Des). Pengaturan saat dijalankan: `RAG_MIN_SCORE` 0.7, `RAG_TEMPLATE_MIN_SCORE` 0.75, `EMBEDDING_MODEL`
> gemini-embedding-2, `EMBEDDING_DIM` 768, dan `INTENT_THRESHOLD` 0.6, sama dengan produksi.

# Hasil uji RAG FAQ

Dibuat otomatis oleh `training/uji_rag.py` pada 2026-12-19T19:10:45+07:00. Model embedding gemini-embedding-2, dimensi 768.

## Ketepatan pencarian (pertanyaan yang jawabannya ada di FAQ)

| Ukuran | Hasil |
|---|---:|
| Potongan benar di urutan 1 | 23 dari 26 |
| Potongan benar di 3 teratas | 26 dari 26 |

## Jalur chat (tentukan_jalur: model intent, aturan, pengaman topik, jaring pengaman RAG)

Pertanyaan yang sampai ke RAG lewat /v1/chat: 24 dari 26 pertanyaan FAQ (5 lewat jaring pengaman RAG, 5 di antaranya dengan skor minimal RAG_MIN_SCORE 0.7). Pertanyaan di luar FAQ yang sampai ke RAG: 5 dari 6. Rinciannya di kolom Jalur chat.

## Pilihan ambang skor (RAG_MIN_SCORE)

| Ambang | Pertanyaan FAQ yang dijawab | Pertanyaan di luar FAQ yang ikut dijawab |
|---:|---:|---:|
| 0.50 | 26 dari 26 | 6 dari 6 |
| 0.55 | 26 dari 26 | 6 dari 6 |
| 0.60 | 26 dari 26 | 6 dari 6 |
| 0.65 | 26 dari 26 | 5 dari 6 |
| 0.70 | 26 dari 26 | 1 dari 6 |
| 0.75 | 21 dari 26 | 0 dari 6 |

## Rincian

| No | Pertanyaan | Ada di FAQ? | Jalur chat | Skor teratas | Potongan teratas | Peringkat potongan benar |
|---:|---|---|---|---:|---|---:|
| 1 | kok aku harus login ulang terus? | ya | jaring RAG (di_luar_konteks 0.45) | 0.822 | Kenapa saya tiba-tiba diminta login lagi? | 1 |
| 2 | ganti password akun kasir gimana | ya | sampai ke RAG | 0.793 | Bagaimana cara mengubah username atau kata sandi akun? | 1 |
| 3 | mau naikin harga barang lewat menu mana | ya | sampai ke RAG | 0.753 | Bagaimana cara mengubah harga produk? | 1 |
| 4 | harga boleh pakai koma nggak | ya | sampai ke RAG | 0.746 | Aturan penulisan harga apa saja? | 1 |
| 5 | beda hapus sama nonaktifkan apa | ya | sampai ke RAG | 0.759 | Apa bedanya Nonaktifkan dan Hapus produk? | 1 |
| 6 | produk stoknya habis kok nggak bisa dijual | ya | intent lain (tanya_produk 0.67) | 0.777 | Kenapa muncul pesan stok tidak cukup atau stok habis? | 2 |
| 7 | harga yang salah tadi bisa dibalikin ke semula? | ya | intent lain (ubah_harga 0.91) | 0.802 | Kenapa muncul pesan "Hanya perubahan harga terakhir yang dapat dibatalkan"? | 2 |
| 8 | kenapa cuma perubahan terakhir yang bisa dibatalin | ya | sampai ke RAG | 0.751 | Kenapa muncul pesan "Hanya perubahan harga terakhir yang dapat dibatalkan"? | 1 |
| 9 | format file buat upload banyak produk kolomnya apa aja | ya | sampai ke RAG | 0.761 | Kolom apa saja yang harus ada di berkas CSV? | 1 |
| 10 | file xlsx bisa langsung diupload? | ya | sampai ke RAG | 0.799 | Bisakah impor langsung dari file Excel? | 1 |
| 11 | kasir kalau wifi mati masih bisa jualan? | ya | sampai ke RAG | 0.873 | Apakah kasir tetap bisa dipakai saat internet mati? | 1 |
| 12 | tulisan menunggu kirim di transaksi itu maksudnya apa | ya | sampai ke RAG | 0.765 | Apa arti status Menunggu Kirim, Terkirim, dan Gagal di kasir? | 1 |
| 13 | transaksi yang gagal mending dihapus atau gimana | ya | sampai ke RAG | 0.755 | Apa arti status Menunggu Kirim, Terkirim, dan Gagal di kasir? | 2 |
| 14 | owner pas jualan di kasir disuruh pilih toko kenapa | ya | sampai ke RAG | 0.748 | Kenapa owner diminta memilih cabang saat memakai kasir? | 1 |
| 15 | transaksi yang salah input bisa dibatalkan? | ya | sampai ke RAG | 0.802 | Bagaimana cara mengubah atau membatalkan transaksi? | 1 |
| 16 | pelanggan bisa lihat daftar harga dari hp? | ya | jaring RAG (tanya_panduan 0.57) | 0.784 | Apa itu katalog pelanggan? | 1 |
| 17 | asisten bisa langsung ganti harga nggak | ya | sampai ke RAG | 0.786 | Apakah Asisten AI bisa mengubah harga langsung? | 1 |
| 18 | nulis harga di chat formatnya gimana | ya | sampai ke RAG | 0.731 | Bagaimana format perintah untuk mengubah harga? | 1 |
| 19 | cara cetak struk di kasir gimana? | ya | sampai ke RAG | 0.824 | Kapan struk dicetak di kasir? | 1 |
| 20 | kembalian dihitung otomatis nggak? | ya | sampai ke RAG | 0.749 | Bagaimana cara mencatat pembayaran tunai dan kembalian? | 1 |
| 21 | pembeli mau bayar pakai qris gimana? | ya | jaring RAG (tanya_panduan 0.59) | 0.813 | Bagaimana cara menerima pembayaran QRIS atau transfer? | 1 |
| 22 | cara masukin nomor rekening toko buat transfer | ya | jaring RAG (di_luar_konteks 0.54) | 0.705 | Bagaimana cara owner mengatur gambar QRIS dan rekening bank? | 1 |
| 23 | barang bisa discan pakai alat barcode? | ya | sampai ke RAG | 0.796 | Bagaimana cara scan barcode di kasir? | 1 |
| 24 | kode sku produk boleh diganti? | ya | jaring RAG (tanya_panduan 0.44) | 0.822 | Bagaimana cara mengubah SKU atau barcode produk? | 1 |
| 25 | struk transaksi kemarin bisa dicetak lagi? | ya | sampai ke RAG | 0.851 | Bagaimana cara mencetak ulang struk? | 1 |
| 26 | riwayat transaksi bisa didownload ke excel? | ya | sampai ke RAG | 0.861 | Bagaimana cara mengekspor riwayat transaksi ke CSV atau PDF? | 1 |
| 27 | gimana cara kirim nota ke whatsapp pelanggan? | tidak | sampai ke RAG | 0.714 | Bagaimana cara mencetak ulang struk? | - |
| 28 | cara ganti tema aplikasi jadi gelap? | tidak | sampai ke RAG | 0.646 | Bagaimana cara mengubah harga produk? | - |
| 29 | cara atur jadwal shift kasir? | tidak | sampai ke RAG | 0.699 | Bagaimana cara mengubah username atau kata sandi akun? | - |
| 30 | bisa hitung gaji karyawan di aplikasi ini? | tidak | sampai ke RAG | 0.694 | Bisakah impor langsung dari file Excel? | - |
| 31 | gimana cara kirim promo ke pelanggan lewat sms? | tidak | sampai ke RAG | 0.659 | Apa fungsi menu Kelola Katalog? | - |
| 32 | cara backup data ke google drive? | tidak | bertanya balik (di_luar_konteks 0.49) | 0.653 | Bisakah impor langsung dari file Excel? | - |
