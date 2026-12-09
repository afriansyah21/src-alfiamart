# Produk dan harga

## Bagaimana cara menambah produk baru?

Buka menu Katalog Owner, lalu tekan Tambah Produk. Isi SKU, nama produk, kategori, satuan, harga, dan stok untuk
Alfiamart 1 dan Alfiamart 2. Gambar dan deskripsi produk boleh ditambahkan. SKU dan nama produk wajib diisi.
Tekan Tambah produk untuk menyimpan.

Sumber: frontend/src/pages/Products.jsx, frontend/src/components/ProductForm.jsx

## Bagaimana cara mengubah harga produk?

Buka menu Katalog Owner, cari produknya, lalu tekan tombol Ubah Produk. Ganti harganya, lalu tekan Tinjau perubahan.
Aplikasi menampilkan pratinjau berisi data lama dan data baru. Bila sudah benar, tekan Simpan perubahan. Harga baru
langsung dipakai oleh Kasir POS dan katalog pelanggan, karena semuanya membaca database yang sama. Setiap perubahan
harga tercatat di riwayat harga.

Sumber: frontend/src/components/ProductForm.jsx, backend/src/routes/products.js, README.md (Satu database)

## Aturan penulisan harga apa saja?

Harga ditulis dalam rupiah sebagai bilangan bulat, misalnya 18000. Harga tidak boleh memakai koma atau angka desimal. Harga tidak boleh negatif dan
paling besar Rp100.000.000. Bila aturan ini dilanggar, aplikasi menolak dan menampilkan pesannya, misalnya
"Harga harus berupa angka" atau "Harga tidak boleh negatif".

Sumber: backend/src/schemas.js, README.md (Harga = integer rupiah)

## Apa bedanya Nonaktifkan dan Hapus produk?

Produk yang dinonaktifkan tidak lagi muncul untuk dijual, tetapi datanya tetap ada dan bisa diaktifkan kembali
lewat tombol Aktifkan Kembali. Hapus Produk menghapus produk secara permanen bila produk itu belum pernah dipakai di
transaksi. Bila produk sudah pernah terjual, Hapus hanya menonaktifkannya, supaya riwayat transaksi tetap utuh.

Sumber: frontend/src/pages/Products.jsx, backend/src/routes/products.js (router.delete)

## Kenapa produk saya tiba-tiba berstatus nonaktif?

Bila stok total produk (Alfiamart 1 ditambah Alfiamart 2) menjadi 0, aplikasi otomatis menonaktifkan produk itu,
sehingga tidak bisa dijual. Produk akan otomatis aktif lagi saat stoknya diisi ulang di Katalog Owner. Produk yang
sengaja dinonaktifkan owner lewat tombol Nonaktifkan tetap nonaktif sampai diaktifkan kembali lewat tombol Aktifkan
Kembali. **[cek FS: kalimat terakhir ini disimpulkan dari kolom `auto_disabled_by_stock` di database]**

Sumber: backend/src/routes/products.js (stok 0 menonaktifkan produk), catatan pemeriksaan FS
