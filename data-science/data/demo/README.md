# Data demo (SIMULASI)

> ⚠️ **Bukan penjualan asli.** Data ini dibuat program untuk demo kartu ringkasan dan chat penjualan.

Versi kecil dari [data simulasi analisis](../dummy/README.md), dibuat oleh [`buat_data_demo.py`](buat_data_demo.py).
SKU, `id` produk, kategori, harga awal, kasir, dan pola penjualannya sama dengan data analisis. Data analisis di
`../dummy/` tidak ikut berubah.

**Nama dan satuan produk mengikuti laporan stok asli toko** (permintaan Septian, 12 Des 2026), misalnya
`MINYAK GORENG MITRA 1L` dan `Sampoerna Mild 16`, dengan satuan `PCS` seperti di laporan asli. Yang diambil dari data
asli hanya nama dan satuan. Harga jual, stok, dan jumlah terjual tetap simulasi, karena laporan asli tidak memuat
harga jual dan data asli toko tidak disimpan di repo. Kategori tetap buatan sendiri, karena kolom kategori di laporan
asli isinya sama semua.

Saat demo chat, sebut produk seperti namanya di aplikasi, misalnya "harga indomie goreng" atau "stok sampoerna mild".
Nama asli memakai merek dan singkatan (`MG`, `KLG`, `PCH`), jadi kata umum seperti "kopi sachet" belum tentu cocok
dengan produk mana pun.

| | Data analisis (`../dummy/`) | Data demo (folder ini) |
|---|---|---|
| Periode | 1 Jun - 30 Nov 2026 | **1 Okt - 21 Des 2026** (sehari sebelum demo 22 Des) |
| Nota per hari (awal periode) | 200 + 135 | **50 + 35** |
| Baris item | 118.691 | **13.019** (Okt 4.878, Nov 4.745, 1-21 Des 3.396) |
| Perubahan harga | Jul - Nov | **14-21 Des** (7 hari terakhir) |

Setiap bulan di bawah 5.000 baris item, jadi layanan AI cukup mengambil satu halaman `/export/transactions` per bulan.

## File

Nama dan formatnya sama dengan `../dummy/`, jadi loader yang sama bisa dipakai:

| File | Format sama dengan | Isi |
|---|---|---|
| `transaksi.csv.gz` | `GET /export/transactions` | 1 baris per item, waktu WIB (`+07:00`) |
| `produk.csv` | `GET /export/products` | 28 produk; `price` = harga **sesudah** semua perubahan; stok per cabang |
| `riwayat_harga.csv` | `GET /export/price-history` | 28 baris impor awal + 7 perubahan manual |

`cashier_id`, `product_id`, dan `changed_by` adalah UUID buatan. Saat dimuat ke database, cocokkan produk lewat `sku`
dan kasir lewat nama atau cabang. Database yang diisi `backend/scripts/seed.js` masih memakai nama lama (misalnya
"Beras 5 kg"), jadi saat memuat data demo, perbarui juga `name` dan `unit` produk dari `produk.csv` (cocokkan lewat
`sku`). Tanpa itu, nama di katalog berbeda dengan nama di transaksi demo.

## Perubahan harga

Masukkan perubahan berikut lewat dasbor aplikasi **dengan urutan yang sama**. Telur diubah dua kali.

| Berlaku sejak | SKU | Produk | Harga lama | Harga baru |
|---|---|---|---|---|
| 14 Des 2026 | `MNY-1L` | MINYAK GORENG MITRA 1L | 18.000 | 19.000 |
| 16 Des 2026 | `TLR-1KG` | TELOR | 29.000 | 31.000 |
| 17 Des 2026 | `GLA-1KG` | GULA PASIR KUNING | 17.500 | 18.000 |
| 18 Des 2026 | `RKK-A` | Magnum Filter Black 12 | 24.000 | 25.000 |
| 19 Des 2026 | `BRS-5KG` | BERAS SANIA 5KG | 68.000 | 70.000 |
| 20 Des 2026 | `TLR-1KG` | TELOR | 31.000 | 30.000 |
| 21 Des 2026 | `KPI-SCT` | Indocafe Coffeemix | 2.000 | 2.500 |

Hal yang perlu diperhatikan:

- Sebelum perubahan dimasukkan, harga produk di database harus masih **harga lama**. Harga lama ini sama dengan
  `backend/scripts/seed.js`. Kalau harga dimuat dari `produk.csv`, perubahannya sudah ikut masuk, jadi tidak ada yang
  perlu diubah lagi lewat dasbor.
- Waktu perubahan di database adalah saat perubahan itu dimasukkan, bukan tanggal di tabel. Kalau kartu perubahan harga
  perlu tanggal yang persis, muat `riwayat_harga.csv`: harga baru berlaku sejak toko buka, dan tercatat diubah owner
  pukul 21.30 malam sebelumnya.

## Memuat ke database

`muat_ke_database.mjs` memuat data demo ke database yang tertulis di `backend/.env`. Hanya butuh Node dan `npm install`
di folder `backend` (tidak butuh Python). Jalankan dari folder `backend`:

```powershell
node --env-file=.env ../data-science/data/demo/muat_ke_database.mjs --cek     # periksa isi database dan rencana, tidak ada yang diubah
node --env-file=.env ../data-science/data/demo/muat_ke_database.mjs           # muat
node --env-file=.env ../data-science/data/demo/muat_ke_database.mjs --batal   # kembalikan ke kondisi sebelum dimuat
```

- **Pertama kali:** 10 produk seed diganti nama, satuan, kategori, dan stoknya sesuai `produk.csv`, 18 produk lain
  ditambahkan, lalu transaksi dan perubahan harga **sampai jam sekarang** dimuat. Data "masa depan" tidak pernah dimuat.
  Harga produk mengikuti perubahan harga yang sudah lewat, dengan tanggal persis dari `riwayat_harga.csv`.
- **Dijalankan lagi:** menambah transaksi dan perubahan harga yang belum ada sampai jam sekarang, lalu menyamakan nama,
  kategori, dan satuan produk (juga nama produk di transaksi demo) dengan data demo terbaru. Harga dan stok tidak
  disentuh. Database yang pernah dimuat dengan data demo versi 9 Des (ID transaksinya sama) ikut diperbarui. Jalankan
  sekali sehari (atau sebelum demo) supaya "hari ini" tidak kosong.
- **Chatbot membaca database, bukan file CSV ini.** Setelah `git pull`, data baru baru terlihat di chatbot setelah skrip
  ini dijalankan ke database di `backend/.env`. Pastikan juga log ai-service saat menyala menulis `Sumber data: backend`,
  bukan `data contoh (USE_SAMPLE_DATA=true)`.
- Skrip berhenti bila database sudah berisi lebih dari 100 transaksi lain sejak tanggal awal data demo, karena data demo
  kemungkinan pernah dimuat dengan cara lain dan bisa jadi dobel. Pakai `--paksa` bila memang mau tetap dimuat.
- `--tanpa-perubahan-harga`: perubahan harga tidak dimuat, misalnya bila mau dimasukkan manual lewat dasbor saat demo
  (lihat [Perubahan harga](#perubahan-harga)).
- Semua dalam satu transaksi database: kalau gagal, tidak ada yang tersimpan. Sebelum pemuatan pertama, isi produk dan
  riwayat harga disimpan di `cadangan_db/` (tidak di-commit) untuk `--batal`. `--batal` di laptop lain butuh cadangan
  dari laptop itu.
- Butuh akun owner dan akun kasir untuk kedua cabang (`npm run db:seed`). Transaksi dicatat atas nama kasir pertama
  tiap cabang.
- **Cek dulu `DATABASE_URL` di `backend/.env`.** Skrip ini mengubah produk dan menambah ribuan transaksi, jadi jalankan
  hanya di database pribadi atau database khusus demo, bukan database yang sedang dipakai orang lain.

## Hari demo

Data berhenti di 21 Desember. Pada hari demo, "hari ini" hanya berisi transaksi yang dibuat saat demo. "Minggu ini" berisi
Senin 21 Des dan hari demo. "Bulan ini" berisi 1 Des sampai hari demo.

Kalau tanggal demo bergeser, buat ulang datanya. Tanggal perubahan harga ikut bergeser ke 7 hari terakhir.

```bash
python data-science/data/demo/buat_data_demo.py --sampai 2026-12-28
```

Hasilnya selalu sama untuk tanggal yang sama, karena memakai seed tetap.
