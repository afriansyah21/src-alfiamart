# Impor produk dari CSV

## Bagaimana cara impor banyak produk sekaligus?

Di menu Katalog Owner, tekan Impor CSV, lalu Pilih berkas CSV. Bila belum punya format berkasnya, tekan Unduh contoh
berkas. Setelah berkas dipilih, aplikasi memproses semua baris dan menampilkan hasilnya: berapa produk yang
ditambahkan, diperbarui, dan baris mana yang gagal.

Sumber: frontend/src/components/ImportDialog.jsx, frontend/public/contoh-impor.csv

## Kolom apa saja yang harus ada di berkas CSV?

Berkas berisi kolom sku, nama, kategori, satuan, dan harga, dengan baris pertama sebagai judul kolom. Contoh satu
baris: BRS-5KG, Beras 5 kg, Sembako, karung, 69000. Harga ditulis sebagai angka bulat tanpa titik atau "Rp".
Satu kali impor paling banyak 1.000 baris.

Sumber: frontend/public/contoh-impor.csv, frontend/src/components/ImportDialog.jsx

## Apa yang terjadi bila SKU di berkas sudah ada di aplikasi?

Bila SKU sudah ada, produk itu diperbarui dan perubahan harganya tercatat di riwayat harga. Bila SKU belum ada,
produk baru ditambahkan. Satu SKU tidak boleh muncul dua kali dalam satu berkas; baris kedua akan ditolak dengan pesan
"SKU muncul lebih dari sekali dalam berkas".

Sumber: backend/src/routes/products.js (import)

## Kenapa sebagian baris impor gagal?

Baris yang salah, misalnya harga kosong, harga berisi huruf, atau kolom wajib tidak diisi, dilaporkan di bagian
Baris yang gagal beserta nomor barisnya. Baris lain yang benar tetap diproses, jadi satu baris salah tidak
menggagalkan seluruh impor. Perbaiki baris yang gagal, lalu impor ulang berkas itu.

Sumber: backend/src/routes/products.js (import), README.md (Impor massal)

## Bisakah impor langsung dari file Excel?

Belum. Aplikasi hanya menerima berkas CSV. Di Excel, simpan berkas lewat Simpan sebagai, lalu pilih format CSV UTF-8,
kemudian impor berkas CSV tersebut. Bila berkas bukan CSV, muncul pesan "Berkas harus berformat CSV".

Sumber: frontend/src/components/ImportDialog.jsx, README.md (Belum ada di starter ini)
