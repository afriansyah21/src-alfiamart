# Dasbor Penjualan SRC Alfiamart (Streamlit)

Dasbor untuk owner: tren omzet, produk terlaris, stok yang perlu dipesan, prediksi omzet 7 hari, efek perubahan
harga, pola belanja, dan saran tindakan. Tidak ada kode yang perlu diubah saat beralih sumber data.

## Sumber data

Pilih di sidebar:

| Sumber | Isi | Tab yang terisi |
|---|---|---|
| **Data asli** (hanya di laptop) | file `penjualan_*_sd_*.csv` dan `stok_*.csv` terbaru di `data/clean/`, hasil [wrangling](../wrangling/) dari laporan program kasir | Ringkasan, Tren & hari ramai, Prediksi, Pola belanja, Stok (kualitas catatan stok), Saran |
| **Data demo** (bawaan di dasbor yang di-deploy) | [`data/demo/`](../data/demo/README.md), simulasi 1 Okt - 21 Des 2026, sama dengan data yang dimuat ke database demo aplikasi web | semua tab (tab Harga hanya untuk perubahan yang sudah berjalan 7 hari) |
| **Simulasi 6 bulan** | [`data/dummy/`](../data/dummy/README.md), data uji metode analisis (1 Jun - 30 Nov 2026) | semua tab |
| **Upload file** | export aplikasi atau CSV hasil wrangling (lihat di bawah) | sesuai isi file |

Data demo dan simulasi 6 bulan berformat sama dengan export aplikasi dan selalu ditandai SIMULASI di dasbor. Saat demo,
dasbor memakai **Data demo** supaya angkanya cocok dengan kartu ringkasan dan chat di aplikasi web. Transaksi yang
dibuat di aplikasi saat demo tidak ikut tampil, karena dasbor membaca file, bukan database.

Laporan kasir per nota tidak mencatat produk, cabang, jam, dan metode bayar, jadi tab Produk dan Harga hanya terisi
dari data simulasi atau export aplikasi.

**Data asli tidak masuk repo.** CSV hasil wrangling diabaikan `.gitignore`, jadi pilihan **Data asli** hanya muncul
(dan menjadi bawaan) saat dasbor dijalankan di laptop yang punya file itu. Dasbor yang di-deploy hanya berisi data
simulasi. Untuk demo dengan data asli, jalankan dasbor di laptop (`streamlit run ...`), jangan upload ke dasbor yang
di-deploy.

## Pertanyaan bisnis

| Kode | Pertanyaan | Tab | Data minimal |
|---|---|---|---|
| P1 | Bagaimana tren omzet tiap cabang, dan hari apa yang paling ramai? | Tren & hari ramai | 7 hari (hari ramai 14) |
| P2 | Produk apa yang menyumbang omzet terbesar, dan apa yang lambat laku? | Produk | export per item |
| P3 | Produk apa yang stoknya habis dalam 3 hari, dan berapa yang perlu dipesan? | Stok | export per item + export produk |
| P4 | Berapa perkiraan omzet 7 hari ke depan, dan seberapa akurat? | Prediksi | 28 hari (uji mundur penuh mulai 42 hari) |
| P5 | Setelah harga naik/turun, apakah jumlah terjual berubah? | Harga | 14 hari sebelum + 7 hari sesudah |
| P6 | Berapa rata-rata belanja per nota, dan metode bayar apa yang dominan? | Pola belanja | 1 hari |

Uji metode dan batasannya ada di [analisis/analisis_penjualan.ipynb](../analisis/analisis_penjualan.ipynb)
(data simulasi). Analisis data asli memakai notebook lokal `analisis/*_asli.ipynb` yang juga diabaikan git. Notebook dan dasbor memakai modul
yang sama ([analisis/analitik.py](../analisis/analitik.py)), jadi angkanya selalu sama.

## Menjalankan di laptop

Dari root repo, dengan Python 3.12. Venv dibuat di luar folder repo supaya tidak ikut ter-commit. Selalu lewat
`python -m`, karena Smart App Control di Windows bisa memblokir `pip.exe` dan `streamlit.exe`.

```bash
python -m venv ../venv-dasbor
..\venv-dasbor\Scripts\activate        # macOS/Linux: source ../venv-dasbor/bin/activate
python -m pip install -r data-science/dashboard/requirements.txt
python -m streamlit run data-science/dashboard/app.py    # terbuka di http://localhost:8501
```

Berikutnya tidak perlu membuat venv dan install lagi: cukup aktifkan venv, lalu jalankan baris terakhir.

## File yang bisa di-upload

Jenis file dikenali otomatis dari nama kolomnya. Boleh upload beberapa file sekaligus.

| Jenis | Dari mana | Tab yang terisi |
|---|---|---|
| Export transaksi per item (CSV/JSON) | `GET /export/transactions` | semua, kecuali Stok bila tanpa export produk |
| Export produk (CSV/JSON) | `GET /export/products` | menambah tab Stok |
| Laporan kasir per nota (CSV) | hasil `wrangle_penjualan.py` (`penjualan_<tanggal>.csv` atau `penjualan_<awal>_sd_<akhir>.csv`) | Ringkasan, Tren, Prediksi, Pola belanja |
| Laporan stok program kasir (CSV) | hasil `wrangle_stok.py` (`stok_<tanggal cetak>.csv`) | Stok (kualitas catatan stok, modal tertahan); diupload bersama file penjualan |

File yang salah ditolak dengan pesan yang menyebut kolom yang kurang. Tab yang datanya belum cukup menampilkan
pesan "butuh data apa" dan tidak menampilkan grafik kosong. Respons JSON API (`{success, data, meta}`) juga
diterima.

**Privasi:** file upload hanya diproses di memori selama sesi dan tidak disimpan, tetapi pada dasbor yang
di-deploy file itu tetap dikirim ke server Streamlit Cloud. Repo ini publik, jadi data asli toko (PDF, CSV hasil
wrangling, notebook berisi angka toko) **tidak di-commit**; `.gitignore` di `data-science/` sudah mengaturnya.

## Deploy ke Streamlit Community Cloud

Deploy butuh izin **admin** di repo GitHub. Repo tim `afriansyah21/src-alfiamart` adalah repo akun pribadi, jadi
kolaborator tidak bisa deploy dari sana. Karena itu dasbor di-deploy dari **fork** `fadhillah714/src-alfiamart`,
branch `dev_fadhil`.

1. Buka <https://share.streamlit.io>, login dengan akun GitHub pemilik fork.
2. **Create app** → *Deploy a public app from GitHub*: repository `fadhillah714/src-alfiamart`, branch `dev_fadhil`,
   *Main file path* `data-science/dashboard/app.py`, *App URL* nama pendek (mis. `src-alfiamart-dasbor`).
3. **Advanced settings** → Python **3.12**. Versi Python tidak bisa diganti setelah deploy kecuali app dihapus dan
   di-deploy ulang. Tidak perlu *secrets*.
4. Deploy. `requirements.txt` di folder ini dibaca otomatis.

Catatan: aplikasi gratis akan tertidur bila lama tidak dibuka. Buka dasbor beberapa menit sebelum demo.

### Kebiasaan push: selalu ke dua tempat

Streamlit hanya membaca **fork**. Push ke repo tim saja tidak meng-update dasbor yang online, dan PR ke `development`
juga tidak memengaruhinya.

Sekali saja, di laptop yang belum punya remote `fork`:

```bash
git remote add fork https://github.com/fadhillah714/src-alfiamart.git
```

Setiap selesai commit di `dev_fadhil`:

```bash
git push origin dev_fadhil   # repo tim, untuk PR ke development
git push fork dev_fadhil     # fork, dasbor online ter-deploy ulang otomatis dalam beberapa menit
```

Kalau push ke `fork` ditolak karena riwayatnya berbeda (misalnya riwayat `dev_fadhil` di repo tim dirapikan), cek dulu
bahwa fork tidak punya commit sendiri, lalu jalankan `git fetch fork` dan `git push --force-with-lease fork dev_fadhil`.
Fork hanya diisi dari laptop ini, jadi menimpanya aman. Jangan pakai cara ini untuk `origin`.

## Integrasi ke web app

Dasbor online: https://src-alfiamart-dasbor.streamlit.app

Menu **Analitik** (khusus owner) membuka `/dasbor-analitik`. Halaman utama menampilkan ringkasan omzet, tren
harian, dan laba kotor dari API aplikasi; endpoint analitik membaca transaksi database, mengabaikan transaksi yang
dibatalkan, menerapkan filter cabang, dan mengelompokkan tanggal dalam zona waktu WIB. Harga modal dicatat per
satuan dasar produk tanpa pack. Produk yang dibeli per pack menyimpan modal beli per pack; backend membaginya
dengan isi pack untuk mendapatkan HPP satuan dasar. HPP tersebut disalin ke setiap item transaksi sebagai snapshot.
Laba kotor tidak ditampilkan bila
masih ada item pada periode yang belum memiliki snapshot HPP; transaksi lama tidak dapat dihitung ulang secara
akurat tanpa data modal historis. Implementasinya ada di
[`frontend/src/pages/DasborAnalitik.jsx`](../../frontend/src/pages/DasborAnalitik.jsx) dan
[`backend/src/routes/analytics.js`](../../backend/src/routes/analytics.js).

Isi **Harga modal per satuan** untuk produk tanpa pack atau **Modal beli per pack** untuk produk pack agar transaksi
berikutnya dapat dihitung labanya. HPP produk pack lama tidak dikonversi otomatis karena harga beli historis tidak
diketahui. Untuk database yang sudah ada, jalankan migrasi skema (`npm run db:init` dari folder `backend/`) sebelum
menjalankan versi backend ini.

Streamlit dipertahankan untuk eksplorasi analitik Data Science dan dapat dibuka dari halaman Analitik. Dasbor Streamlit
yang di-deploy masih menggunakan data simulasi; jangan gunakan angkanya sebagai pengganti metrik transaksi live.

Kalau alamat dasbor pindah, isi `VITE_DASBOR_URL` di `frontend/.env` (contoh di `frontend/.env.example`), tanpa
mengubah kode.

## Hasil uji

| Uji | Hasil |
|---|---|
| Data asli 9 Okt di-upload → 216 nota, Rp6.813.100 | cocok dengan laporan kasir |
| Data asli 1 bulan + laporan stok (lokal) | jumlah nota, omzet, dan nilai stok cocok dengan baris TOTAL laporan kasir |
| File benar: export item + produk, JSON API, laporan per nota, file yang sama 2x | diterima (duplikat dibuang) |
| File salah: dataset lain, kolom hilang, produk saja, campuran item+nota, xlsx, cabang asing, file kosong, angka berupa teks, semua transaksi batal | ditolak dengan pesan jelas |
| Waktu UTC (`...Z`) dari export | dikonversi ke WIB dengan benar |
| Semua tab × filter cabang dan rentang tanggal (Streamlit `AppTest`) | 0 error |
