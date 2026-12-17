# Hasil uji RAG FAQ

Dibuat otomatis oleh `training/uji_rag.py` pada 2026-12-17T21:33:16+07:00. Model embedding gemini-embedding-2, dimensi 768.

## Ketepatan pencarian (pertanyaan yang jawabannya ada di FAQ)

| Ukuran | Hasil |
|---|---:|
| Potongan benar di urutan 1 | 23 dari 26 |
| Potongan benar di 3 teratas | 26 dari 26 |

## Jalur chat (model intent dan pengaman topik)

Pertanyaan yang sampai ke RAG lewat /v1/chat: 18 dari 26 pertanyaan FAQ. Rinciannya di kolom Jalur chat.

## Pilihan ambang skor (RAG_MIN_SCORE)

| Ambang | Pertanyaan FAQ yang dijawab | Pertanyaan di luar FAQ yang ikut dijawab |
|---:|---:|---:|
| 0.50 | 26 dari 26 | 6 dari 6 |
| 0.55 | 26 dari 26 | 6 dari 6 |
| 0.60 | 26 dari 26 | 6 dari 6 |
| 0.65 | 26 dari 26 | 5 dari 6 |
| 0.70 | 25 dari 26 | 1 dari 6 |
| 0.75 | 22 dari 26 | 0 dari 6 |

## Rincian

| Pertanyaan | Ada di FAQ? | Jalur chat | Skor teratas | Potongan teratas | Peringkat potongan benar |
|---|---|---|---:|---|---:|
| kok aku harus login ulang terus? | ya | bertanya balik (di_luar_konteks 0.45) | 0.822 | Kenapa saya tiba-tiba diminta login lagi? | 1 |
| ganti password akun kasir gimana | ya | sampai ke RAG | 0.793 | Bagaimana cara mengubah username atau kata sandi akun? | 1 |
| mau naikin harga barang lewat menu mana | ya | sampai ke RAG | 0.753 | Bagaimana cara mengubah harga produk? | 1 |
| harga boleh pakai koma nggak | ya | sampai ke RAG | 0.750 | Aturan penulisan harga apa saja? | 1 |
| beda hapus sama nonaktifkan apa | ya | sampai ke RAG | 0.759 | Apa bedanya Nonaktifkan dan Hapus produk? | 1 |
| produk stoknya habis kok nggak bisa dijual | ya | intent lain (tanya_produk 0.67) | 0.777 | Kenapa muncul pesan stok tidak cukup atau stok habis? | 2 |
| harga yang salah tadi bisa dibalikin ke semula? | ya | intent lain (ubah_harga 0.91) | 0.802 | Kenapa muncul pesan "Hanya perubahan harga terakhir yang dapat dibatalkan"? | 2 |
| kenapa cuma perubahan terakhir yang bisa dibatalin | ya | sampai ke RAG | 0.751 | Kenapa muncul pesan "Hanya perubahan harga terakhir yang dapat dibatalkan"? | 1 |
| format file buat upload banyak produk kolomnya apa aja | ya | sampai ke RAG | 0.761 | Kolom apa saja yang harus ada di berkas CSV? | 1 |
| file xlsx bisa langsung diupload? | ya | sampai ke RAG | 0.799 | Bisakah impor langsung dari file Excel? | 1 |
| kasir kalau wifi mati masih bisa jualan? | ya | sampai ke RAG | 0.873 | Apakah kasir tetap bisa dipakai saat internet mati? | 1 |
| tulisan menunggu kirim di transaksi itu maksudnya apa | ya | sampai ke RAG | 0.765 | Apa arti status Menunggu Kirim, Terkirim, dan Gagal di kasir? | 1 |
| transaksi yang gagal mending dihapus atau gimana | ya | sampai ke RAG | 0.755 | Apa arti status Menunggu Kirim, Terkirim, dan Gagal di kasir? | 2 |
| owner pas jualan di kasir disuruh pilih toko kenapa | ya | sampai ke RAG | 0.748 | Kenapa owner diminta memilih cabang saat memakai kasir? | 1 |
| transaksi yang salah input bisa dibatalkan? | ya | sampai ke RAG | 0.802 | Bagaimana cara mengubah atau membatalkan transaksi? | 1 |
| pelanggan bisa lihat daftar harga dari hp? | ya | bertanya balik (tanya_panduan 0.57) | 0.784 | Apa itu katalog pelanggan? | 1 |
| asisten bisa langsung ganti harga nggak | ya | sampai ke RAG | 0.786 | Apakah Asisten AI bisa mengubah harga langsung? | 1 |
| nulis harga di chat formatnya gimana | ya | sampai ke RAG | 0.712 | Bagaimana format perintah untuk mengubah harga? | 1 |
| cara cetak struk di kasir gimana? | ya | sampai ke RAG | 0.810 | Kapan struk dicetak di kasir? | 1 |
| kembalian dihitung otomatis nggak? | ya | ditolak pengaman topik | 0.749 | Bagaimana cara mencatat pembayaran tunai dan kembalian? | 1 |
| pembeli mau bayar pakai qris gimana? | ya | bertanya balik (tanya_panduan 0.59) | 0.802 | Bagaimana cara menerima pembayaran QRIS atau transfer? | 1 |
| cara masukin nomor rekening toko buat transfer | ya | bertanya balik (di_luar_konteks 0.54) | 0.699 | Bagaimana cara owner mengatur gambar QRIS dan rekening bank? | 1 |
| barang bisa discan pakai alat barcode? | ya | sampai ke RAG | 0.796 | Bagaimana cara scan barcode di kasir? | 1 |
| kode sku produk boleh diganti? | ya | bertanya balik (tanya_panduan 0.44) | 0.822 | Bagaimana cara mengubah SKU atau barcode produk? | 1 |
| struk transaksi kemarin bisa dicetak lagi? | ya | sampai ke RAG | 0.851 | Bagaimana cara mencetak ulang struk? | 1 |
| riwayat transaksi bisa didownload ke excel? | ya | sampai ke RAG | 0.861 | Bagaimana cara mengekspor riwayat transaksi ke CSV atau PDF? | 1 |
| gimana cara kirim nota ke whatsapp pelanggan? | tidak | bertanya balik (tanya_panduan 0.55) | 0.714 | Bagaimana cara mencetak ulang struk? | - |
| cara ganti tema aplikasi jadi gelap? | tidak | sampai ke RAG | 0.646 | Bagaimana cara mengubah harga produk? | - |
| cara atur jadwal shift kasir? | tidak | sampai ke RAG | 0.699 | Bagaimana cara mengubah username atau kata sandi akun? | - |
| bisa hitung gaji karyawan di aplikasi ini? | tidak | sampai ke RAG | 0.694 | Bisakah impor langsung dari file Excel? | - |
| gimana cara kirim promo ke pelanggan lewat sms? | tidak | sampai ke RAG | 0.659 | Apa fungsi menu Kelola Katalog? | - |
| cara backup data ke google drive? | tidak | bertanya balik (di_luar_konteks 0.49) | 0.653 | Bisakah impor langsung dari file Excel? | - |
