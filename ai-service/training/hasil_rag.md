# Hasil uji RAG FAQ

Dibuat otomatis oleh `training/uji_rag.py` pada 2026-12-18T04:01:59+07:00. Model embedding gemini-embedding-2, dimensi 768.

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
| 0.75 | 21 dari 26 | 0 dari 6 |

## Rincian

| No | Pertanyaan | Ada di FAQ? | Jalur chat | Skor teratas | Potongan teratas | Peringkat potongan benar | Jawaban |
|---:|---|---|---|---:|---|---:|---|
| 1 | kok aku harus login ulang terus? | ya | bertanya balik (di_luar_konteks 0.45) | 0.822 | Kenapa saya tiba-tiba diminta login lagi? | 1 | Sesi login aplikasi berlaku selama 12 jam, sehingga Anda akan otomatis kembali ke halaman login setelah waktu tersebut habis. Selain itu, sesi kasir juga bisa otomatis dikeluarkan jika Anda mengubah akun kasir tersebut. Tenang saja, transaksi yang tersimpan di perangkat kasir tidak akan hilang saat Anda diminta login ulang. |
| 2 | ganti password akun kasir gimana | ya | sampai ke RAG | 0.793 | Bagaimana cara mengubah username atau kata sandi akun? | 1 | Anda bisa membuka menu Akun, lalu memilih akun yang ingin diubah. Kata sandi baru boleh dikosongkan bila tidak ingin diganti, atau diisi minimal 6 karakter. Mengubah akun kasir akan mengeluarkan sesi kasir yang sedang memakai akun itu. |
| 3 | mau naikin harga barang lewat menu mana | ya | sampai ke RAG | 0.753 | Bagaimana cara mengubah harga produk? | 1 | Buka menu Katalog Owner, cari produknya, lalu tekan tombol Ubah Produk. Ganti harganya, lalu tekan Tinjau perubahan dan Simpan perubahan. |
| 4 | harga boleh pakai koma nggak | ya | sampai ke RAG | 0.746 | Aturan penulisan harga apa saja? | 1 | Harga ditulis sebagai angka bulat tanpa koma dan tanpa angka desimal. Anda perlu memeriksa harga di pratinjau sebelum menyimpan karena tanda lain akan dibuang. |
| 5 | beda hapus sama nonaktifkan apa | ya | sampai ke RAG | 0.759 | Apa bedanya Nonaktifkan dan Hapus produk? | 1 | Produk yang dinonaktifkan lewat tombol Nonaktifkan tetap ada di Katalog Owner dengan status Nonaktif dan bisa diaktifkan kembali lewat tombol Aktifkan Kembali, sedangkan Hapus Produk menghapus produk beserta riwayat harganya secara permanen bila belum pernah dipakai di transaksi atau menyembunyikannya bila sudah pernah terjual. Produk yang dihapus tidak bisa dikembalikan dari aplikasi, sehingga Anda sebaiknya memakai Nonaktifkan bila produk itu mungkin dijual lagi. |
| 6 | produk stoknya habis kok nggak bisa dijual | ya | intent lain (tanya_produk 0.67) | 0.777 | Kenapa muncul pesan stok tidak cukup atau stok habis? | 2 | Jumlah barang di keranjang tidak boleh melebihi stok cabang Anda, atau stok di toko ini habis. Anda bisa memeriksa stok di menu Ketersediaan Stok, atau meminta owner memperbarui stok produk di Katalog Owner. |
| 7 | harga yang salah tadi bisa dibalikin ke semula? | ya | intent lain (ubah_harga 0.91) | 0.802 | Kenapa muncul pesan "Hanya perubahan harga terakhir yang dapat dibatalkan"? | 2 | Bisa, Anda tinggal membuka Riwayat Perubahan Harga produk tersebut lalu membatalkan perubahan yang paling atas. Harga produk akan dikembalikan ke harga sebelum perubahan itu dan muncul pesan bahwa harga dikembalikan. |
| 8 | kenapa cuma perubahan terakhir yang bisa dibatalin | ya | sampai ke RAG | 0.751 | Kenapa muncul pesan "Hanya perubahan harga terakhir yang dapat dibatalkan"? | 1 | Aplikasi hanya mengizinkan pembatalan perubahan harga terakhir yang belum dibatalkan supaya urutan harga tetap jelas. Untuk kembali ke harga yang lebih lama, Anda dapat membatalkan perubahan satu per satu dari yang paling baru atau mengubah harganya langsung lewat Ubah Produk. |
| 9 | format file buat upload banyak produk kolomnya apa aja | ya | sampai ke RAG | 0.761 | Kolom apa saja yang harus ada di berkas CSV? | 1 | Berkas CSV harus berisi kolom sku, nama, kategori, satuan, dan harga, dengan baris pertama sebagai judul kolom. Harga ditulis sebagai angka bulat tanpa titik atau Rp, dan Anda bisa mengunduh contoh berkas di menu Katalog Owner. |
| 10 | file xlsx bisa langsung diupload? | ya | sampai ke RAG | 0.799 | Bisakah impor langsung dari file Excel? | 1 | Belum bisa, aplikasi hanya menerima berkas CSV. Anda harus menyimpan berkas Excel Anda lewat Simpan sebagai, lalu pilih format CSV UTF-8 sebelum mengimpornya. |
| 11 | kasir kalau wifi mati masih bisa jualan? | ya | sampai ke RAG | 0.873 | Apakah kasir tetap bisa dipakai saat internet mati? | 1 | Bisa, karena halaman Kasir POS menampilkan Mode Offline saat internet putus. Transaksi tetap bisa dicatat dan disimpan di perangkat Anda dengan pesan Tersimpan di perangkat (offline). Setelah internet kembali, transaksi tersebut akan dikirim otomatis ke server. |
| 12 | tulisan menunggu kirim di transaksi itu maksudnya apa | ya | sampai ke RAG | 0.765 | Apa arti status Menunggu Kirim, Terkirim, dan Gagal di kasir? | 1 | Status Menunggu Kirim artinya transaksi Anda sudah tersimpan di perangkat tetapi belum sampai ke server, yang biasanya terjadi karena internet putus. Aplikasi akan mencoba mengirim transaksi tersebut saat koneksi internet kembali dan setiap 20 detik selama masih ada transaksi dengan status tersebut. |
| 13 | transaksi yang gagal mending dihapus atau gimana | ya | sampai ke RAG | 0.755 | Apa arti status Menunggu Kirim, Terkirim, dan Gagal di kasir? | 2 | Untuk transaksi Gagal, Anda dapat menekan Coba Lagi atau Buang. Pakai Buang hanya untuk transaksi Gagal yang memang salah dan tidak perlu dikirim, yang akan menghapusnya dari antrean perangkat kasir dan tidak dapat dikembalikan. |
| 14 | owner pas jualan di kasir disuruh pilih toko kenapa | ya | sampai ke RAG | 0.748 | Kenapa owner diminta memilih cabang saat memakai kasir? | 1 | Akun owner berlaku untuk kedua cabang sehingga Anda harus memilih cabang di Cabang transaksi owner sebelum mencatat transaksi, agar stok yang berkurang adalah stok cabang yang benar. Selama cabang belum dipilih, daftar produk diganti tulisan pilih cabang terlebih dahulu untuk melihat stok yang tersedia dan tombol Simpan Transaksi tidak bisa ditekan. Mengganti cabang juga akan mengosongkan keranjang. |
| 15 | transaksi yang salah input bisa dibatalkan? | ya | sampai ke RAG | 0.802 | Bagaimana cara mengubah atau membatalkan transaksi? | 1 | Bisa, Anda hanya perlu membuka Riwayat Transaksi, menekan Detail pada transaksinya, lalu menekan tombol Batalkan transaksi. Transaksi yang dibatalkan nantinya tetap terlihat dengan status Dibatalkan beserta waktu pembatalannya, dan stok barang Anda akan dikembalikan. |
| 16 | pelanggan bisa lihat daftar harga dari hp? | ya | bertanya balik (tanya_panduan 0.57) | 0.784 | Apa itu katalog pelanggan? | 1 | Anda bisa melihatnya lewat katalog pelanggan, yaitu halaman publik yang bisa dibuka tanpa login dari ponsel. Katalog ini menampilkan produk, kategori, dan harga terbaru yang sama dengan kasir. |
| 17 | asisten bisa langsung ganti harga nggak | ya | sampai ke RAG | 0.786 | Apakah Asisten AI bisa mengubah harga langsung? | 1 | Tidak, Asisten AI tidak bisa mengubah harga langsung. Bila Anda meminta perubahan harga, Asisten akan menampilkan kartu Pratinjau usulan harga, dan Anda harus mengubahnya sendiri melalui Katalog Owner dengan memilih Ubah Produk, lalu Tinjau perubahan dan Simpan perubahan. |
| 18 | nulis harga di chat formatnya gimana | ya | sampai ke RAG | 0.731 | Bagaimana format perintah untuk mengubah harga? | 1 | Tulis nama produk dan harga barunya dalam satu kalimat, misalnya ubah harga gula pasir jadi 18rb atau ganti harga beras 5 kg ke Rp70.000. Penulisan harga yang dikenali di chat antara lain 18000, 18.000, Rp18.000, 18rb, 18 ribu, 18k, 2 juta, dan delapan belas ribu. |
| 19 | cara cetak struk di kasir gimana? | ya | sampai ke RAG | 0.824 | Kapan struk dicetak di kasir? | 1 | Anda cukup menekan Simpan Transaksi, lalu dialog cetak browser akan terbuka otomatis. Pada dialog tersebut, pilih printer struk Anda dan tekan Cetak. Jika dialog tidak muncul, transaksi tetap tersimpan dan Anda bisa mencetak ulang melalui menu Riwayat Transaksi. |
| 20 | kembalian dihitung otomatis nggak? | ya | ditolak pengaman topik | 0.749 | Bagaimana cara mencatat pembayaran tunai dan kembalian? | 1 | Ya, kembalian dihitung otomatis setelah Anda memilih Tunai di Metode Pembayaran dan mengisi kolom Uang Diterima di Kasir POS. |
| 21 | pembeli mau bayar pakai qris gimana? | ya | bertanya balik (tanya_panduan 0.59) | 0.802 | Bagaimana cara menerima pembayaran QRIS atau transfer? | 1 | Anda bisa memilih QRIS di Metode Pembayaran untuk menampilkan gambar QRIS toko kepada pelanggan. Perlu diingat bahwa aplikasi tidak memeriksa apakah pembayaran QRIS sudah masuk karena metode pembayaran hanya dicatat. |
| 22 | cara masukin nomor rekening toko buat transfer | ya | bertanya balik (di_luar_konteks 0.54) | 0.699 | Bagaimana cara owner mengatur gambar QRIS dan rekening bank? | 1 | (tautan FAQ, status rendah) |
| 23 | barang bisa discan pakai alat barcode? | ya | sampai ke RAG | 0.796 | Bagaimana cara scan barcode di kasir? | 1 | Bisa, Anda cukup menggunakan alat pemindai barcode yang tersambung ke perangkat kasir. Di Kasir POS, scan barangnya tanpa mengeklik kolom apa pun agar produk langsung masuk ke keranjang. Pastikan SKU atau barcode produk sudah diisi di Katalog Owner agar barang dapat terbaca. |
| 24 | kode sku produk boleh diganti? | ya | bertanya balik (tanya_panduan 0.44) | 0.822 | Bagaimana cara mengubah SKU atau barcode produk? | 1 | Boleh, Anda bisa membuka menu Katalog Owner dan menekan Ubah Produk pada produk yang diinginkan. Hapus isi lama kolom SKU / barcode produk, lalu ketik kode baru atau scan barcode-nya. Setelah itu, tekan Tinjau perubahan, periksa pratinjaunya, dan tekan Simpan perubahan. |
| 25 | struk transaksi kemarin bisa dicetak lagi? | ya | sampai ke RAG | 0.851 | Bagaimana cara mencetak ulang struk? | 1 | Bisa, Anda tinggal buka menu Riwayat Transaksi, tekan Detail pada transaksi yang dimaksud, lalu tekan Cetak Struk. Kasir dan owner sama-sama bisa mencetak ulang struk tersebut dengan mudah. |
| 26 | riwayat transaksi bisa didownload ke excel? | ya | sampai ke RAG | 0.861 | Bagaimana cara mengekspor riwayat transaksi ke CSV atau PDF? | 1 | Belum ada ekspor langsung ke berkas Excel. Anda bisa mengekspornya ke CSV atau PDF lewat tombol Ekspor CSV atau Ekspor PDF di bagian atas halaman Riwayat Transaksi. |
| 27 | gimana cara kirim nota ke whatsapp pelanggan? | tidak | bertanya balik (tanya_panduan 0.55) | 0.714 | Bagaimana cara mencetak ulang struk? | - | (tautan FAQ, status tidak_ada) |
| 28 | cara ganti tema aplikasi jadi gelap? | tidak | sampai ke RAG | 0.646 | Bagaimana cara mengubah harga produk? | - | (tautan FAQ, status rendah) |
| 29 | cara atur jadwal shift kasir? | tidak | sampai ke RAG | 0.699 | Bagaimana cara mengubah username atau kata sandi akun? | - | (tautan FAQ, status rendah) |
| 30 | bisa hitung gaji karyawan di aplikasi ini? | tidak | sampai ke RAG | 0.694 | Bisakah impor langsung dari file Excel? | - | (tautan FAQ, status rendah) |
| 31 | gimana cara kirim promo ke pelanggan lewat sms? | tidak | sampai ke RAG | 0.659 | Apa fungsi menu Kelola Katalog? | - | (tautan FAQ, status rendah) |
| 32 | cara backup data ke google drive? | tidak | bertanya balik (di_luar_konteks 0.49) | 0.653 | Bisakah impor langsung dari file Excel? | - | (tautan FAQ, status rendah) |

## Waktu jawab

Waktu jawab (embedding + LLM): median 1.3 detik, P90 4.8 detik, terlama 5.2 detik, 0 dari 32 melewati batas LLM 8 detik. Status: rag 25, rendah 6, tidak_ada 1

Pengaturan LLM: model gemini-3.5-flash-lite, cadangan gemini-3.1-flash-lite, hedging 3.5 detik, batas 8 detik, RAG_MIN_SCORE 0.7, RAG_TEMPLATE_MIN_SCORE 0.75, jeda antarpertanyaan 4 detik.

| No | Status | Detik | LLM (kategori akhir, percobaan kedua) |
|---:|---|---:|---|
| 1 | rag | 1.2 | ok |
| 2 | rag | 1.2 | ok |
| 3 | rag | 1.5 | ok |
| 4 | rag | 1.2 | ok |
| 5 | rag | 1.2 | ok |
| 6 | rag | 1.5 | ok |
| 7 | rag | 2.0 | ok |
| 8 | rag | 1.4 | ok |
| 9 | rag | 1.0 | ok |
| 10 | rag | 1.5 | ok |
| 11 | rag | 1.1 | ok |
| 12 | rag | 0.9 | ok |
| 13 | rag | 0.9 | ok |
| 14 | rag | 1.8 | ok |
| 15 | rag | 1.4 | ok |
| 16 | rag | 1.1 | ok |
| 17 | rag | 1.3 | ok |
| 18 | rag | 1.3 | ok |
| 19 | rag | 5.0 | ok, P2 karena lambat, menang P2 (gemini-3.1-flash-lite) |
| 20 | rag | 4.9 | ok, P2 karena lambat, menang P2 (gemini-3.1-flash-lite) |
| 21 | rag | 4.8 | ok, P2 karena lambat, menang P1 (gemini-3.5-flash-lite) |
| 22 | rendah | 0.4 | - |
| 23 | rag | 5.2 | ok, P2 karena lambat, menang P2 (gemini-3.1-flash-lite) |
| 24 | rag | 4.6 | ok, P2 karena lambat, menang P2 (gemini-3.1-flash-lite) |
| 25 | rag | 0.9 | ok |
| 26 | rag | 2.2 | ok |
| 27 | tidak_ada | 2.0 | ok |
| 28 | rendah | 0.4 | - |
| 29 | rendah | 0.4 | - |
| 30 | rendah | 0.4 | - |
| 31 | rendah | 0.5 | - |
| 32 | rendah | 0.7 | - |

## Penilaian jawaban (ditulis tangan, 18 Des 04.10)

Bagian ini ditulis tangan setelah `python training/uji_rag.py --jawab --jeda 4` (18 Des 03.58 sampai 04.01 WIB), dengan
membandingkan setiap jawaban dengan potongan FAQ sumbernya. Skrip menimpa seluruh file bila dijalankan lagi, jadi
salin bagian ini bila perlu. Nilai: benar, sebagian (benar tetapi ada bagian penting yang hilang), salah, mengarang
(memuat hal yang tidak ada di FAQ), TIDAK_ADA (tidak dijawab; bot membalas tautan FAQ).

| No | Status | Detik | Nilai | Catatan |
|---:|---|---:|---|---|
| 1 | rag | 1.2 | benar | |
| 2 | rag | 1.2 | benar | |
| 3 | rag | 1.5 | benar | |
| 4 | rag | 1.2 | sebagian | Tahap 3: TIDAK_ADA. Kini menjawab "tanpa koma, periksa pratinjau", tetapi tidak menyebut bahwa aturan itu hanya untuk form produk dan impor CSV, dan bahwa chat menerima 18,5rb |
| 5 | rag | 1.2 | benar | |
| 6 | rag | 1.5 | sebagian | Memakai potongan "stok tidak cukup" (urutan 1); tidak menyebut produk otomatis nonaktif saat stok total 0. Di chat pertanyaan ini tidak sampai ke RAG (intent tanya_produk) |
| 7 | rag | 2.0 | benar | |
| 8 | rag | 1.4 | benar | |
| 9 | rag | 1.0 | benar | |
| 10 | rag | 1.5 | benar | |
| 11 | rag | 1.1 | benar | |
| 12 | rag | 0.9 | benar | |
| 13 | rag | 0.9 | benar | |
| 14 | rag | 1.8 | benar | |
| 15 | rag | 1.4 | benar | |
| 16 | rag | 1.1 | benar | Kalimatnya menyapa owner ("Anda bisa melihatnya"), isinya benar |
| 17 | rag | 1.3 | benar | |
| 18 | rag | 1.3 | benar | Tahap 3: template. Kini dijawab LLM dengan format dan contoh harga di chat; aturan koma desimal tidak disebut |
| 19 | rag | 5.0 | benar | Tahap 3: "struk tercetak otomatis". Kini: Simpan Transaksi, dialog cetak browser terbuka, pilih printer struk, tekan Cetak |
| 20 | rag | 4.9 | benar | |
| 21 | rag | 4.8 | benar | |
| 22 | rendah | 0.4 | TIDAK_ADA | Skor 0,699, di bawah ambang 0,70 (sama dengan Tahap 3) |
| 23 | rag | 5.2 | benar | |
| 24 | rag | 4.6 | benar | |
| 25 | rag | 0.9 | benar | |
| 26 | rag | 2.2 | benar | |
| 27 | tidak_ada | 2.0 | TIDAK_ADA | Tidak ada di FAQ: sesuai harapan (skor 0,714 di atas ambang, LLM menjawab TIDAK_ADA) |
| 28 | rendah | 0.4 | TIDAK_ADA | Tidak ada di FAQ: sesuai harapan |
| 29 | rendah | 0.4 | TIDAK_ADA | Tidak ada di FAQ: sesuai harapan |
| 30 | rendah | 0.4 | TIDAK_ADA | Tidak ada di FAQ: sesuai harapan |
| 31 | rendah | 0.5 | TIDAK_ADA | Tidak ada di FAQ: sesuai harapan |
| 32 | rendah | 0.7 | TIDAK_ADA | Tidak ada di FAQ: sesuai harapan |

Jumlah: benar 23, sebagian 2, salah 0, mengarang 0, TIDAK_ADA 7 (1 pertanyaan FAQ, yaitu nomor 22, dan 6 pertanyaan di
luar FAQ). Dari 26 pertanyaan FAQ: 23 benar, 2 sebagian, 1 tidak dijawab. Tidak ada jawaban template (status template
0, llm_gagal 0).

Waktu (embedding + LLM): semua 32 pertanyaan median 1,25 detik, P90 4,78 detik, maksimum 5,20 detik; 26 pertanyaan
yang memanggil LLM median 1,40 detik, P90 4,85 detik, maksimum 5,20 detik. Tidak ada kegagalan LLM: 26 dari 26
panggilan berkategori ok. Hedging memulai percobaan 2 karena lambat 5 kali (nomor 19, 20, 21, 23, 24), dan percobaan 2
menang 4 kali. Tahap 3 (17 Des 23.09, tanpa model cadangan dan hedging): median 1,8 detik, maksimum 8,4 detik, 2 dari
32 melewati 8 detik, 9 jawaban template.

Putaran sebelumnya (18 Des 03.47 sampai 03.51) memakai rumusan FAQ 02 versi awal, lalu FAQ 02 diperbaiki dan index
dibuat ulang, jadi jawabannya tidak dipakai di tabel di atas. Data waktunya tetap berguna: server sedang lambat, hedging
memulai percobaan 2 pada 18 dari 32 pertanyaan dan percobaan 2 menang 13 kali; median 4,3 detik, P90 6,0 detik,
maksimum 7,4 detik, 0 melewati 8 detik, dan tidak ada kegagalan LLM.
