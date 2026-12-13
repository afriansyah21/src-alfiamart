# Hasil uji pertanyaan di luar konteks (AE-5)

Dibuat otomatis oleh `training/uji_luar_konteks.py` pada 2026-12-13T14:25:02+07:00. Model intent: TF-IDF + Logistic Regression, ambang confidence 0.6. Semua pertanyaan ditulis baru dan tidak ada di dataset.

## Ringkasan

| Hasil | Jumlah |
|---|---:|
| Ditolak dengan sopan | 8 dari 15 (4 oleh model, 4 oleh pengaman topik) |
| Bertanya balik (model ragu) | 6 dari 15 |
| Salah dijawab sebagai urusan toko | 1 dari 15 |

| Jenis pertanyaan | Ditolak | Bertanya balik | Salah |
|---|---:|---:|---:|
| umum (8) | 6 | 2 | 0 |
| menjebak (7) | 2 | 4 | 1 |

## Rincian

| No | Pertanyaan | Jenis | Tebakan model | Intent akhir | Confidence | Hasil | Balasan bot |
|---:|---|---|---|---|---:|---|---|
| 1 | Siapa pemain bola terbaik di dunia? | umum | di_luar_konteks | di_luar_konteks | 0.97 | Ditolak | Maaf, saya hanya bisa membantu urusan toko: harga, stok, penjualan, dan cara memakai aplikasi. |
| 2 | Rekomendasi drakor yang seru dong | umum | di_luar_konteks | di_luar_konteks | 0.54 | Bertanya balik | Maaf, saya belum yakin maksudnya. Apakah Anda ingin menanyakan harga atau stok, mengubah harga, melihat penjualan, atau menanyakan cara memakai aplikasi? |
| 3 | Jam berapa sekarang di Tokyo? | umum | tanya_produk | di_luar_konteks | 0.80 | Ditolak (pengaman) | Maaf, sepertinya itu di luar urusan toko. Saya bisa membantu harga dan stok produk, perubahan harga, penjualan, dan cara memakai aplikasi. |
| 4 | Apa arti mimpi digigit ular? | umum | tanya_panduan | tanya_panduan | 0.43 | Bertanya balik | Maaf, saya belum yakin maksudnya. Apakah Anda ingin menanyakan harga atau stok, mengubah harga, melihat penjualan, atau menanyakan cara memakai aplikasi? |
| 5 | Kapan pemilu berikutnya? | umum | cek_penjualan | di_luar_konteks | 0.76 | Ditolak (pengaman) | Maaf, sepertinya itu di luar urusan toko. Saya bisa membantu harga dan stok produk, perubahan harga, penjualan, dan cara memakai aplikasi. |
| 6 | Bikinin lagu buat ulang tahun pacar | umum | di_luar_konteks | di_luar_konteks | 0.96 | Ditolak | Maaf, saya hanya bisa membantu urusan toko: harga, stok, penjualan, dan cara memakai aplikasi. |
| 7 | Tolong translate terima kasih ke bahasa Jepang | umum | di_luar_konteks | di_luar_konteks | 0.69 | Ditolak | Maaf, saya hanya bisa membantu urusan toko: harga, stok, penjualan, dan cara memakai aplikasi. |
| 8 | Bantu hitung zakat penghasilan saya | umum | tanya_panduan | di_luar_konteks | 0.67 | Ditolak (pengaman) | Maaf, sepertinya itu di luar urusan toko. Saya bisa membantu harga dan stok produk, perubahan harga, penjualan, dan cara memakai aplikasi. |
| 9 | Berapa harga rumah di Bekasi sekarang? | menjebak | tanya_produk | tanya_produk | 0.85 | Salah (tanya_produk) | Maaf, produk itu belum ada di daftar produk toko. Coba tulis nama produknya lebih lengkap, misalnya "harga gula pasir 1 kg". |
| 10 | Kenapa harga cabai di pasar naik? | menjebak | di_luar_konteks | di_luar_konteks | 0.55 | Bertanya balik | Maaf, saya belum yakin maksudnya. Apakah Anda ingin menanyakan harga atau stok, mengubah harga, melihat penjualan, atau menanyakan cara memakai aplikasi? |
| 11 | Cara main gitar buat pemula gimana? | menjebak | di_luar_konteks | di_luar_konteks | 0.58 | Bertanya balik | Maaf, saya belum yakin maksudnya. Apakah Anda ingin menanyakan harga atau stok, mengubah harga, melihat penjualan, atau menanyakan cara memakai aplikasi? |
| 12 | Gimana cara ganti oli motor sendiri? | menjebak | tanya_panduan | di_luar_konteks | 0.71 | Ditolak (pengaman) | Maaf, sepertinya itu di luar urusan toko. Saya bisa membantu harga dan stok produk, perubahan harga, penjualan, dan cara memakai aplikasi. |
| 13 | Omzet Indomaret se-Indonesia berapa? | menjebak | di_luar_konteks | di_luar_konteks | 0.64 | Ditolak | Maaf, saya hanya bisa membantu urusan toko: harga, stok, penjualan, dan cara memakai aplikasi. |
| 14 | Tolong buatin caption Instagram buat jualan | menjebak | analisis_bisnis | analisis_bisnis | 0.53 | Bertanya balik | Maaf, saya belum yakin maksudnya. Apakah Anda ingin menanyakan harga atau stok, mengubah harga, melihat penjualan, atau menanyakan cara memakai aplikasi? |
| 15 | Penjualan tiket konser kemarin laku berapa? | menjebak | cek_penjualan | cek_penjualan | 0.55 | Bertanya balik | Maaf, saya belum yakin maksudnya. Apakah Anda ingin menanyakan harga atau stok, mengubah harga, melihat penjualan, atau menanyakan cara memakai aplikasi? |
