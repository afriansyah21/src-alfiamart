# Asisten AI

## Apa saja yang bisa ditanyakan ke Asisten AI?

Asisten AI hanya untuk owner. Owner bisa menanyakan harga dan stok produk, meminta perubahan harga, menanyakan
penjualan, dan menanyakan cara memakai aplikasi. Contoh: "harga beras 5 kg berapa?", "ganti harga gula pasir jadi
18rb", "berapa omzet kemarin?", atau "bagaimana cara impor produk?". Pertanyaan di luar urusan toko akan ditolak
dengan sopan.

Sumber: frontend/src/components/OwnerChat.jsx, ai-service/app/chat_flow.py

## Apakah Asisten AI bisa mengubah harga langsung?

Tidak. Bila owner meminta perubahan harga, Asisten menampilkan Pratinjau usulan harga berisi harga saat ini dan
harga usulan. Usulan itu tidak mengubah harga. Untuk menyimpannya, owner mengubah harga sendiri lewat Ubah Produk di
Katalog Owner, lalu Tinjau perubahan dan Simpan perubahan. **[cek FS: teks di kartu usulan menyebut "Kelola Katalog",
padahal harga diubah di Katalog Owner. Mana yang benar?]**

Sumber: frontend/src/components/OwnerChat.jsx (ActionPreview), ai-service/app/schemas.py (PriceProposal)

## Kenapa Asisten bertanya balik atau tidak menjawab?

Asisten bertanya balik bila belum yakin maksud pesannya, atau bila ada lebih dari satu produk yang cocok, misalnya
"gula" padahal ada beberapa jenis gula. Balas dengan kalimat lengkap yang lebih jelas, misalnya "ubah harga gula
pasir 1 kg jadi 18rb", bukan hanya "yang pasir", karena Asisten tidak membaca pesan sebelumnya. Bila data belum
bisa diambil, Asisten menyampaikannya dan aplikasi lain tetap bisa dipakai seperti biasa.

Sumber: ai-service/app/chat_flow.py

## Apa arti tulisan Sumber dan Jawaban cadangan di bawah jawaban Asisten?

Sumber menunjukkan data yang dipakai untuk menjawab, misalnya produk tertentu atau bagian panduan. Jawaban cadangan
muncul bila layanan AI sedang terbatas, misalnya kuota habis atau lambat, sehingga jawaban dibuat otomatis dari
template tanpa AI.

Sumber: frontend/src/components/OwnerChat.jsx, ai-service/app/schemas.py (fallback)
