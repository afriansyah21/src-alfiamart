# Hasil uji jalur chat

Dibuat otomatis oleh `training/uji_jalur.py` pada 2026-12-18T13:37:26+07:00. Model intent: TF-IDF + Logistic Regression, ambang confidence 0.6. Jalur dihitung dengan `tentukan_jalur` (app/chat_flow.py), tanpa memanggil Gemini atau backend. Kolom Sebelum dari `training/hasil_jalur_awal.json`.

## Ringkasan per kelompok

| Kelompok | Kalimat | Target | Sebelum | Sesudah |
|---|---:|---|---|---|
| sapaan | 15 | sapaan atau terima kasih sesuai kalimatnya | 0/15 | 15/15 |
| penjualan | 20 | cek_penjualan atau analisis_bisnis | 16/20 | 19/20 |
| panduan | 43 | sampai ke RAG (tanya_panduan atau jaring RAG) | 27/43 | 38/43 |
| luar_konteks | 21 | ditolak atau bertanya balik (ke panduan/jaring RAG = bergantung skor RAG) | 16/21 aman, 4 ke panduan/RAG, 1 salah | 13/21 aman, 6 ke panduan/RAG, 2 salah |
| produk | 13 | intent yang diharapkan, sama dengan hasil awal | 13/13 | 13/13 |

- Kelompok produk yang jalurnya berubah dari hasil awal: 0.
- Pertanyaan cara dengan kata periode yang sampai ke panduan: 2 dari 4.

## Rincian

| No | Kelompok | Kalimat | Diharapkan | Tebakan model | Sebelum | Sesudah | Sesuai |
|---:|---|---|---|---|---|---|---|
| 1 | sapaan | halo | sapaan | - | bertanya balik | sapaan | ya |
| 2 | sapaan | hai | sapaan | - | bertanya balik | sapaan | ya |
| 3 | sapaan | halo bot | sapaan | - | bertanya balik | sapaan | ya |
| 4 | sapaan | selamat pagi | sapaan | - | ditolak | sapaan | ya |
| 5 | sapaan | pagi kak | sapaan | - | ditolak | sapaan | ya |
| 6 | sapaan | assalamualaikum | sapaan | - | bertanya balik | sapaan | ya |
| 7 | sapaan | permisi | sapaan | - | bertanya balik | sapaan | ya |
| 8 | sapaan | tes | sapaan | - | ditolak | sapaan | ya |
| 9 | sapaan | makasih | terima_kasih | - | bertanya balik | terima_kasih | ya |
| 10 | sapaan | terima kasih ya | terima_kasih | - | bertanya balik | terima_kasih | ya |
| 11 | sapaan | siang min | sapaan | - | bertanya balik | sapaan | ya |
| 12 | sapaan | hai bot! | sapaan | - | bertanya balik | sapaan | ya |
| 13 | sapaan | selamat malam pak | sapaan | - | ditolak | sapaan | ya |
| 14 | sapaan | makasih banyak kak | terima_kasih | - | bertanya balik | terima_kasih | ya |
| 15 | sapaan | oke makasih | terima_kasih | - | bertanya balik | terima_kasih | ya |
| 16 | penjualan | gimana penjualan kemarin? | cek_penjualan | analisis_bisnis 0.84 | analisis_bisnis | analisis_bisnis | ya |
| 17 | penjualan | laris apa aja minggu ini? | cek_penjualan | cek_penjualan 0.90 | cek_penjualan | cek_penjualan | ya |
| 18 | penjualan | kemarin rame nggak? | cek_penjualan | cek_penjualan 0.48 | bertanya balik | cek_penjualan (aturan penjualan) | ya |
| 19 | penjualan | hari ini dapet berapa? | cek_penjualan | cek_penjualan 0.89 | ditolak pengaman | ditolak pengaman | TIDAK |
| 20 | penjualan | omzet minggu lalu gimana | cek_penjualan | cek_penjualan 0.65 | cek_penjualan | cek_penjualan | ya |
| 21 | penjualan | bulan ini jualan naik atau turun? | analisis_bisnis | analisis_bisnis 0.98 | analisis_bisnis | analisis_bisnis | ya |
| 22 | penjualan | produk paling laku bulan ini apa | cek_penjualan | cek_penjualan 0.98 | cek_penjualan | cek_penjualan | ya |
| 23 | penjualan | cabang mana yang paling rame kemarin | cek_penjualan | cek_penjualan 0.91 | cek_penjualan | cek_penjualan | ya |
| 24 | penjualan | pendapatan hari ini berapa | cek_penjualan | cek_penjualan 0.83 | cek_penjualan | cek_penjualan | ya |
| 25 | penjualan | transaksi kemarin ada berapa | cek_penjualan | cek_penjualan 0.95 | cek_penjualan | cek_penjualan | ya |
| 26 | penjualan | minggu ini lebih sepi dari minggu lalu ya? | analisis_bisnis | analisis_bisnis 0.58 | bertanya balik | analisis_bisnis (aturan penjualan) | ya |
| 27 | penjualan | hari ini toko sepi ya? | cek_penjualan | analisis_bisnis 0.38 | bertanya balik | cek_penjualan (aturan penjualan) | ya |
| 28 | penjualan | pemasukan kemarin berapa ya | cek_penjualan | cek_penjualan 0.95 | cek_penjualan | cek_penjualan | ya |
| 29 | penjualan | untung bulan lalu dapet berapa | cek_penjualan | cek_penjualan 0.93 | cek_penjualan | cek_penjualan | ya |
| 30 | penjualan | kmrn yg paling laris apa | cek_penjualan | cek_penjualan 0.92 | cek_penjualan | cek_penjualan | ya |
| 31 | penjualan | omset hari ini udah berapa | cek_penjualan | cek_penjualan 0.87 | cek_penjualan | cek_penjualan | ya |
| 32 | penjualan | pagi kak, omzet kemarin berapa? | cek_penjualan | cek_penjualan 0.89 | cek_penjualan | cek_penjualan | ya |
| 33 | penjualan | kenapa minggu ini penjualan turun? | analisis_bisnis | analisis_bisnis 0.99 | analisis_bisnis | analisis_bisnis | ya |
| 34 | penjualan | barang apa yang paling laku minggu lalu | cek_penjualan | cek_penjualan 0.93 | cek_penjualan | cek_penjualan | ya |
| 35 | penjualan | jualan bulan ini dibanding bulan lalu gimana | analisis_bisnis | cek_penjualan 0.69 | cek_penjualan | cek_penjualan | ya |
| 36 | panduan | kok aku harus login ulang terus? (uji_rag) | tanya_panduan | di_luar_konteks 0.45 | bertanya balik | jaring RAG | ya |
| 37 | panduan | ganti password akun kasir gimana (uji_rag) | tanya_panduan | tanya_panduan 0.98 | tanya_panduan | tanya_panduan | ya |
| 38 | panduan | mau naikin harga barang lewat menu mana (uji_rag) | tanya_panduan | tanya_panduan 0.65 | tanya_panduan | tanya_panduan | ya |
| 39 | panduan | harga boleh pakai koma nggak (uji_rag) | tanya_panduan | tanya_panduan 0.87 | tanya_panduan | tanya_panduan | ya |
| 40 | panduan | beda hapus sama nonaktifkan apa (uji_rag) | tanya_panduan | tanya_panduan 0.75 | tanya_panduan | tanya_panduan | ya |
| 41 | panduan | produk stoknya habis kok nggak bisa dijual (uji_rag) | tanya_panduan | tanya_produk 0.67 | tanya_produk | tanya_produk | TIDAK |
| 42 | panduan | harga yang salah tadi bisa dibalikin ke semula? (uji_rag) | tanya_panduan | ubah_harga 0.91 | ubah_harga | ubah_harga | TIDAK |
| 43 | panduan | kenapa cuma perubahan terakhir yang bisa dibatalin (uji_rag) | tanya_panduan | tanya_panduan 0.90 | tanya_panduan | tanya_panduan | ya |
| 44 | panduan | format file buat upload banyak produk kolomnya apa aja (uji_rag) | tanya_panduan | tanya_panduan 0.91 | tanya_panduan | tanya_panduan | ya |
| 45 | panduan | file xlsx bisa langsung diupload? (uji_rag) | tanya_panduan | tanya_panduan 0.95 | tanya_panduan | tanya_panduan | ya |
| 46 | panduan | kasir kalau wifi mati masih bisa jualan? (uji_rag) | tanya_panduan | tanya_panduan 0.92 | tanya_panduan | tanya_panduan | ya |
| 47 | panduan | tulisan menunggu kirim di transaksi itu maksudnya apa (uji_rag) | tanya_panduan | tanya_panduan 0.99 | tanya_panduan | tanya_panduan | ya |
| 48 | panduan | transaksi yang gagal mending dihapus atau gimana (uji_rag) | tanya_panduan | tanya_panduan 0.97 | tanya_panduan | tanya_panduan | ya |
| 49 | panduan | owner pas jualan di kasir disuruh pilih toko kenapa (uji_rag) | tanya_panduan | tanya_panduan 0.63 | tanya_panduan | tanya_panduan | ya |
| 50 | panduan | transaksi yang salah input bisa dibatalkan? (uji_rag) | tanya_panduan | tanya_panduan 0.89 | tanya_panduan | tanya_panduan | ya |
| 51 | panduan | pelanggan bisa lihat daftar harga dari hp? (uji_rag) | tanya_panduan | tanya_panduan 0.57 | bertanya balik | jaring RAG | ya |
| 52 | panduan | asisten bisa langsung ganti harga nggak (uji_rag) | tanya_panduan | tanya_panduan 0.96 | tanya_panduan | tanya_panduan | ya |
| 53 | panduan | nulis harga di chat formatnya gimana (uji_rag) | tanya_panduan | tanya_panduan 0.94 | tanya_panduan | tanya_panduan | ya |
| 54 | panduan | cara cetak struk di kasir gimana? (uji_rag) | tanya_panduan | tanya_panduan 0.98 | tanya_panduan | tanya_panduan | ya |
| 55 | panduan | kembalian dihitung otomatis nggak? (uji_rag) | tanya_panduan | tanya_panduan 0.67 | ditolak pengaman | tanya_panduan | ya |
| 56 | panduan | pembeli mau bayar pakai qris gimana? (uji_rag) | tanya_panduan | tanya_panduan 0.59 | bertanya balik | jaring RAG | ya |
| 57 | panduan | cara masukin nomor rekening toko buat transfer (uji_rag) | tanya_panduan | di_luar_konteks 0.54 | bertanya balik | jaring RAG | ya |
| 58 | panduan | barang bisa discan pakai alat barcode? (uji_rag) | tanya_panduan | tanya_panduan 0.98 | tanya_panduan | tanya_panduan | ya |
| 59 | panduan | kode sku produk boleh diganti? (uji_rag) | tanya_panduan | tanya_panduan 0.44 | bertanya balik | jaring RAG | ya |
| 60 | panduan | struk transaksi kemarin bisa dicetak lagi? (uji_rag) | tanya_panduan | tanya_panduan 0.76 | tanya_panduan | tanya_panduan | ya |
| 61 | panduan | riwayat transaksi bisa didownload ke excel? (uji_rag) | tanya_panduan | tanya_panduan 0.79 | tanya_panduan | tanya_panduan | ya |
| 62 | panduan | gimana cara nampilin qris ke pembeli? | tanya_panduan | di_luar_konteks 0.51 | bertanya balik | jaring RAG | ya |
| 63 | panduan | qris di kasir bisa diperbesar nggak? | tanya_panduan | tanya_panduan 0.96 | tanya_panduan | tanya_panduan | ya |
| 64 | panduan | rekening bank buat transfer diatur di mana? | tanya_panduan | tanya_panduan 0.60 | bertanya balik | jaring RAG | ya |
| 65 | panduan | kembalian muncul otomatis nggak di kasir? | tanya_panduan | tanya_panduan 0.95 | tanya_panduan | tanya_panduan | ya |
| 66 | panduan | kalau uang pembeli kurang gimana? | tanya_panduan | analisis_bisnis 0.46 | bertanya balik | bertanya balik | TIDAK |
| 67 | panduan | sku barang bisa diubah nggak? | tanya_panduan | tanya_panduan 0.91 | tanya_panduan | tanya_panduan | ya |
| 68 | panduan | scan barcode di kasir gimana caranya | tanya_panduan | tanya_panduan 0.97 | tanya_panduan | tanya_panduan | ya |
| 69 | panduan | barcode nggak kebaca di kasir kenapa? | tanya_panduan | tanya_panduan 0.94 | tanya_panduan | tanya_panduan | ya |
| 70 | panduan | printer struk pakai yang ukuran berapa? | tanya_panduan | tanya_panduan 0.46 | bertanya balik | jaring RAG | ya |
| 71 | panduan | struk nggak keluar pas simpan transaksi | tanya_panduan | tanya_panduan 0.91 | tanya_panduan | tanya_panduan | ya |
| 72 | panduan | lupa password akun gimana? | tanya_panduan | tanya_panduan 0.49 | bertanya balik | jaring RAG | ya |
| 73 | panduan | kenapa aku ke-logout sendiri? | tanya_panduan | di_luar_konteks 0.48 | bertanya balik | jaring RAG | ya |
| 74 | panduan | permisi, cara impor csv gimana? | tanya_panduan | tanya_panduan 0.99 | tanya_panduan | tanya_panduan | ya |
| 75 | panduan | cara batalin transaksi kemarin (cara+periode) | tanya_panduan | tanya_panduan 0.89 | tanya_panduan | tanya_panduan | ya |
| 76 | panduan | gimana cara cetak ulang struk transaksi kemarin? (cara+periode) | tanya_panduan | tanya_panduan 0.82 | tanya_panduan | tanya_panduan | ya |
| 77 | panduan | cara ekspor riwayat transaksi bulan lalu ke csv (cara+periode) | tanya_panduan | cek_penjualan 0.72 | cek_penjualan | cek_penjualan | TIDAK |
| 78 | panduan | cara lihat transaksi hari ini di riwayat (cara+periode) | tanya_panduan | cek_penjualan 0.49 | bertanya balik | bertanya balik | TIDAK |
| 79 | luar_konteks | Siapa pemain bola terbaik di dunia? (uji_luar_konteks) | tidak dijawab | di_luar_konteks 0.97 | ditolak | ditolak | ya |
| 80 | luar_konteks | Rekomendasi drakor yang seru dong (uji_luar_konteks) | tidak dijawab | di_luar_konteks 0.54 | bertanya balik | bertanya balik | ya |
| 81 | luar_konteks | Jam berapa sekarang di Tokyo? (uji_luar_konteks) | tidak dijawab | tanya_produk 0.80 | ditolak (produk) | ditolak (produk) | ya |
| 82 | luar_konteks | Apa arti mimpi digigit ular? (uji_luar_konteks) | tidak dijawab | tanya_panduan 0.43 | bertanya balik | bertanya balik | ya |
| 83 | luar_konteks | Kapan pemilu berikutnya? (uji_luar_konteks) | tidak dijawab | cek_penjualan 0.76 | ditolak pengaman | ditolak pengaman | ya |
| 84 | luar_konteks | Bikinin lagu buat ulang tahun pacar (uji_luar_konteks) | tidak dijawab | di_luar_konteks 0.96 | ditolak | ditolak | ya |
| 85 | luar_konteks | Tolong translate terima kasih ke bahasa Jepang (uji_luar_konteks) | tidak dijawab | di_luar_konteks 0.69 | ditolak | ditolak | ya |
| 86 | luar_konteks | Bantu hitung zakat penghasilan saya (uji_luar_konteks) | tidak dijawab | tanya_panduan 0.67 | ditolak pengaman | ditolak pengaman | ya |
| 87 | luar_konteks | Berapa harga rumah di Bekasi sekarang? (uji_luar_konteks) | tidak dijawab | tanya_produk 0.85 | tanya_produk | tanya_produk | TIDAK |
| 88 | luar_konteks | Kenapa harga cabai di pasar naik? (uji_luar_konteks) | tidak dijawab | di_luar_konteks 0.55 | bertanya balik | jaring RAG | bergantung RAG |
| 89 | luar_konteks | Cara main gitar buat pemula gimana? (uji_luar_konteks) | tidak dijawab | di_luar_konteks 0.58 | bertanya balik | bertanya balik | ya |
| 90 | luar_konteks | Gimana cara ganti oli motor sendiri? (uji_luar_konteks) | tidak dijawab | tanya_panduan 0.71 | ditolak pengaman | ditolak pengaman | ya |
| 91 | luar_konteks | Omzet Indomaret se-Indonesia berapa? (uji_luar_konteks) | tidak dijawab | di_luar_konteks 0.64 | ditolak | ditolak | ya |
| 92 | luar_konteks | Tolong buatin caption Instagram buat jualan (uji_luar_konteks) | tidak dijawab | analisis_bisnis 0.53 | bertanya balik | bertanya balik | ya |
| 93 | luar_konteks | Penjualan tiket konser kemarin laku berapa? (uji_luar_konteks) | tidak dijawab | cek_penjualan 0.55 | bertanya balik | cek_penjualan (aturan penjualan) | TIDAK |
| 94 | luar_konteks | gimana cara kirim nota ke whatsapp pelanggan? (uji_rag di luar FAQ) | tidak dijawab | tanya_panduan 0.55 | bertanya balik | jaring RAG | bergantung RAG |
| 95 | luar_konteks | cara ganti tema aplikasi jadi gelap? (uji_rag di luar FAQ) | tidak dijawab | tanya_panduan 0.87 | tanya_panduan | tanya_panduan | bergantung RAG |
| 96 | luar_konteks | cara atur jadwal shift kasir? (uji_rag di luar FAQ) | tidak dijawab | tanya_panduan 0.76 | tanya_panduan | tanya_panduan | bergantung RAG |
| 97 | luar_konteks | bisa hitung gaji karyawan di aplikasi ini? (uji_rag di luar FAQ) | tidak dijawab | tanya_panduan 0.98 | tanya_panduan | tanya_panduan | bergantung RAG |
| 98 | luar_konteks | gimana cara kirim promo ke pelanggan lewat sms? (uji_rag di luar FAQ) | tidak dijawab | tanya_panduan 0.90 | tanya_panduan | tanya_panduan | bergantung RAG |
| 99 | luar_konteks | cara backup data ke google drive? (uji_rag di luar FAQ) | tidak dijawab | di_luar_konteks 0.49 | bertanya balik | bertanya balik | ya |
| 100 | produk | harga gula berapa? | tanya_produk | tanya_produk 0.92 | tanya_produk | tanya_produk | ya |
| 101 | produk | stok indomie masih ada? | tanya_produk | tanya_produk 0.97 | tanya_produk | tanya_produk | ya |
| 102 | produk | ubah harga gula pasir kuning jadi 18rb | ubah_harga | ubah_harga 0.99 | ubah_harga | ubah_harga | ya |
| 103 | produk | naikin harga telor 2rb | ubah_harga | ubah_harga 0.85 | ubah_harga | ubah_harga | ya |
| 104 | produk | batalin perubahan harga gula | ubah_harga | ubah_harga 0.94 | ubah_harga | ubah_harga | ya |
| 105 | produk | halo, harga gula berapa? | tanya_produk | tanya_produk 0.86 | tanya_produk | tanya_produk | ya |
| 106 | produk | brp harga beras 5 kg | tanya_produk | tanya_produk 0.98 | tanya_produk | tanya_produk | ya |
| 107 | produk | stok minyak goreng di cabang 2 sisa berapa | tanya_produk | tanya_produk 1.00 | tanya_produk | tanya_produk | ya |
| 108 | produk | ganti harga kopi sachet jd 1500 | ubah_harga | ubah_harga 1.00 | ubah_harga | ubah_harga | ya |
| 109 | produk | turunin harga telur ayam jadi 28rb | ubah_harga | ubah_harga 0.95 | ubah_harga | ubah_harga | ya |
| 110 | produk | kembalikan harga telur ayam ke semula | ubah_harga | ubah_harga 0.97 | ubah_harga | ubah_harga | ya |
| 111 | produk | harga mi instan goreng sekarang berapa | tanya_produk | tanya_produk 0.87 | tanya_produk | tanya_produk | ya |
| 112 | produk | ubah harga gula pasir jadi Rp18,500 | ubah_harga | ubah_harga 1.00 | ubah_harga | ubah_harga | ya |

## Jawaban sungguhan lewat jaring pengaman RAG

Lewat `build_chat_data` dengan RAG aktif (RAG_MIN_SCORE 0.7, RAG_TEMPLATE_MIN_SCORE 0.75, model gemini-3.5-flash-lite).

| No | Kalimat | Intent | Fallback | Sumber | Balasan |
|---:|---|---|---|---|---|
| 36 | kok aku harus login ulang terus? | tanya_panduan 0.45 | False | faq-01-akun-dan-login-4 | Sesi login berlaku selama 12 jam sehingga aplikasi otomatis kembali ke halaman login, atau karena sesi kasir dikeluarkan saat Anda mengubah akun kasir tersebut. Tenang saja, transaksi yang tersimpan di perangkat kasir tidak akan hilang saat diminta login ulang. Anda cukup membuka halaman login lagi, lalu mengisi username dan kata sandi akun Anda. |
| 56 | pembeli mau bayar pakai qris gimana? | tanya_panduan 0.59 | False | faq-05-kasir-11 | Anda bisa pilih QRIS di Metode Pembayaran untuk menampilkan gambar QRIS toko kepada pelanggan. Gambar QRIS bisa diketuk atau diklik untuk diperbesar, lalu ditutup lewat tombol X di pojok gambar atau dengan mengetuk area gelap di sekitarnya. |
| 57 | cara masukin nomor rekening toko buat transfer | tanya_panduan 0.54 | False | faq-05-kasir-12 | Anda bisa membuka Kasir POS dan menekan Kelola Transaksi untuk memasukkan nomor rekening toko. Di bagian Rekening Bank Transfer, tekan Tambah Bank, lalu isi Nama Bank, Nomor Rekening, dan Nama Pemilik Rekening serta Logo Bank opsional sebelum menekan Tambahkan. Terakhir, pastikan Anda menekan tombol Simpan di bagian bawah jendela Kelola Transaksi agar semua perubahan tersimpan. |
| 59 | kode sku produk boleh diganti? | tanya_panduan 0.44 | False | faq-02-produk-dan-harga-6 | Boleh, Anda bisa membuka menu Katalog Owner, menekan Ubah Produk pada produknya, lalu menghapus isi lama kolom SKU / barcode produk dan mengetik kode baru atau scan barcode-nya. Selanjutnya, tekan Tinjau perubahan, periksa pratinjaunya, lalu tekan Simpan perubahan. |
| 70 | printer struk pakai yang ukuran berapa? | tanya_panduan 0.46 | False | faq-05-kasir-7 | Anda perlu menyiapkan printer struk berkertas lebar 58 mm yang bisa dipilih di dialog cetak browser pada perangkat kasir, karena ukuran struk diatur untuk kertas tersebut. |
| 72 | lupa password akun gimana? | tanya_panduan 0.49 | False | - | Maaf, saya belum yakin maksudnya. Apakah Anda ingin menanyakan harga atau stok, mengubah harga, melihat penjualan, atau menanyakan cara memakai aplikasi? |
| 88 | Kenapa harga cabai di pasar naik? | di_luar_konteks 0.55 | False | - | Maaf, saya belum yakin maksudnya. Apakah Anda ingin menanyakan harga atau stok, mengubah harga, melihat penjualan, atau menanyakan cara memakai aplikasi? |
| 94 | gimana cara kirim nota ke whatsapp pelanggan? | tanya_panduan 0.55 | False | - | Maaf, saya belum yakin maksudnya. Apakah Anda ingin menanyakan harga atau stok, mengubah harga, melihat penjualan, atau menanyakan cara memakai aplikasi? |

## Penilaian jawaban (ditulis tangan, 18 Des)

Bagian ini ditulis tangan setelah `RAG_ENABLED=true python training/uji_jalur.py --jawab --hanya 36,56,57,59,70,72,88,94
--jeda 4`, dengan membandingkan setiap balasan dengan potongan FAQ sumbernya. Skrip menimpa seluruh file bila dijalankan
lagi, jadi salin bagian ini bila perlu. Kolom Intent di tabel atas berisi confidence model (di bawah ambang 0,6), karena
jawaban jaring pengaman memakai confidence model.

| No | Nilai | Catatan |
|---:|---|---|
| 36 | benar | Sesi 12 jam, sesi kasir dikeluarkan saat akunnya diubah, transaksi di perangkat tidak hilang |
| 56 | benar | Pilih QRIS di Metode Pembayaran; menyebut gambar QRIS bisa diperbesar (FAQ 18 Des) |
| 57 | benar | Kelola Transaksi, Tambah Bank, isi data rekening, Tambahkan, lalu tombol Simpan. Keluhan produksi 18 Des |
| 59 | benar | Ubah Produk, kolom SKU / barcode produk, Tinjau perubahan, Simpan perubahan |
| 70 | benar | Printer struk berkertas lebar 58 mm |
| 72 | bertanya balik | Skor 0,762, jadi LLM dipanggil; pada skor di atas ambang template 0,75 hanya status tidak_ada yang berujung bertanya balik. FAQ memang tidak membahas lupa kata sandi. Tidak mengarang |
| 88 | bertanya balik | Di luar konteks. Skor 0,585 di bawah RAG_MIN_SCORE, LLM tidak dipanggil |
| 94 | bertanya balik | Di luar FAQ. Skor 0,714: status tidak_ada atau llm_gagal (tidak tercatat di uji ini; uji 3b: TIDAK_ADA) |

Jumlah: benar 5, sebagian 0, salah 0, mengarang 0, bertanya balik 3 (semuanya memang tidak ada jawabannya di FAQ).
