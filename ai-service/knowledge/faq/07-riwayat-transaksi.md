# Riwayat transaksi

## Bagaimana cara melihat riwayat transaksi?

Buka menu Riwayat Transaksi, lalu atur rentang tanggal bila perlu. Owner dapat melihat transaksi dari kedua cabang
dan memilih cabang lewat filter Cabang. Kasir hanya dapat melihat riwayat transaksi cabangnya sendiri, dan hanya
untuk dibaca.

Sumber: frontend/src/pages/TransactionHistory.jsx

## Bagaimana cara mengubah atau membatalkan transaksi?

Hanya owner yang dapat mengubah atau membatalkan transaksi. Di Riwayat Transaksi, owner menekan Detail pada
transaksinya, lalu menekan Ubah transaksi untuk mengganti metode pembayaran, waktu, barang, jumlah, atau harga satuan
dan menekan Simpan perubahan, atau menekan Batalkan transaksi. Transaksi yang dibatalkan tetap terlihat dengan status
Dibatalkan beserta waktu pembatalannya, dan stok barangnya dikembalikan.

Sumber: frontend/src/pages/TransactionHistory.jsx (Ubah transaksi, Batalkan transaksi), backend/src/routes/transactions.js (PUT dan DELETE khusus owner)

## Kenapa transaksi tidak bisa diedit?

Transaksi yang sudah dibatalkan tidak dapat diedit lagi, jadi tombol Ubah transaksi dan Batalkan transaksi tidak
muncul di detailnya. Bila Anda kasir, riwayat transaksi hanya bisa dibaca dan dicetak ulang struknya; minta owner
untuk mengubah atau membatalkan transaksi.

Sumber: frontend/src/pages/TransactionHistory.jsx (tombol owner hanya untuk transaksi yang belum dibatalkan), backend/src/routes/transactions.js (editTransaction)

## Bagaimana cara mencetak ulang struk?

Buka menu Riwayat Transaksi, tekan Detail pada transaksi yang dimaksud, lalu tekan Cetak Struk. Kasir dan owner
sama-sama bisa mencetak ulang struk. Nomor transaksi di struk cetak ulang sama dengan struk pertama, sedangkan barang,
total, metode bayar, dan waktunya mengikuti data transaksi saat ini, termasuk perubahan oleh owner. Transaksi yang
masih Menunggu Kirim belum ada di Riwayat Transaksi, jadi struknya baru bisa dicetak ulang setelah terkirim.

Sumber: frontend/src/pages/TransactionHistory.jsx (handlePrintReceipt, Cetak Struk), frontend/src/components/ReceiptPrint.jsx

## Bagaimana cara mengekspor riwayat transaksi ke CSV atau PDF?

Hanya owner yang bisa mengekspor. Di Riwayat Transaksi, atur filter bila perlu, lalu tekan Ekspor CSV atau Ekspor PDF
di bagian atas halaman. Yang diekspor adalah semua transaksi yang cocok dengan filter Dari tanggal, Sampai tanggal,
Cabang, dan Metode pembayaran, termasuk yang Dibatalkan, bukan hanya halaman yang sedang tampil. CSV berisi satu baris
per barang dengan pemisah titik koma, sedangkan PDF berisi satu baris per transaksi. Belum ada ekspor langsung ke
berkas Excel (.xlsx).

Sumber: frontend/src/pages/TransactionHistory.jsx (exportTransactions, Ekspor CSV, Ekspor PDF), frontend/src/utils/export.js, backend/src/routes/transactions.js (GET /export khusus owner)
