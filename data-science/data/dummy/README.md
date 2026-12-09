# Data penjualan simulasi

> ⚠️ **Bukan data asli.** File di folder ini dibuat oleh program untuk uji coba notebook analisis dan dasbor,
> karena data penjualan asli baru ada untuk 1 hari (9 Oktober 2026).

| File | Isi | Format sama dengan |
|---|---|---|
| `transaksi.csv.gz` | 118.691 baris item, 65.921 nota, 1 Jun - 30 Nov 2026, 2 cabang | `GET /export/transactions` |
| `produk.csv` | 28 produk dengan harga dan stok per cabang saat ini | `GET /export/products` |
| `riwayat_harga.csv` | baris impor awal + 7 perubahan harga manual | `GET /export/price-history` |
| `buat_data_dummy.py` | program pembuatnya | |

Karena formatnya sama dengan export aplikasi, dasbor bisa langsung memakai data asli tanpa mengubah kode.

## Produk

- 10 produk dari seed aplikasi (`backend/scripts/seed.js`), dengan SKU, nama, dan harga yang sama persis.
- 2 produk dari contoh impor (`frontend/public/contoh-impor.csv`).
- 16 produk dari daftar produk dataset intent, dengan nama generik tanpa merek.

## Kalibrasi ke data asli 9 Oktober

| | Simulasi | Asli 9 Okt |
|---|---|---|
| Rata-rata per nota | Rp30.298 | Rp31.541 |
| Median per nota | Rp22.000 | Rp21.000 |
| 10% nota terbesar di atas | Rp68.500 | Rp71.750 |

## Pola yang sengaja dimasukkan

Notebook analisis menguji apakah pola-pola ini **ditemukan kembali**. Hasil analisis data simulasi tidak boleh
dilaporkan sebagai temuan tentang toko.

- **Hari ramai:** Sabtu ×1,13, Minggu ×1,08, Selasa ×0,92 (`POLA_HARI`).
- **Tanggal gajian:** tanggal 25-2 ×1,12, tanggal 15-20 ×0,95. Belanja bulanan (banyak sembako sekaligus) lebih
  sering saat tanggal muda.
- **Tren:** Alfiamart 1 naik 6% dan Alfiamart 2 naik 18% selama periode.
- **Metode bayar:** porsi QRIS naik dari 22% ke 32%.
- **Perubahan harga:** 7 perubahan dengan elastisitas tertentu (`PERUBAHAN_HARGA`), misalnya kopi sachet
  Rp2.000 → Rp2.500 dengan elastisitas -0,9.
- **Stok:** beberapa produk dibuat hampir habis atau berlebih (`STOK_DIPAKSA`). Aplikasi tidak menyimpan riwayat
  stok, jadi yang dibuat hanya posisi stok terakhir.

## Membuat ulang

```bash
python data-science/data/dummy/buat_data_dummy.py
```

Hasilnya identik setiap kali dijalankan (seed tetap, gzip tanpa cap waktu), jadi git tidak melihat perubahan.
