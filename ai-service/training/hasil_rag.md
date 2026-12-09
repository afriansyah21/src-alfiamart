# Hasil uji RAG FAQ

Dibuat otomatis oleh `training/uji_rag.py` pada 2026-12-09T23:55:29+07:00. Model embedding gemini-embedding-2, dimensi 768.

## Ketepatan pencarian (pertanyaan yang jawabannya ada di FAQ)

| Ukuran | Hasil |
|---|---:|
| Potongan benar di urutan 1 | 17 dari 18 |
| Potongan benar di 3 teratas | 18 dari 18 |

## Jalur chat (model intent dan pengaman topik)

Pertanyaan yang sampai ke RAG lewat /v1/chat: 8 dari 18 pertanyaan FAQ. Rinciannya di kolom Jalur chat.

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

| Pertanyaan | Ada di FAQ? | Jalur chat | Skor teratas | Potongan teratas | Peringkat potongan benar | Jawaban |
|---|---|---|---:|---|---:|---|
| kok aku harus login ulang terus? | ya | bertanya balik (di_luar_konteks 0.42) | 0.821 | Kenapa saya tiba-tiba diminta login lagi? | 1 | Sesi login Anda berlaku selama 12 jam, sehingga aplikasi otomatis kembali ke halaman login setelah waktu tersebut. Selain itu, sesi kasir juga otomatis dikeluarkan bila Anda mengubah akun kasir tersebut. Tenang saja, transaksi yang tersimpan di perangkat kasir tidak akan hilang saat Anda diminta login ulang. |
| ganti password akun kasir gimana | ya | sampai ke RAG | 0.789 | Bagaimana cara mengubah username atau kata sandi akun? | 1 | Anda bisa membuka menu Akun dan memilih akun yang ingin diubah. Kata sandi baru boleh dikosongkan bila tidak ingin diganti, atau diisi minimal 6 karakter. Mengubah akun kasir akan mengeluarkan sesi kasir yang sedang memakai akun itu. |
| mau naikin harga barang lewat menu mana | ya | sampai ke RAG | 0.745 | Bagaimana cara mengubah harga produk? | 1 | Buka menu Katalog Owner untuk mencari produk yang ingin Anda ubah, lalu tekan tombol Ubah Produk. Setelah mengganti harganya, tekan Tinjau perubahan dan periksa data yang tampil. Bila sudah benar, tekan tombol Simpan perubahan agar harga baru langsung dipakai. |
| harga boleh pakai koma nggak | ya | bertanya balik (tanya_produk 0.43) | 0.752 | Aturan penulisan harga apa saja? | 1 | Tidak boleh, harga tidak boleh memakai koma atau angka desimal. |
| beda hapus sama nonaktifkan apa | ya | bertanya balik (tanya_panduan 0.48) | 0.779 | Apa bedanya Nonaktifkan dan Hapus produk? | 1 | Produk yang dinonaktifkan tidak lagi muncul untuk dijual, tetapi datanya tetap ada dan bisa diaktifkan kembali lewat tombol Aktifkan Kembali. Hapus Produk menghapus produk secara permanen bila produk itu belum pernah dipakai di transaksi, dan bila sudah pernah terjual, Hapus hanya menonaktifkannya supaya riwayat transaksi tetap utuh. |
| produk stoknya habis kok nggak bisa dijual | ya | intent lain (tanya_produk 0.84) | 0.780 | Kenapa muncul pesan stok tidak cukup atau stok habis? | 2 | Dari panduan aplikasi (Kenapa muncul pesan stok tidak cukup atau stok habis?): Jumlah barang di keranjang tidak boleh melebihi stok cabang tersebut. Bila melebihi, kasir menampilkan pesan bahwa jumlah melebihi stok yang tersedia, atau stok di toko ini habis. Periksa stok di menu Ketersediaan Stok, atau minta owner memperbarui stok produk di Katalog Owner. |
| harga yang salah tadi bisa dibalikin ke semula? | ya | intent lain (ubah_harga 0.96) | 0.801 | Bagaimana cara membatalkan perubahan harga? | 1 | Bisa, Anda cukup buka Riwayat Perubahan Harga produk tersebut lalu batalkan perubahan yang paling atas. Harga produk akan dikembalikan ke harga sebelum perubahan itu dan muncul pesan bahwa harga telah dikembalikan. |
| kenapa cuma perubahan terakhir yang bisa dibatalin | ya | bertanya balik (tanya_panduan 0.33) | 0.757 | Kenapa muncul pesan "Hanya perubahan harga terakhir yang dapat dibatalkan"? | 1 | Aplikasi hanya mengizinkan pembatalan perubahan harga terakhir yang belum dibatalkan, supaya urutan harga tetap jelas. Untuk kembali ke harga yang lebih lama, Anda bisa membatalkan perubahan satu per satu dari yang paling baru, atau mengubah harganya langsung lewat Ubah Produk. |
| format file buat upload banyak produk kolomnya apa aja | ya | sampai ke RAG | 0.752 | Kolom apa saja yang harus ada di berkas CSV? | 1 | Berkas CSV harus berisi kolom sku, nama, kategori, satuan, dan harga, dengan baris pertama sebagai judul kolom. Harga ditulis sebagai angka bulat tanpa titik atau Rp, dan Anda bisa mengunduh contoh berkas lewat tombol Unduh contoh berkas di menu Katalog Owner. |
| file xlsx bisa langsung diupload? | ya | sampai ke RAG | 0.798 | Bisakah impor langsung dari file Excel? | 1 | Dari panduan aplikasi (Bisakah impor langsung dari file Excel?): Belum. Aplikasi hanya menerima berkas CSV. Di Excel, simpan berkas lewat Simpan sebagai, lalu pilih format CSV UTF-8, kemudian impor berkas CSV tersebut. Bila berkas bukan CSV, muncul pesan "Berkas harus berformat CSV". |
| kasir kalau wifi mati masih bisa jualan? | ya | sampai ke RAG | 0.871 | Apakah kasir tetap bisa dipakai saat internet mati? | 1 | Bisa. Saat internet putus, halaman Kasir POS menampilkan Mode Offline dan transaksi tetap bisa dicatat serta disimpan di perangkat Anda. Setelah internet kembali, transaksi tersebut akan dikirim otomatis ke server. |
| tulisan menunggu kirim di transaksi itu maksudnya apa | ya | sampai ke RAG | 0.758 | Apa arti status Menunggu Kirim, Terkirim, dan Gagal di kasir? | 1 | Status Menunggu Kirim artinya transaksi Anda sudah tersimpan di perangkat tetapi belum sampai ke server, yang biasanya terjadi karena internet putus. |
| transaksi yang gagal mending dihapus atau gimana | ya | sampai ke RAG | 0.760 | Apa yang terjadi bila saya menekan Buang pada transaksi? | 1 | Untuk transaksi Gagal, Anda dapat menekan tombol Buang untuk menghapusnya dari antrean di perangkat kasir. Perlu diingat bahwa data yang dibuang tidak dapat dikembalikan, jadi pastikan transaksi tersebut memang salah dan tidak perlu dikirim. |
| owner pas jualan di kasir disuruh pilih toko kenapa | ya | intent lain (analisis_bisnis 0.71) | 0.767 | Kenapa owner diminta memilih cabang saat memakai kasir? | 1 | Anda harus memilih cabang transaksi sebelum menyimpan supaya stok yang berkurang adalah stok cabang yang benar, karena akun owner berlaku untuk kedua cabang. |
| transaksi yang salah input bisa dibatalkan? | ya | bertanya balik (tanya_panduan 0.43) | 0.808 | Bagaimana cara mengubah atau membatalkan transaksi? | 1 | Bisa, Anda dapat mengubah atau membatalkan transaksi lewat Riwayat Transaksi. Hanya owner yang dapat mengubah isinya lalu menekan Simpan perubahan, atau menekan Batalkan transaksi. Transaksi yang dibatalkan statusnya menjadi Dibatalkan dan stok barangnya dikembalikan. |
| pelanggan bisa lihat daftar harga dari hp? | ya | bertanya balik (tanya_produk 0.42) | 0.783 | Apa itu katalog pelanggan? | 1 | Bisa, pelanggan dapat membuka katalog pelanggan yang merupakan halaman publik tanpa login dari ponsel untuk melihat produk, kategori, dan harga terbaru. Katalog tersebut juga menampilkan lokasi toko sesuai cabang yang Anda pilih. |
| asisten bisa langsung ganti harga nggak | ya | bertanya balik (tanya_panduan 0.53) | 0.783 | Apakah Asisten AI bisa mengubah harga langsung? | 1 | Tidak bisa, Asisten tidak dapat mengubah harga atau data secara langsung. Anda bisa mengubahnya sendiri lewat menu Ubah Produk di Katalog Owner, lalu Tinjau perubahan dan Simpan perubahan. |
| nulis harga di chat formatnya gimana | ya | sampai ke RAG | 0.717 | Bagaimana format perintah untuk mengubah harga? | 1 | Anda bisa menulis nama produk dan harga barunya dalam satu kalimat, seperti "ubah harga gula pasir jadi 18rb" atau "ganti harga beras 5 kg ke Rp70.000". Penulisan harga yang dikenali meliputi 18000, 18.000, Rp18.000, 18rb, 18 ribu, 18k, 18,5rb, serta "delapan belas ribu". Pastikan harga ditulis sebagai bilangan bulat dalam rupiah tanpa koma atau angka desimal, tidak negatif, dan paling besar Rp100.000.000. |
| cara cetak struk di kasir gimana? | tidak | sampai ke RAG | 0.741 | Bagaimana cara mencatat transaksi di kasir? | - | (tautan FAQ, status tidak_ada) |
| gimana cara kirim nota ke whatsapp pelanggan? | tidak | sampai ke RAG | 0.681 | Bagaimana cara mencatat transaksi di kasir? | - | (tautan FAQ, status rendah) |
| cara ganti tema aplikasi jadi gelap? | tidak | sampai ke RAG | 0.642 | Kenapa Asisten bertanya balik atau tidak menjawab? | - | (tautan FAQ, status rendah) |

## Waktu jawab

Waktu jawab (embedding + LLM): median 8.4 detik, terlama 25.4 detik, 1 dari 21 melewati batas LLM 25 detik. Status: rag 16, rendah 2, template 2, tidak_ada 1
