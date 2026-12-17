# Data simulasi 3 tahun (untuk model rekomendasi AE)

Data penjualan **SIMULASI** 1 Jan 2024 s.d. 21 Des 2026, dibuat oleh [`buat_data_3tahun.py`](buat_data_3tahun.py) atas
permintaan tim AE (17 Des 2026) untuk dua model:

- **A. Produk yang dibeli bersama:** aturan asosiasi atau kemiripan antar produk, lalu tabel "produk A → saran B, C, D".
- **B. Persiapan produk menjelang event:** kenaikan penjualan tiap produk saat Ramadan, Lebaran, Iduladha, dan
  Natal–Tahun Baru dibanding minggu normal.

> **Bukan penjualan asli.** Pasangan barang dan efek event **dikarang untuk demo**. Model yang dilatih di sini pasti
> menemukan pola yang memang dimasukkan, jadi hasilnya membuktikan alur model berjalan, bukan akurasi di toko
> sungguhan. Pola yang dimasukkan dicatat di `kunci_pola.json`.

**Hanya untuk training di laptop.** Data ini **tidak dimuat ke database aplikasi**: ukurannya terlalu besar untuk
Neon free tier, dan akan tercampur dengan data demo yang dibaca chatbot. Yang masuk database atau dasbor adalah tabel
hasil model yang kecil.

## File

| File | Isi |
|---|---|
| `transaksi.csv.gz` | 296.724 baris item, 142.087 nota (±2,1 item per nota), 2 cabang. Format sama dengan `GET /export/transactions` |
| `produk.csv` | 41 produk: 28 produk data demo (SKU, ID, nama asli, dan harga sama) + 13 produk musiman. Format sama dengan `GET /export/products` |
| `kalender_event.csv` | Tanggal setiap fase event per tahun |
| `kunci_pola.json` | Pasangan barang dan efek event yang sengaja dimasukkan, untuk mengecek hasil model |

Harga tidak berubah selama 3 tahun, jadi tidak ada file riwayat harga. Tidak ada transaksi batal.

## Kalender event

Ramadan dan Idulfitri mengikuti kalender Hijriah, jadi maju sekitar 11 hari tiap tahun. Model harus memakai
"berapa hari menjelang Lebaran", bukan nama bulan.

| Tahun | 1 Ramadan | Idulfitri | Iduladha |
|---|---|---|---|
| 2024 | 12 Mar | 10 Apr | 17 Jun |
| 2025 | 1 Mar | 31 Mar | 6 Jun |
| 2026 | 19 Feb | 21 Mar | 27 Mei (perkiraan) |
| 2027 | ±8 Feb (menunggu sidang isbat) | | |

Tanggal versi pemerintah (sidang isbat). Muhammadiyah 2026: 1 Ramadan 18 Feb, Idulfitri 20 Mar.

| Fase | Rentang | Efek pengunjung |
|---|---|---|
| `ramadan_awal` | 1 Ramadan s.d. H-11 Idulfitri | ×1,0; jam ramai bergeser ke menjelang berbuka |
| `ramadan_akhir` | H-10 s.d. H-1 | ×1,25 |
| `lebaran` | Idulfitri s.d. H+2 | ×0,45 (mudik) |
| `pasca_lebaran` | H+3 s.d. H+7 | ×0,85 |
| `iduladha` | H-3 s.d. hari H | ×1,05 |
| `natal_tahun_baru` | 20 Des s.d. 1 Jan | ×1,1 |

## Pola yang dimasukkan (ringkas, lengkapnya di `kunci_pola.json`)

**Pasangan barang (20 pasang),** contohnya: kurma → sirup Marjan (30%), roti → meses (30%), tepung → telur (40%),
beras → minyak (35%), kopi → gula (30%), keripik → Coca Cola (30%), sirup → agar-agar (25%).

**Efek event,** contohnya pada `ramadan_akhir`: biskuit kaleng Khong Guan ×6, sirup ×4, kurma ×4, maizena ×4, wafer
kaleng ×4, tepung dan margarin ×2,5, gula ×2, telur ×1,6. Pada `ramadan_awal`: kurma ×6, sirup dan agar-agar ×3.

Selain event, pola dari data simulasi lain tetap ada: hari ramai (Sabtu–Minggu), efek gajian (tanggal 25–2),
pertumbuhan pengunjung (Alfiamart 1 +15%, Alfiamart 2 +30% selama 3 tahun), dan porsi QRIS naik dari 10% ke 35%.

## Hasil cek

Dicek dengan cara yang sama seperti rencana model AE:

- **Pasangan barang:** 15 dari 20 pasangan dengan lift tertinggi adalah pasangan yang dimasukkan (lift 6–30). Lift
  pasangan lain median 0,85 dan persentil 95 sebesar 1,43.
- **Efek Ramadan** (H-10 s.d. H-1 dibanding 28 hari sebelum 1 Ramadan): biskuit kaleng ×3,6–7,5, sirup Marjan ×4,0–6,7,
  kurma ×3,4–4,9, maizena ×3,9–7,6, tepung ×2,7–3,2. Rokok dan beras tetap sekitar ×1. Angkanya berbeda antar tahun
  karena penjualan harian produk musiman kecil, jadi acak.
- **Lebaran:** nota per hari turun ke 51–65 dari sekitar 117–136.

## Pembagian latih dan uji yang disarankan tim AE

- Model A: latih semua nota kecuali 3 bulan terakhir; uji 3 bulan terakhir (22 Sep s.d. 21 Des 2026).
- Model B: latih Ramadan 2024 dan 2025; uji Ramadan 2026.

## Membuat ulang

```bash
python data-science/data/dummy_3tahun/buat_data_3tahun.py                      # sampai 21 Des 2026
python data-science/data/dummy_3tahun/buat_data_3tahun.py --sampai 2026-12-28  # bila tanggal akhir perlu digeser
```

Butuh Python 3.12 dengan numpy (venv dasbor sudah cukup). Waktu sekitar 40 detik. Hasilnya selalu sama karena
memakai seed tetap. Nama dan satuan 28 produk diambil dari `../demo/buat_data_demo.py` (`NAMA_ASLI`), dan pola hari,
jam, gajian, serta kasir dari `../dummy/buat_data_dummy.py`.
