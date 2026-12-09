# Data demo (SIMULASI)

> ⚠️ **Bukan penjualan asli.** Data ini dibuat program untuk demo kartu ringkasan dan chat penjualan.

Versi kecil dari [data simulasi analisis](../dummy/README.md), dibuat oleh [`buat_data_demo.py`](buat_data_demo.py).
Produk, SKU, `id` produk, harga awal, kasir, dan pola penjualannya sama dengan data analisis. Data analisis di
`../dummy/` tidak ikut berubah.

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
dan kasir lewat nama atau cabang.

## Perubahan harga

Masukkan perubahan berikut lewat dasbor aplikasi **dengan urutan yang sama**. Telur diubah dua kali.

| Berlaku sejak | SKU | Produk | Harga lama | Harga baru |
|---|---|---|---|---|
| 14 Des 2026 | `MNY-1L` | Minyak goreng 1 L | 18.000 | 19.000 |
| 16 Des 2026 | `TLR-1KG` | Telur ayam 1 kg | 29.000 | 31.000 |
| 17 Des 2026 | `GLA-1KG` | Gula pasir 1 kg | 17.500 | 18.000 |
| 18 Des 2026 | `RKK-A` | Rokok contoh A (12 batang) | 24.000 | 25.000 |
| 19 Des 2026 | `BRS-5KG` | Beras 5 kg | 68.000 | 70.000 |
| 20 Des 2026 | `TLR-1KG` | Telur ayam 1 kg | 31.000 | 30.000 |
| 21 Des 2026 | `KPI-SCT` | Kopi sachet | 2.000 | 2.500 |

Hal yang perlu diperhatikan:

- Sebelum perubahan dimasukkan, harga produk di database harus masih **harga lama**. Harga lama ini sama dengan
  `backend/scripts/seed.js`. Kalau harga dimuat dari `produk.csv`, perubahannya sudah ikut masuk, jadi tidak ada yang
  perlu diubah lagi lewat dasbor.
- Waktu perubahan di database adalah saat perubahan itu dimasukkan, bukan tanggal di tabel. Kalau kartu perubahan harga
  perlu tanggal yang persis, muat `riwayat_harga.csv`: harga baru berlaku sejak toko buka, dan tercatat diubah owner
  pukul 21.30 malam sebelumnya.

## Hari demo

Data berhenti di 21 Desember. Pada hari demo, "hari ini" hanya berisi transaksi yang dibuat saat demo. "Minggu ini" berisi
Senin 21 Des dan hari demo. "Bulan ini" berisi 1 Des sampai hari demo.

Kalau tanggal demo bergeser, buat ulang datanya. Tanggal perubahan harga ikut bergeser ke 7 hari terakhir.

```bash
python data-science/data/demo/buat_data_demo.py --sampai 2026-12-28
```

Hasilnya selalu sama untuk tanggal yang sama, karena memakai seed tetap.
