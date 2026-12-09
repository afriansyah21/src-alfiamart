# Katalog pelanggan, Kelola Katalog, dan Ketersediaan Stok

## Apa itu katalog pelanggan?

Katalog pelanggan adalah halaman publik yang bisa dibuka pelanggan tanpa login, misalnya dari ponsel. Katalog
menampilkan produk, kategori, dan harga terbaru dari database yang sama dengan kasir, jadi perubahan harga oleh owner
langsung terlihat. Katalog juga menampilkan lokasi toko sesuai cabang yang dipilih.

Sumber: frontend/src/pages/Katalog.jsx, README.md (Katalog publik)

## Apa fungsi menu Kelola Katalog?

Kelola Katalog dipakai owner untuk mengatur tampilan katalog pelanggan, misalnya gambar banner, dan melihat pratinjau
katalog per cabang. Gambar banner berukuran 1120 × 256 piksel dengan ukuran berkas paling besar 300 KB.
Harga dan data produk tidak diubah di sini, melainkan di Katalog Owner. **[cek FS]**

Sumber: frontend/src/pages/KelolaKatalog.jsx

## Bagaimana cara melihat stok di tiap cabang?

Buka menu Ketersediaan Stok untuk melihat stok produk di cabang Anda, beserta harga toko, kategori, dan satuannya.
Owner juga dapat melihat stok Alfiamart 1, Alfiamart 2, dan stok total di menu Katalog Owner.

Sumber: frontend/src/pages/StokCabang.jsx, frontend/src/pages/Products.jsx
