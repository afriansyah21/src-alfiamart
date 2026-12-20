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

Dashboard analitik dibuka lewat menu Analitik dan hanya dapat dilihat oleh owner; kasir tidak dapat membukanya.
Halaman Dasbor Analitik menampilkan dasbor penjualan buatan tim Data Science di dalam aplikasi, berisi tren
penjualan, produk terlaris, stok, dan prediksi 7 hari. Bila lebih dari 12 jam tidak dibuka, dasbor tertidur: tekan
Bangunkan dasbor, lalu klik tombol biru di jendela kecil yang terbuka, dan dasbor menyala dalam sekitar 30 detik.
Tombol Muat ulang dasbor memuat ulang tampilannya.

Sumber: frontend/src/pages/DasborAnalitik.jsx, frontend/src/components/responsiveNav.js, frontend/src/components/Layout.jsx, frontend/src/App.jsx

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

## Bagaimana kalau lupa kata sandi?

Halaman login tidak punya pilihan lupa kata sandi, dan aplikasi tidak bisa mengirim kata sandi baru lewat email. Bila
kasir lupa kata sandi, owner menggantinya lewat menu Akun: isi Kata Sandi Baru (minimal 6 karakter) pada kartu akun
kasir itu, lalu tekan Simpan Perubahan, tanpa perlu tahu kata sandi lamanya. Bila owner sendiri lupa, owner bisa
mengganti kata sandinya dengan cara yang sama selama masih login di salah satu perangkat. Bila owner sudah tidak bisa
login sama sekali, aplikasi tidak punya cara untuk memulihkannya; kata sandi hanya bisa diatur ulang langsung di
database oleh tim pengembang.

Sumber: frontend/src/pages/Login.jsx, frontend/src/pages/Akun.jsx, backend/src/routes/auth.js, backend/src/routes/users.js
