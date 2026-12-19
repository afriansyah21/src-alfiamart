# Dataset Intent Chatbot Owner – SRC Alfiamart

> **DATA SINTETIS (diperbarui 12 Des 2026).** Ini bukan percakapan asli. Dataset disusun oleh tim Data Science
> (Fadhillah) dan dipakai tim AE untuk melatih model intent di ai-service
> ([`ai-service/training/README.md`](../../ai-service/training/README.md)).
>
> Dataset ini hanya menentukan **intent**. Cara tiap intent dijawab diatur di ai-service; ringkasannya ada di tabel
> [Intent dan rutenya](#intent-dan-rutenya) (keadaan per 19 Des 2026).

| File | Isi |
|---|---|
| `intent_dataset.csv` | 1.560 kalimat berlabel intent dan entitas, sudah dibagi train/test |
| `build_intent_dataset.py` | Generator dataset. Menjalankannya ulang menghasilkan file yang sama persis (seed 42) |
| `evaluasi_dataset_intent.ipynb` | Evaluasi kualitas dataset: validasi integritas, cross-validation per pola, perbandingan model, learning curve, pengaruh augmentasi, ambang *confidence*, dan challenge set |
| `challenge_set.csv` | Kalimat uji di luar template (bukan data latih). Lihat bagian [Challenge set](#challenge-set) |

## Ringkasan

Pengguna chatbot: **owner saja**. Ada 6 intent dengan 260 kalimat per intent, jadi kelasnya seimbang.

| Intent | Train | Test | Total | Grup train/test |
|---|---:|---:|---:|---|
| `tanya_produk` | 206 | 54 | 260 | 34 / 9 |
| `ubah_harga` | 204 | 56 | 260 | 30 / 8 |
| `cek_penjualan` | 206 | 54 | 260 | 34 / 9 |
| `analisis_bisnis` | 213 | 47 | 260 | 38 / 10 |
| `tanya_panduan` | 203 | 57 | 260 | 89 / 22 |
| `di_luar_konteks` | 210 | 50 | 260 | 59 / 15 |
| **Total** | **1.242** | **318** | **1.560** | |

## Intent dan rutenya

| Intent | Arti | Contoh | Cara dijawab di ai-service |
|---|---|---|---|
| `tanya_produk` | Harga, stok, atau info produk **saat ini** | "brp harga gula?", "stok beras di cabang 2 sisa brp?" | Harga dan stok per cabang dari database aplikasi |
| `ubah_harga` | **Perintah** mengubah atau membatalkan harga produk tertentu | "ganti harga gula jd 18rb", "batalin perubahan harga telur" | Usulan perubahan atau pembatalan harga. Owner yang menyimpannya lewat pratinjau; AI tidak pernah mengubah harga |
| `cek_penjualan` | Minta **angka/fakta** penjualan dan riwayat (transaksi, perubahan harga) | "omzet hari ini brp?", "kapan terakhir harga gula diubah?" | Angka dari data transaksi: jumlah transaksi, item terjual, omzet, perbandingan, per cabang, produk terlaris |
| `analisis_bisnis` | Minta **penjelasan, saran, atau prediksi** | "kenapa omzet minggu ini turun?", "prediksi penjualan minggu depan" | Perbandingan dengan periode sebelumnya, per cabang, produk yang paling naik dan turun, dan satu saran. Angkanya dihitung kode dari data penjualan; LLM hanya menulis kalimatnya |
| `tanya_panduan` | Cara memakai aplikasi atau fiturnya | "gimana cara impor CSV?", "status gagal artinya apa?" | Jawaban dari dokumen FAQ aplikasi lewat RAG; bila RAG mati atau tidak yakin, tautan FAQ |
| `di_luar_konteks` | Di luar urusan toko | "harga emas hari ini?", "bikinin pantun" | Ditolak dengan sopan |

Perubahan dari project plan: intent `keluhan` dihapus. Karena bot hanya dipakai owner, alur "keluhan → diteruskan ke
owner" tidak relevan lagi. Sebagai gantinya ada `analisis_bisnis` dan `tanya_panduan`. Checklist hanya mewajibkan
minimal 4 intent.

`tanya_panduan` awalnya hanya **penunjuk arah**: bot membalas dengan tautan ke dokumen FAQ. Sejak pembaruan ai-service
18 Des 2026, pertanyaan panduan dijawab lewat **RAG** dari dokumen FAQ (`ai-service/knowledge/faq`). Bila RAG dimatikan,
gagal, atau tidak cukup yakin, bot tetap membalas tautan FAQ. Rinciannya ada di
[`ai-service/training/README.md`](../../ai-service/training/README.md), bagian RAG. Intent ini juga menjaga supaya
pertanyaan seperti "cara ubah harga gimana?" tidak salah masuk ke `ubah_harga`, atau ditolak sebagai `di_luar_konteks`.

## Aturan pelabelan untuk kalimat yang mirip

- **tanya_produk vs cek_penjualan:** kondisi produk *sekarang* (harga, stok) → `tanya_produk`. Yang *sudah terjadi*
  (terjual, omzet, riwayat) → `cek_penjualan`.
- **cek_penjualan vs analisis_bisnis:** minta angka atau daftar ("berapa", "apa", "kapan", "siapa") → `cek_penjualan`.
  Minta alasan, saran, tren, ringkasan kondisi, atau prediksi ("kenapa", "penyebab", "saran", "strategi",
  "prediksi") → `analisis_bisnis`.
- **ubah_harga vs tanya_panduan:** perintah untuk produk tertentu ("ubah harga gula jadi 18rb") → `ubah_harga`.
  Pertanyaan cara melakukannya di aplikasi ("cara ubah harga gimana?") → `tanya_panduan`.
- **tanya_panduan vs di_luar_konteks:** "cara ..." tentang aplikasi ini → `tanya_panduan`. "Cara masak rendang",
  "cara bikin website" → `di_luar_konteks`.
- **tanya_produk vs di_luar_konteks:** harga barang yang dijual toko → `tanya_produk`. Harga emas, tiket, saham,
  atau HP → `di_luar_konteks`.
- Riwayat perubahan harga masuk `cek_penjualan`, sesuai rumusan "cek penjualan/riwayat" di project plan.

Contoh "pasangan sulit" seperti di atas sengaja dimasukkan supaya model tidak hanya menghafal kata kunci
("harga", "kenapa", "cara").

## Data dictionary

| Kolom | Tipe | Keterangan | Contoh |
|---|---|---|---|
| `id` | teks | ID unik baris | `INT-0001` |
| `text` | teks | Kalimat pesan owner (input model) | `ganti hrg gula jd 18rb` |
| `intent` | teks | Label intent (target model), salah satu dari 6 intent di atas | `ubah_harga` |
| `produk` | teks | Nama produk **persis seperti tertulis** di `text`. Kosong jika tidak ada | `gula` |
| `harga` | angka | Harga **baru** dalam rupiah, sudah dinormalisasi. Kosong jika tidak ada | `18000` |
| `periode` | teks | Rentang waktu yang dinormalisasi (daftar di bawah). Kosong jika tidak ada | `minggu_ini` |
| `cabang` | teks | Cabang yang dinormalisasi: `alfiamart1` / `alfiamart2`. Kosong jika tidak ada | `alfiamart2` |
| `group_id` | teks | ID kalimat dasar. Semua variasinya punya ID yang sama | `ubah_harga-01` |
| `sumber` | teks | `manual` = kalimat dasar tanpa slot. `template` = kalimat dasar + isian slot. `augmentasi` = variasi gaya chat | `augmentasi` |
| `split` | teks | `train` atau `test` | `train` |

**Nilai entitas:**
- `periode`: `hari_ini`, `kemarin`, `7_hari_terakhir`, `minggu_ini`, `minggu_lalu`, `bulan_ini`, `bulan_lalu`, ditambah
  periode ke depan untuk prediksi: `besok`, `minggu_depan`, `bulan_depan`. Contoh variasi tulisannya: "mgg ini",
  "kmrn", "seminggu terakhir", "pekan lalu".
- `cabang`: ditulis sebagai "cabang 2", "cabang dua", "toko 2", "alfiamart 2", atau "cab 2". Sesuai dua akun cabang
  di aplikasi.
- `harga`: ditulis dalam berbagai gaya, misalnya `18000`, `18.000`, `Rp18.000`, `18rb`, `18 ribu`, `18k`,
  `delapan belas ribu`, `3,5rb`. Harga berlaku untuk semua cabang, jadi kalimat `ubah_harga` tidak memakai entitas cabang.
- Entitas hanya diisi untuk intent yang membutuhkannya. Kalimat `di_luar_konteks` seperti "harga emas hari ini"
  sengaja dibiarkan tanpa entitas.

## Cara dataset dibuat

1. Kalimat dasar ditulis manual per intent, total 357 pola (38–111 per intent). Sebagian pola (`TAMBAHAN_POLA` dan `TAMBAHAN_KATEGORI` di
   generator) sengaja ditambahkan untuk membedakan pasangan intent yang sering tertukar menurut hasil evaluasi.
   `TAMBAHAN_FAQ` menambah pola `tanya_panduan` untuk semua topik dokumen FAQ aplikasi, ditambah pertanyaan
   `di_luar_konteks` yang memakai kata aplikasi untuk aplikasi lain (lihat [Pembaruan topik FAQ](#pembaruan-topik-faq-12-des-2026)).
2. Slot `{produk}`, `{harga}`, `{periode}`, dan `{cabang}` diisi secara acak, sehingga entitas otomatis terlabeli.
   Harga baru dibuat dari harga dasar produk ±500–3.000.
3. Variasi gaya chat dibuat dengan augmentasi ringan: huruf kecil, singkatan ("brp", "hrg", "yg", "gmn"),
   partikel ("dong", "ya", "bot,"), penghapusan tanda baca, dan typo satu huruf. Kata milik nama produk dan harga
   tidak pernah diubah.
4. Duplikat dibuang setelah kalimat dinormalisasi (huruf kecil, tanpa tanda baca).
5. Data dibagi train/test.
6. **Augmentasi tahap 2:** setiap pola diberi variasi tambahan sampai jumlah per intent menjadi 2 kali lipat.
   Selain teknik di langkah 3, ditambahkan penggantian sinonim yang tidak mengubah intent ("kenapa" → "mengapa",
   "laku" → "laris", "omzet" → "pendapatan", "ubah" → "ganti"). Variasi baru mengikuti split pola asalnya.

### Pembaruan topik FAQ (12 Des 2026)

Permintaan tim AE: pertanyaan tentang cara memakai aplikasi harus masuk `tanya_panduan`, supaya bot menjawab dari
dokumen FAQ (saat itu berupa tautan FAQ) dan tidak nyasar ke intent lain. Yang ditambahkan di `TAMBAHAN_FAQ`:

- 59 pola `tanya_panduan` yang mencakup semua topik di `ai-service/knowledge/faq` (akun, produk dan harga, riwayat harga,
  impor CSV, kasir, mode offline, riwayat transaksi, katalog, Asisten AI, cara bertanya), plus permintaan langsung
  seperti "minta link FAQ" atau "ada tutorial?". Pola ditulis ulang dengan kata sendiri, bukan salinan judul FAQ.
- 10 pola `di_luar_konteks` yang memakai kata aplikasi untuk aplikasi lain ("lupa password Instagram",
  "cara download aplikasi TikTok"). Model lama menjawab 4 dari 10 kalimat ini dengan link FAQ.

Hasil dengan model seperti di ai-service (TF-IDF + LR, `C=10`, huruf 2–4, ambang 0,6, pengaman topik), rata-rata
4 seed dataset:

| | Sebelum | Sesudah |
|---|---:|---:|
| 45 judul pertanyaan di dokumen FAQ yang dibalas link FAQ | 28,2 | 37,8 |
| Judul FAQ yang nyasar ke intent lain atau ditolak pengaman topik | 3,2 | 0,5 |
| Judul FAQ yang dibalas pertanyaan klarifikasi | 13,5 | 6,8 |
| F1 `tanya_panduan` (CV per `group_id`) | 0,857 | 0,891 |
| Macro-F1 semua intent (CV per `group_id`) | 0,824 | 0,825 |
| Akurasi challenge set | 90,0% | 88,3% |

Judul FAQ dan 15 pertanyaan di `ai-service/training/uji_luar_konteks.py` tidak ada di dataset, jadi bisa dipakai
sebagai uji. Akurasi challenge set turun sekitar satu kalimat dari 60. Notebook evaluasi masih memakai dataset
sebelum pembaruan ini.

## Pencegahan kebocoran data

- Pembagian dilakukan **per `group_id`**, bukan per baris, dan bertingkat per intent: ±20% grup masuk test.
  Variasi dari kalimat dasar yang sama tidak pernah ada di train dan test sekaligus, jadi skor uji mengukur
  kemampuan model memahami pola kalimat **baru**.
- Nama produk boleh muncul di train dan test. Ini disengaja: produk muncul di 4 intent berbeda, sehingga nama
  produk bukan petunjuk intent.
- Generator memvalidasi secara otomatis bahwa setiap nama produk ada di teksnya, tidak ada grup yang muncul di
  dua split, dan tidak ada duplikat.
- **Untuk tim AE:** kalau ingin menambah augmentasi atau melakukan tuning, lakukan hanya di data `train`.

## Cara pakai

```python
import pandas as pd

df = pd.read_csv("intent_dataset.csv", keep_default_na=False)
train, test = df[df.split == "train"], df[df.split == "test"]
X_train, y_train = train.text, train.intent
X_test, y_test = test.text, test.intent
```

Untuk cross-validation di data train, gunakan `GroupKFold` dengan `groups=train.group_id` agar tetap bebas kebocoran.

## Membuat ulang dataset

```bash
python build_intent_dataset.py                          # daftar produk contoh, seed 42, 260 kalimat per intent
python build_intent_dataset.py --kali 1                 # hanya 130 kalimat per intent (tanpa augmentasi tahap 2)
python build_intent_dataset.py --produk produk_asli.csv # pakai daftar produk asli (kolom: nama, harga)
```

File `--produk` bisa memakai format yang sama dengan file impor aplikasi (`frontend/public/contoh-impor.csv`).

## Challenge set

`challenge_set.csv` berisi kalimat uji yang **tidak berasal dari template** dan tidak pernah dipakai untuk melatih model.
Gunanya untuk mengukur performa pada gaya bertanya yang belum pernah dilihat model.

| Kolom | Isi |
|---|---|
| `text` | Pesan owner ke bot |
| `intent` | Label, mengikuti aturan pelabelan di atas |
| `penulis` | `claude` = ditulis asisten AI yang ikut menyusun template (uji ketahanan, **bukan** uji independen). `tim` = anggota tim yang tidak melihat dataset. `owner` = pesan asli owner dari tabel `chat_messages` |
| `jenis` | `kalimat_baru`, `pasangan_sulit`, `bahasa_gaul`, `produk_baru`, `format_harga`, `panjang`, atau `di_luar_cakupan` |

Saat ini berisi 60 kalimat `claude` (10 per intent). Kalimat yang sama persis dengan dataset sudah dibuang, dan kemiripan
tertinggi dengan kalimat dataset adalah 0,79.

**Menambah kalimat dari tim atau owner:**

1. Penulis **tidak melihat** `intent_dataset.csv` sebelum menulis.
2. Tambahkan baris dengan `penulis` = `tim` atau `owner`. Label ditentukan sebelum menjalankan model.
3. Jangan mengubah kalimat atau label setelah melihat hasil model.
4. Pesan asli owner dari `chat_messages` harus dibersihkan dari nama orang dan nomor telepon sebelum di-commit, karena repo ini publik.
5. Jalankan ulang notebook evaluasi. Bagian 11 melaporkan akurasi per `penulis`.

## Keterbatasan

- **Sintetis.** Skor model pada data uji ini kemungkinan lebih tinggi daripada saat dipakai owner sungguhan.
  Begitu ada pesan asli dari owner, misalnya saat demo, tambahkan sebagai data uji.
- **Akurasi diukur pada data sintetis.** Pada cross-validation per `group_id`, baseline TF-IDF + Logistic Regression mendapat
  macro-F1 0,82. Model dengan CV tertinggi (e5-base + LR dengan masking entitas) mendapat 0,93 dan akurasi split 92,2%, tetapi
  hanya 85% di challenge set: model bergantung pada penanda `<produk>`, sehingga produk di luar daftar masking tidak dikenali.
  Model yang direkomendasikan, TF-IDF + e5-base (teks ter-masking dan teks asli) + LR, mendapat CV 0,92, akurasi split 90,3%,
  dan 93,3% di challenge set. Sebagian pola dan aturan masking ditambahkan berdasarkan analisis kesalahan pada data yang sama,
  jadi skor pada pesan owner sungguhan kemungkinan lebih rendah. Rincian ada di `evaluasi_dataset_intent.ipynb`.
- **Model yang dipakai di ai-service** adalah TF-IDF + Logistic Regression, dilatih tim AE dengan dataset versi 12 Des
  (akurasi test 86,2%, challenge set 91,7%; lihat `ai-service/training/hasil_training.md`). Model embedding di atas tidak
  dipakai karena server Render hanya punya RAM 512 MB.
- **Nama produk masih contoh**, bukan daftar produk asli toko. Ganti dengan `--produk` setelah data dari PIC tersedia.
- **"Untung" dijawab sebagai omzet.** Database hanya menyimpan harga jual, tanpa harga modal.
- Dataset tidak memuat **sapaan atau terima kasih** ("halo", "makasih"). Di ai-service, pesan pendek seperti ini
  ditangani aturan sebelum model (`app/chat_flow.py`).
- Belum mencakup **satu pesan dengan dua permintaan** ("cek omzet hari ini terus ubah harga gula") dan
  **perubahan harga relatif** ("naikin 1000"). `harga` selalu berarti harga baru.
- Entitas disimpan per kolom, **tanpa posisi kata (span)**. Kalau tim AE ingin melatih model NER, kolom
  start/end perlu ditambahkan.
- `periode` hanya diisi untuk ungkapan di daftar di atas. Kata "tadi" dan "sekarang" tidak dilabeli.

## Keputusan bersama tim AE

1. **Daftar 6 intent**, termasuk penggantian `keluhan` dengan `analisis_bisnis` dan `tanya_panduan`: disepakati dan
   dipakai di ai-service (lihat `ai-service/training/README.md`).
2. **Format entitas per kolom** sudah cukup. ai-service mengambil produk, harga, periode, dan cabang dengan kamus dan
   regex (`app/entities.py`), tanpa model NER, jadi span tidak diperlukan.
3. **Sapaan dan ucapan terima kasih** ditangani aturan di ai-service sebelum model, bukan intent baru.
