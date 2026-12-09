# Riwayat dan pembatalan perubahan harga

## Bagaimana cara melihat riwayat perubahan harga?

Di menu Katalog Owner, tekan tombol Riwayat Perubahan Harga pada produk yang ingin dilihat. Riwayat menampilkan harga
lama, harga baru, waktu perubahan, dan siapa yang mengubahnya. Perubahan dari form produk, dari impor CSV, dan dari
pembatalan semuanya tercatat. Bila belum pernah diubah, muncul tulisan "Belum ada perubahan harga."

Sumber: frontend/src/components/PriceHistory.jsx, backend/src/routes/products.js

## Bagaimana cara membatalkan perubahan harga?

Buka Riwayat Perubahan Harga produk tersebut, lalu batalkan perubahan yang paling atas. Harga produk dikembalikan ke
harga sebelum perubahan itu, dan muncul pesan "Harga dikembalikan ke ...". Pembatalan juga tercatat sebagai
perubahan baru di riwayat.

Sumber: frontend/src/components/PriceHistory.jsx, backend/src/routes/products.js (revert)

## Kenapa muncul pesan "Hanya perubahan harga terakhir yang dapat dibatalkan"?

Aplikasi hanya mengizinkan pembatalan perubahan harga terakhir yang belum dibatalkan, supaya urutan harga tetap
jelas. Untuk kembali ke harga yang lebih lama, batalkan perubahan satu per satu dari yang paling baru, atau ubah
harganya langsung lewat Ubah Produk.

Sumber: backend/src/routes/products.js (NOT_LATEST)

## Kenapa muncul pesan "Perubahan ini sudah dibatalkan" atau "Pembuatan produk tidak dapat dibatalkan"?

"Perubahan ini sudah dibatalkan" muncul bila perubahan yang sama dibatalkan dua kali. "Pembuatan produk tidak dapat
dibatalkan dari riwayat harga" muncul bila baris yang dipilih adalah saat produk pertama kali ditambahkan, karena
tidak ada harga sebelumnya untuk dikembalikan. Untuk menghapus produk, pakai tombol Hapus Produk.

Sumber: backend/src/routes/products.js (ALREADY_REVERTED, NOT_REVERTIBLE)
