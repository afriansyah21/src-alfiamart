# Ketentuan menulis pertanyaan dan perintah di Asisten AI

## Bagaimana cara menulis pertanyaan supaya Asisten menjawab dengan tepat?

Tulis satu permintaan dalam satu pesan, dengan kalimat lengkap. Sebutkan nama produk, harga, waktu, atau cabang
bila berkaitan. Bahasa santai dan singkatan chat seperti "brp", "hrg", "kmrn", atau "jd" tetap bisa dipahami.
Satu pesan paling panjang 500 karakter.

Contoh yang baik: "harga gula pasir 1 kg berapa?", "ubah harga beras 5 kg jadi 70rb", "omzet kemarin di cabang 2".

Sumber: ai-service/app/schemas.py (message maksimal 500 karakter), ai-service/app/entities.py

## Kenapa Asisten tidak mengerti pesan lanjutan seperti "kalau minggu lalu?"

Asisten menebak maksud dari pesan terakhir saja, tanpa membaca percakapan sebelumnya. Karena itu, pesan pendek yang
bergantung pada pesan sebelumnya bisa salah dipahami. Tulis ulang pertanyaannya secara lengkap, misalnya "omzet
minggu lalu berapa?", bukan hanya "kalau minggu lalu?".

Sumber: ai-service/training/README.md (Keterbatasan)

## Bagaimana cara menyebut nama produk?

Tulis nama produk seperti di Katalog Owner, minimal kata pertamanya, misalnya "gula pasir", "beras 5 kg", atau
"minyak goreng 1 L". Ukuran seperti "1 kg", "500 gr", atau "1L" membantu membedakan produk yang mirip. Bila ada
beberapa produk yang cocok, misalnya hanya menulis "gula", Asisten menampilkan pilihannya atau bertanya produk yang
mana. Typo pada nama produk belum dikenali, jadi tulis namanya dengan benar.

Sumber: ai-service/app/product_match.py

## Bagaimana format perintah untuk mengubah harga?

Tulis nama produk dan harga barunya dalam satu kalimat, misalnya "ubah harga gula pasir jadi 18rb" atau "ganti harga
beras 5 kg ke Rp70.000". Penulisan harga yang dikenali di chat: 18000, 18.000, Rp18.000, 18rb, 18 ribu, 18k, 2 juta,
dan "delapan belas ribu". Berbeda dengan form produk dan impor CSV yang harus tanpa koma, di chat koma boleh dipakai
sebagai desimal bila diikuti rb, ribu, k, jt, atau juta: 18,5rb dibaca Rp18.500 dan 1,5jt dibaca Rp1.500.000. Untuk
pemisah ribuan pakai titik, misalnya 18.500, karena 18,500 tanpa rb tidak dikenali sebagai harga. Bila ada dua harga
dalam satu kalimat, misalnya "dari 17rb jadi 18rb", yang dipakai adalah harga terakhir.
Asisten hanya menampilkan pratinjau usulan; harga baru disimpan owner sendiri di Katalog Owner.

Sumber: ai-service/app/entities.py (_POLA_HARGA_ANGKA, _angka_dari_teks, _ambil_harga), ai-service/app/chat_flow.py

## Bagaimana cara meminta pembatalan perubahan harga lewat Asisten?

Tulis kata "batal" atau "kembalikan" beserta nama produknya, misalnya "batalkan perubahan harga telur ayam" atau
"kembalikan harga gula pasir". Asisten menyiapkan usulan pembatalan untuk perubahan harga terakhir produk itu yang
belum dibatalkan, sesuai aturan di riwayat harga.

Sumber: ai-service/app/chat_flow.py (_wants_revert, PriceRevert)

## Bagaimana cara menyebut waktu dan cabang?

Untuk waktu, gunakan: hari ini, kemarin, 7 hari terakhir, minggu ini, minggu lalu, bulan ini, atau bulan lalu.
Singkatan seperti "hr ini", "kmrn", "mgg lalu", dan "bln ini" juga dikenali. Untuk cabang, tulis "cabang 1",
"cabang 2", "Alfiamart 1", "Alfiamart 2", "toko 1", atau "cab 2". Bila cabang tidak disebut, stok
produk ditampilkan untuk kedua cabang.

Sumber: ai-service/app/entities.py (PERIODE, CABANG), ai-service/app/chat_flow.py

## Apa yang tidak bisa dilakukan Asisten?

Asisten tidak dapat mengubah harga atau data secara langsung, tidak memproses pembayaran, dan tidak menjawab
pertanyaan di luar urusan toko, misalnya cuaca, berita, atau harga barang yang tidak dijual toko. Pertanyaan seperti
itu ditolak dengan sopan. Untuk perubahan data, gunakan menu yang sesuai di aplikasi.

Sumber: ai-service/app/chat_flow.py, ai-service/app/domain_guard.py
