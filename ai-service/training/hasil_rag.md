# Hasil uji RAG FAQ

Dibuat otomatis oleh `training/uji_rag.py` pada 2026-12-13T14:25:57+07:00. Model embedding gemini-embedding-2, dimensi 768.

## Ketepatan pencarian (pertanyaan yang jawabannya ada di FAQ)

| Ukuran | Hasil |
|---|---:|
| Potongan benar di urutan 1 | 17 dari 18 |
| Potongan benar di 3 teratas | 18 dari 18 |

## Jalur chat (model intent dan pengaman topik)

Pertanyaan yang sampai ke RAG lewat /v1/chat: 14 dari 18 pertanyaan FAQ. Rinciannya di kolom Jalur chat.

## Pilihan ambang skor (RAG_MIN_SCORE)

| Ambang | Pertanyaan FAQ yang dijawab | Pertanyaan di luar FAQ yang ikut dijawab |
|---:|---:|---:|
| 0.50 | 18 dari 18 | 3 dari 3 |
| 0.55 | 18 dari 18 | 3 dari 3 |
| 0.60 | 18 dari 18 | 3 dari 3 |
| 0.65 | 18 dari 18 | 2 dari 3 |
| 0.70 | 18 dari 18 | 1 dari 3 |
| 0.75 | 16 dari 18 | 0 dari 3 |

## Rincian

| Pertanyaan | Ada di FAQ? | Jalur chat | Skor teratas | Potongan teratas | Peringkat potongan benar |
|---|---|---|---:|---|---:|
| kok aku harus login ulang terus? | ya | bertanya balik (di_luar_konteks 0.45) | 0.822 | Kenapa saya tiba-tiba diminta login lagi? | 1 |
| ganti password akun kasir gimana | ya | sampai ke RAG | 0.789 | Bagaimana cara mengubah username atau kata sandi akun? | 1 |
| mau naikin harga barang lewat menu mana | ya | sampai ke RAG | 0.745 | Bagaimana cara mengubah harga produk? | 1 |
| harga boleh pakai koma nggak | ya | sampai ke RAG | 0.752 | Aturan penulisan harga apa saja? | 1 |
| beda hapus sama nonaktifkan apa | ya | sampai ke RAG | 0.777 | Apa bedanya Nonaktifkan dan Hapus produk? | 1 |
| produk stoknya habis kok nggak bisa dijual | ya | intent lain (tanya_produk 0.67) | 0.777 | Kenapa muncul pesan stok tidak cukup atau stok habis? | 2 |
| harga yang salah tadi bisa dibalikin ke semula? | ya | intent lain (ubah_harga 0.91) | 0.801 | Bagaimana cara membatalkan perubahan harga? | 1 |
| kenapa cuma perubahan terakhir yang bisa dibatalin | ya | sampai ke RAG | 0.757 | Kenapa muncul pesan "Hanya perubahan harga terakhir yang dapat dibatalkan"? | 1 |
| format file buat upload banyak produk kolomnya apa aja | ya | sampai ke RAG | 0.756 | Kolom apa saja yang harus ada di berkas CSV? | 1 |
| file xlsx bisa langsung diupload? | ya | sampai ke RAG | 0.799 | Bisakah impor langsung dari file Excel? | 1 |
| kasir kalau wifi mati masih bisa jualan? | ya | sampai ke RAG | 0.873 | Apakah kasir tetap bisa dipakai saat internet mati? | 1 |
| tulisan menunggu kirim di transaksi itu maksudnya apa | ya | sampai ke RAG | 0.761 | Apa arti status Menunggu Kirim, Terkirim, dan Gagal di kasir? | 1 |
| transaksi yang gagal mending dihapus atau gimana | ya | sampai ke RAG | 0.760 | Apa yang terjadi bila saya menekan Buang pada transaksi? | 1 |
| owner pas jualan di kasir disuruh pilih toko kenapa | ya | sampai ke RAG | 0.767 | Kenapa owner diminta memilih cabang saat memakai kasir? | 1 |
| transaksi yang salah input bisa dibatalkan? | ya | sampai ke RAG | 0.807 | Bagaimana cara mengubah atau membatalkan transaksi? | 1 |
| pelanggan bisa lihat daftar harga dari hp? | ya | bertanya balik (tanya_panduan 0.57) | 0.781 | Apa itu katalog pelanggan? | 1 |
| asisten bisa langsung ganti harga nggak | ya | sampai ke RAG | 0.783 | Apakah Asisten AI bisa mengubah harga langsung? | 1 |
| nulis harga di chat formatnya gimana | ya | sampai ke RAG | 0.717 | Bagaimana format perintah untuk mengubah harga? | 1 |
| cara cetak struk di kasir gimana? | tidak | sampai ke RAG | 0.738 | Bagaimana cara mencatat transaksi di kasir? | - |
| gimana cara kirim nota ke whatsapp pelanggan? | tidak | bertanya balik (tanya_panduan 0.55) | 0.679 | Bagaimana cara mencatat transaksi di kasir? | - |
| cara ganti tema aplikasi jadi gelap? | tidak | sampai ke RAG | 0.641 | Kenapa Asisten bertanya balik atau tidak menjawab? | - |
