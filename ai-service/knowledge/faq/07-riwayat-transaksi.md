# Riwayat transaksi

## Bagaimana cara melihat riwayat transaksi?

Buka menu Riwayat Transaksi, lalu atur rentang tanggal bila perlu. Owner dapat melihat transaksi dari kedua cabang
dan memilih cabang lewat filter Cabang. Kasir hanya dapat melihat riwayat transaksi cabangnya sendiri, dan hanya
untuk dibaca.

Sumber: frontend/src/pages/TransactionHistory.jsx

## Bagaimana cara mengubah atau membatalkan transaksi?

Hanya owner yang dapat mengubah atau membatalkan transaksi. Di Riwayat Transaksi, owner membuka transaksi untuk
mengubah isinya lalu menekan Simpan perubahan, atau menekan Batalkan transaksi. Transaksi yang dibatalkan tetap
terlihat dengan status Dibatalkan beserta siapa yang membatalkannya, dan stok barangnya dikembalikan.

Sumber: frontend/src/pages/TransactionHistory.jsx, backend/src/routes/transactions.js (PUT dan DELETE khusus owner)

## Kenapa transaksi tidak bisa diedit?

Transaksi yang sudah dibatalkan tidak dapat diedit lagi, dan aplikasi menampilkan pesan "Transaksi yang dibatalkan
tidak dapat diedit". Bila Anda kasir, riwayat transaksi hanya bisa dibaca; minta owner untuk mengubah atau
membatalkan transaksi.

Sumber: backend/src/routes/transactions.js
