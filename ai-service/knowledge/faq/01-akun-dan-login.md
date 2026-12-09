# Akun dan login

## Bagaimana cara masuk ke aplikasi?

Buka halaman login, lalu isi username dan kata sandi akun Anda. Login tidak memakai email. Owner akan diarahkan ke
halaman Katalog Owner, sedangkan kasir diarahkan ke halaman Kasir POS. Login pertama di sebuah perangkat membutuhkan
koneksi internet.

Sumber: frontend/src/pages/Login.jsx, frontend/src/App.jsx, catatan pemeriksaan FS

## Apa bedanya akun owner dan akun kasir?

Owner dapat mengelola semua fitur: produk dan harga, impor CSV, riwayat harga, Kelola Katalog, dashboard analitik,
Asisten AI, akun, kasir, dan riwayat transaksi kedua cabang. Kasir hanya dapat memakai Kasir POS, Ketersediaan Stok,
dan Riwayat Transaksi. Setiap akun kasir terhubung ke satu cabang (Alfiamart 1 atau Alfiamart 2). Pelanggan tidak
perlu login untuk melihat katalog.

Sumber: frontend/src/App.jsx, frontend/src/components/Layout.jsx, catatan pemeriksaan FS

## Apa itu dashboard analitik?

Dashboard analitik hanya dapat dilihat oleh owner. Dashboard ini menampilkan ringkasan kondisi penjualan toko untuk
membantu owner mengambil keputusan. Kasir tidak dapat membuka dashboard ini. **[cek FS: nama menu dan isi utamanya,
misalnya omzet, produk terlaris, atau grafik per cabang]**

Sumber: catatan pemeriksaan FS

## Kenapa saya tiba-tiba diminta login lagi?

Sesi login berlaku 12 jam. Setelah itu aplikasi otomatis kembali ke halaman login. Sesi kasir juga otomatis
dikeluarkan bila owner mengubah akun kasir tersebut. Transaksi yang tersimpan di perangkat kasir tidak hilang
saat diminta login ulang.

Sumber: backend/.env.example (JWT_EXPIRES_IN=12h), frontend/src/pages/Akun.jsx, README.md (Cara kerja mode offline kasir)

## Bagaimana cara mengubah username atau kata sandi akun?

Owner membuka menu Akun, lalu memilih akun yang ingin diubah. Kata sandi baru boleh dikosongkan bila tidak ingin
diganti. Bila diisi, kata sandi minimal 6 karakter. Mengubah akun kasir akan mengeluarkan sesi kasir yang sedang
memakai akun itu.

Sumber: frontend/src/pages/Akun.jsx
