# Mode offline kasir

## Apakah kasir tetap bisa dipakai saat internet mati?

Bisa. Saat internet putus, halaman Kasir POS menampilkan Mode Offline. Transaksi tetap bisa dicatat dan disimpan di
perangkat kasir, dengan pesan "Tersimpan di perangkat (offline)". Kasir memakai salinan daftar produk dan harga
terakhir yang tersimpan di perangkat. Setelah internet kembali, transaksi dikirim otomatis ke server.

Sumber: frontend/src/pages/Kasir.jsx, README.md (Cara kerja mode offline kasir)

## Apa arti status Menunggu Kirim, Terkirim, dan Gagal di kasir?

Menunggu Kirim artinya transaksi sudah tersimpan di perangkat tetapi belum sampai ke server, biasanya karena
internet putus. Terkirim artinya transaksi sudah tersimpan di server. Gagal artinya server menolak transaksi itu,
beserta alasannya. Untuk transaksi Gagal, kasir dapat menekan Coba Lagi atau Buang.

Sumber: frontend/src/pages/Kasir.jsx (STATUS), README.md (Cara kerja mode offline kasir)

## Kapan transaksi offline dikirim ke server?

Aplikasi mencoba mengirim transaksi saat transaksi disimpan, saat koneksi internet kembali, dan setiap 20 detik
selama masih ada transaksi yang Menunggu Kirim. Transaksi yang sama tidak akan tersimpan dua kali di server, walaupun
terkirim ulang. Gangguan jaringan tidak mengubah status menjadi Gagal; status Gagal hanya muncul bila server
menolaknya.

Sumber: frontend/src/offline/sync.js, README.md (Sinkronisasi, Kirim ulang aman)

## Apa yang terjadi bila saya menekan Buang pada transaksi?

Buang menghapus transaksi itu dari antrean di perangkat kasir, dan datanya tidak dapat dikembalikan. Aplikasi akan
meminta konfirmasi lebih dulu. Pakai Buang hanya untuk transaksi Gagal yang memang salah dan tidak perlu dikirim.

Sumber: frontend/src/pages/Kasir.jsx (discard)

## Apa saja batasan mode offline?

Halaman kasir dan daftar harga harus dibuka minimal sekali saat online di perangkat itu. Login pertama membutuhkan
internet. Harga yang dipakai saat offline adalah harga terakhir yang tersimpan di perangkat, jadi perubahan harga
oleh owner baru terlihat setelah kasir online lagi. Menghapus data browser akan menghapus transaksi yang belum
terkirim.

Sumber: README.md (Keterbatasan yang perlu dipahami)
