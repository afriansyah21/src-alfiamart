# Kasir POS

## Bagaimana cara mencatat transaksi di kasir?

Buka menu Kasir POS, klik produk atau scan barcode-nya untuk memasukkannya ke Keranjang Transaksi, dan atur jumlahnya
bila perlu. Pilih Metode Pembayaran (Tunai, QRIS, atau Transfer); untuk tunai, isi Uang Diterima. Tekan Simpan
Transaksi, lalu aplikasi membuka dialog cetak struk. Harga diambil otomatis dari data produk, jadi kasir tidak perlu
mengetik harga. Aplikasi tidak memeriksa apakah pembayaran QRIS atau transfer sudah masuk; metode pembayaran hanya
dicatat.

Sumber: frontend/src/pages/Kasir.jsx (Metode Pembayaran, submit, Simpan Transaksi), README.md (Kasir PWA)

## Kenapa owner diminta memilih cabang saat memakai kasir?

Akun kasir sudah terhubung ke satu cabang, sedangkan akun owner berlaku untuk kedua cabang. Karena itu owner harus
memilih cabang (Alfiamart 1 atau Alfiamart 2) di Cabang transaksi owner sebelum mencatat transaksi, supaya stok yang
berkurang adalah stok cabang yang benar. Selama cabang belum dipilih, daftar produk diganti tulisan "Pilih cabang
terlebih dahulu untuk melihat stok yang tersedia." dan tombol Simpan Transaksi tidak bisa ditekan. Mengganti cabang
akan mengosongkan keranjang.

Sumber: frontend/src/pages/Kasir.jsx (Cabang transaksi owner, ownerNeedsBranch, changeBranch)

## Kenapa muncul pesan stok tidak cukup atau stok habis?

Jumlah barang di keranjang tidak boleh melebihi stok cabang tersebut. Bila melebihi, kasir menampilkan pesan bahwa
jumlah melebihi stok yang tersedia, atau stok di toko ini habis. Periksa stok di menu Ketersediaan Stok, atau minta
owner memperbarui stok produk di Katalog Owner.

Sumber: frontend/src/pages/Kasir.jsx

## Bagaimana cara memastikan kasir memakai harga terbaru?

Kasir otomatis mengambil harga terbaru setiap kali online. Untuk memuat ulang secara manual, tekan tombol Perbarui
Katalog di halaman Kasir POS; bila berhasil muncul pesan "Harga terbaru berhasil dimuat". Tombol ini tidak bisa
dipakai saat offline.

Sumber: frontend/src/pages/Kasir.jsx (fetchPrices, Perbarui Katalog)

## Kapan struk dicetak di kasir?

Struk dicetak setiap kali kasir menekan Simpan Transaksi dan transaksinya tersimpan, juga saat Mode Offline. Langkahnya:
tekan Simpan Transaksi, lalu dialog cetak browser terbuka sendiri untuk struk transaksi itu; di dialog itu pilih printer
struk, lalu tekan Cetak. Transaksi sudah tersimpan sebelum dialog cetak muncul, jadi menutup dialog cetak tanpa
mencetak tidak membatalkan transaksi. Struk yang belum tercetak bisa dicetak ulang lewat tombol Cetak Struk di Riwayat
Transaksi setelah transaksinya terkirim ke server.

Sumber: frontend/src/pages/Kasir.jsx (submit, window.print), frontend/src/pages/TransactionHistory.jsx (Cetak Struk)

## Apa saja isi struk belanja?

Struk berisi logo, nama dan alamat toko, nomor transaksi, waktu, dan metode bayar. Setiap barang ditulis dengan nama,
jumlah × harga satuan, dan subtotal, lalu Total Item dan TOTAL. Pembayaran tunai juga mencantumkan Uang Diterima dan
Kembalian; transfer mencantumkan bank tujuan bila rekening dipilih di kasir. Nama kasir tidak dicetak. Di bagian bawah
tertulis "Terima kasih telah berbelanja!" dan bahwa barang yang sudah dibeli tidak dapat ditukar atau dikembalikan.

Sumber: frontend/src/components/ReceiptPrint.jsx

## Apa yang perlu disiapkan supaya struk bisa dicetak?

Siapkan printer struk berkertas lebar 58 mm yang bisa dipilih di dialog cetak browser pada perangkat kasir, karena
ukuran struk diatur untuk kertas 58 mm. Saat dialog cetak terbuka, pilih printer itu lalu cetak. Bila dialog cetak
tidak bisa dibuka, aplikasi menampilkan pesan "Dialog cetak gagal dibuka"; transaksi tetap tersimpan dan struknya
bisa dicetak ulang dari Riwayat Transaksi.

Sumber: frontend/src/index.css (@media print, @page 58mm), frontend/src/pages/Kasir.jsx (window.print)

## Bagaimana cara scan barcode di kasir?

Pakai alat pemindai barcode (scanner) yang tersambung ke perangkat kasir dan mengetikkan kode seperti keyboard,
diakhiri Enter. Di Kasir POS, scan barangnya tanpa mengeklik kolom apa pun: produk yang SKU / barcode produknya sama
langsung masuk ke keranjang, satu barang setiap kali scan. Bila kursor sedang di kolom pencarian, hasil scan hanya
menyaring daftar produk dan produknya perlu diklik. Scan juga bisa dipakai saat offline, tetapi scan lewat kamera
belum tersedia.

Sumber: frontend/src/pages/Kasir.jsx (pendengar scan barcode), frontend/src/utils/barcode.js

## Kenapa muncul pesan barcode tidak ditemukan di katalog?

Pesan "Barcode ... tidak ditemukan di katalog." muncul bila kode yang di-scan tidak sama persis dengan SKU / barcode
produk mana pun di perangkat kasir (huruf besar-kecil tidak dibedakan). Penyebabnya: barcode itu belum diisi sebagai
SKU / barcode produk, produknya sudah dihapus atau nonaktif, atau daftar produk di perangkat belum diperbarui setelah
owner menambah produk atau mengubah SKU. Minta owner memeriksa SKU / barcode produk di Katalog Owner, lalu tekan
Perbarui Katalog di Kasir POS saat online.

Sumber: frontend/src/utils/barcode.js, frontend/src/pages/Kasir.jsx, backend/src/routes/products.js (kasir hanya menerima produk aktif)

## Bagaimana cara mencatat pembayaran tunai dan kembalian?

Di Kasir POS, pilih Tunai di Metode Pembayaran, lalu isi kolom Uang Diterima dengan uang yang diberikan pelanggan.
Kembalian dihitung otomatis; bila uangnya kurang, tertulis "Kurang" beserta kekurangannya dengan warna merah.
Transaksi tunai tidak bisa disimpan bila Uang Diterima kosong atau lebih kecil dari total, dan muncul pesan "Uang
diterima minimal ... untuk pembayaran tunai." Uang Diterima dan Kembalian ikut tercetak di struk.

Sumber: frontend/src/pages/Kasir.jsx (payment tunai, submit), frontend/src/components/ReceiptPrint.jsx

## Bagaimana cara menerima pembayaran QRIS atau transfer?

Pilih QRIS di Metode Pembayaran untuk menampilkan gambar QRIS toko kepada pelanggan. Gambar QRIS bisa diketuk atau
diklik untuk diperbesar; tutup lagi lewat tombol X di pojok gambar atau dengan mengetuk area gelap di sekitarnya.
Pilih Transfer untuk menampilkan daftar rekening bank toko, lalu tekan rekening tujuan sampai bertanda Dipilih;
memilih rekening tidak wajib, tetapi hanya rekening yang dipilih yang tercetak di struk. Bila owner belum mengaturnya,
muncul tulisan "Gambar QRIS belum diunggah oleh Owner." atau "Rekening bank transfer belum ditambahkan oleh Owner."
Aplikasi tidak memeriksa apakah uangnya sudah masuk. Gambar QRIS dan rekening yang terakhir dimuat tetap tampil saat
offline.

Sumber: frontend/src/pages/Kasir.jsx (paymentSettings, payment qris dan transfer, qrisZoomed), frontend/src/components/ReceiptPrint.jsx

## Bagaimana cara owner mengatur gambar QRIS dan rekening bank?

Owner membuka Kasir POS, lalu menekan Kelola Transaksi. Di bagian Foto QRIS, tekan Upload QRIS untuk memasang gambar
QRIS toko, atau Hapus untuk membuangnya. Di bagian Rekening Bank Transfer, tekan Tambah Bank, isi Nama Bank, Nomor
Rekening, dan Nama Pemilik Rekening (Logo Bank opsional), lalu tekan Tambahkan; rekening yang ada bisa diubah atau
dihapus lewat ikon Edit Bank dan Hapus Bank. Semua perubahan baru tersimpan setelah menekan tombol Simpan di bagian
bawah jendela Kelola Transaksi. Perangkat kasir memakai pengaturan baru saat halaman Kasir POS dibuka dalam keadaan
online.

Sumber: frontend/src/components/KelolaTransaksiModal.jsx (handleSaveAll, tombol Simpan), frontend/src/pages/Kasir.jsx (Kelola Transaksi, GET /payment-settings), backend/src/routes/paymentSettings.js (PUT khusus owner)
