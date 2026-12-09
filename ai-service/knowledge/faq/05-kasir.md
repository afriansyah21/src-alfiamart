# Kasir POS

## Bagaimana cara mencatat transaksi di kasir?

Buka menu Kasir POS, pilih produk dan jumlahnya ke keranjang, lalu pilih metode pembayaran (Tunai, QRIS, atau
Transfer) dan simpan transaksi. Harga diambil otomatis dari data produk, jadi kasir tidak perlu mengetik harga.
Metode pembayaran hanya dicatat; aplikasi tidak memproses pembayaran QRIS atau transfer.

Sumber: frontend/src/pages/Kasir.jsx, README.md (Kasir PWA)

## Kenapa owner diminta memilih cabang saat memakai kasir?

Akun kasir sudah terhubung ke satu cabang, sedangkan akun owner berlaku untuk kedua cabang. Karena itu owner harus
memilih cabang transaksi (Alfiamart 1 atau Alfiamart 2) sebelum menyimpan, supaya stok yang berkurang adalah stok
cabang yang benar. Bila belum dipilih, muncul pesan "Pilih cabang sebelum menyimpan transaksi."

Sumber: frontend/src/pages/Kasir.jsx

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
