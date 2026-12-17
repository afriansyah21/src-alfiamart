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

Di kolom Harga form produk (Tambah Produk dan Ubah Produk di Katalog Owner) dan kolom harga berkas CSV untuk impor,
harga ditulis dalam rupiah sebagai angka bulat tanpa koma dan tanpa angka desimal, misalnya 18000, paling besar
Rp100.000.000. Kolom ini hanya membaca angkanya; tanda lain seperti Rp, titik, dan koma dibuang tanpa pesan, jadi 18,5
terbaca 185 dan 18rb terbaca 18. Karena itu, periksa harga di pratinjau sebelum menyimpan. Kolom Harga yang kosong di
form ditolak dengan pesan "Harga wajib diisi dengan angka". Aturan tanpa koma ini tidak berlaku untuk chat Asisten AI:
di chat, penulisan seperti 18rb dan 18,5rb tetap dikenali; lihat format perintah untuk mengubah harga.

Sumber: frontend/src/format.js (parsePrice), frontend/src/components/ProductForm.jsx (validate), frontend/src/components/ImportDialog.jsx (toApiRow), backend/src/schemas.js (price: bilangan bulat 0 sampai 100.000.000)

## Apa bedanya Nonaktifkan dan Hapus produk?

Produk yang dinonaktifkan lewat tombol Nonaktifkan tetap ada di Katalog Owner dengan status Nonaktif, tetapi tidak
bisa dijual oleh kasir dan tidak muncul di katalog pelanggan. Produk itu bisa diaktifkan kembali lewat tombol
Aktifkan Kembali. Hapus Produk menghapus produk beserta riwayat harganya secara permanen bila produk itu belum pernah
dipakai di transaksi. Bila produk sudah pernah terjual, produk itu disembunyikan dari Katalog Owner, Kasir POS, dan
katalog pelanggan, tetapi tetap tercatat di Riwayat Transaksi. Produk yang sudah dihapus tidak bisa dikembalikan dari
aplikasi, jadi pakai Nonaktifkan bila produk itu mungkin dijual lagi.

Sumber: frontend/src/pages/Products.jsx, backend/src/routes/products.js (searchProducts dan router.delete, kolom deleted_at)

## Kenapa produk saya tiba-tiba berstatus nonaktif?

Bila stok total produk (Alfiamart 1 ditambah Alfiamart 2) menjadi 0, karena terjual habis atau karena stoknya diubah
menjadi 0, aplikasi otomatis menonaktifkan produk itu sehingga tidak bisa dijual. Produk aktif lagi saat owner
mengisi ulang stoknya lewat Ubah Produk di Katalog Owner lalu menekan Simpan perubahan. Menyimpan Ubah Produk dengan
stok lebih dari 0 juga mengaktifkan kembali produk yang sengaja dinonaktifkan owner. Membatalkan atau mengubah
transaksi yang mengembalikan stok hanya mengaktifkan lagi produk yang nonaktif karena terjual habis, bukan produk yang
sengaja dinonaktifkan owner.

Sumber: backend/src/routes/products.js (router.patch), backend/src/routes/transactions.js (setBranchStock, kolom auto_disabled_by_stock), frontend/src/components/ProductForm.jsx (save: is_active bila stok > 0)

## Bagaimana cara mengubah SKU atau barcode produk?

Buka menu Katalog Owner, tekan Ubah Produk pada produknya, lalu hapus isi lama kolom SKU / barcode produk dan ketik
kode baru atau scan barcode-nya. Tekan Tinjau perubahan, periksa pratinjaunya, lalu tekan Simpan perubahan. Riwayat
harga dan riwayat transaksi produk itu tidak berubah. Perangkat kasir baru mengenali kode baru setelah daftar
produknya diperbarui, yaitu saat Kasir POS dibuka dalam keadaan online atau setelah menekan Perbarui Katalog.

Sumber: frontend/src/components/ProductForm.jsx, backend/src/routes/products.js (router.patch), frontend/src/pages/Kasir.jsx (fetchPrices)

## Apa aturan mengisi SKU / barcode produk?

SKU / barcode produk wajib diisi, paling banyak 50 karakter, dan harus unik. Bila kosong muncul pesan "SKU wajib
diisi"; bila kodenya sudah dipakai produk lain, penyimpanan ditolak dengan pesan "SKU ... sudah dipakai produk lain".
SKU milik produk yang sudah dihapus tetapi pernah terjual tetap terpakai, jadi tidak bisa dipakai untuk produk lain.
Untuk barang berbarcode, isi SKU dengan angka barcode di kemasan supaya barang itu bisa di-scan di Kasir POS.

Sumber: frontend/src/components/ProductForm.jsx (validate), backend/src/schemas.js (sku maks. 50), backend/src/routes/products.js (SKU_EXISTS, router.delete), db/schema.sql (sku UNIQUE), frontend/src/utils/barcode.js
