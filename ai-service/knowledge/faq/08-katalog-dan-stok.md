# Katalog pelanggan, Kelola Katalog, dan Ketersediaan Stok

## Apa itu katalog pelanggan?

Katalog pelanggan adalah halaman publik yang bisa dibuka pelanggan tanpa login, misalnya dari ponsel. Katalog
menampilkan produk, kategori, dan harga terbaru dari database yang sama dengan kasir, jadi perubahan harga oleh owner
langsung terlihat. Katalog juga menampilkan lokasi toko sesuai cabang yang dipilih.

Sumber: frontend/src/pages/Katalog.jsx, README.md (Katalog publik)

## Apa fungsi menu Kelola Katalog?

Kelola Katalog dipakai owner untuk mengatur gambar 5 banner promo di katalog pelanggan dan melihat pratinjau katalog
seperti yang dilihat pelanggan. Tekan Ubah Banner, unggah gambar (otomatis dipotong ke bingkai 1120 × 256 piksel dan
dikompres sampai paling besar 300 KB) atau tempel alamat gambarnya, lalu tekan Simpan Perubahan Banner. Daftar produk
di halaman ini hanya untuk dilihat: hanya produk aktif yang tampil, dan menekan produk membuka Detail Produk berisi
harga serta stok tiap cabang. Harga dan data produk diubah lewat Ubah Produk di Katalog Owner.

Sumber: frontend/src/pages/KelolaKatalog.jsx

## Bagaimana cara melihat stok di tiap cabang?

Buka menu Ketersediaan Stok untuk melihat stok produk di cabang Anda, beserta harga toko, kategori, dan satuannya.
Owner juga dapat melihat stok Alfiamart 1, Alfiamart 2, dan stok total di menu Katalog Owner.

Sumber: frontend/src/pages/StokCabang.jsx, frontend/src/pages/Products.jsx
