# Model Intent Chatbot Owner (AE-1)

Penanggung jawab: Rafiq Napriyanto (AE). Dataset dari tim DS (Muhammad Fadhillah), layanan FastAPI dari Septian.

## Rumusan masalah

Owner SRC Alfiamart mengirim pesan bebas ke chatbot, misalnya "ganti hrg gula jd 18rb" atau "omzet kmrn brp".
Sebelum bisa menjawab, sistem harus tahu **maksud** pesannya (intent) supaya pesan diarahkan ke alur yang benar:
mengambil data produk, menyiapkan usulan ubah harga, mengambil data penjualan, atau menolak pertanyaan di luar urusan toko.
Untuk perintah, sistem juga perlu **entitas**: produk, harga baru, periode, dan cabang.

Jadi tugasnya dua:
1. **Klasifikasi intent**: satu pesan → satu dari 6 label, beserta tingkat keyakinan (confidence).
2. **Pengambilan entitas**: produk, harga, periode, cabang dari pesan yang sama.

| Intent | Contoh | Diarahkan ke |
|---|---|---|
| `tanya_produk` | "brp harga gula?" | Data produk |
| `ubah_harga` | "ganti harga gula jd 18rb" | Usulan harga, owner menyimpan lewat pratinjau |
| `cek_penjualan` | "omzet hari ini brp?" | Data penjualan dari back-end |
| `analisis_bisnis` | "kenapa omzet minggu ini turun?" | LLM + hasil analisis DS |
| `tanya_panduan` | "gimana cara impor CSV?" | Link dokumen FAQ |
| `di_luar_konteks` | "bikinin pantun" | Ditolak dengan sopan |

**Perubahan dari project plan:** project plan menyebut 4 intent termasuk `keluhan`. Karena chatbot hanya dipakai owner,
`keluhan` dihapus dan diganti `analisis_bisnis` dan `tanya_panduan` (keputusan bersama DS, lihat
`data-science/intent/README.md`). Checklist hanya mewajibkan minimal 4 intent.

## Isi folder ini dan file yang terkait

| File | Fungsi |
|---|---|
| `training/train_intent.py` | Melatih dan membandingkan 2 model, menyimpan model terpilih, menulis laporan |
| `training/evaluasi_entitas.py` | Mengukur ketepatan pengambil entitas terhadap label dataset |
| `training/hasil_training.md` | Laporan hasil training (dibuat otomatis, jangan diedit manual) |
| `model/intent_model.joblib` | File model yang dimuat layanan AI (dibuat otomatis) |
| `app/intent_model.py` | Memuat file model dan menebak intent + confidence |
| `app/entities.py` | Pengambil entitas: produk, harga, periode, cabang (aturan + regex, tanpa model) |
| `app/stub.py` | Fungsi `classify()`: pakai model bila ada, kalau belum pakai aturan kata kunci |
| `tests/test_intent_model.py`, `tests/test_entities.py` | Tes otomatis untuk dua bagian di atas |

## Cara kerja singkat

```
Pesan owner
   │
   ▼
classify()  ── model/intent_model.joblib ada? ──► ya  : model TF-IDF + LR → (intent, confidence)
   │                                          └─► tidak: aturan kata kunci  → (intent, 0.9)
   ▼
confidence < 0,6 ? ──► ya  : bot bertanya balik ("Maaf, saya belum yakin maksudnya...")
   │
   └─► tidak: jawaban sesuai intent (app/chat_flow.py)
```

`extract_entities()` dipakai di `app/chat_flow.py` untuk mengambil harga baru (`ubah_harga`) dan cabang (`tanya_produk`).
Nama produk dicocokkan dengan data asli lewat `app/product_match.py` (lihat README layanan AI, bagian
*Jawaban chat per intent*).

## Preprocessing

Model memakai `Pipeline` scikit-learn, jadi semua langkah ini ikut tersimpan di file model dan otomatis dijalankan
saat menebak:

1. **Huruf kecil** (bawaan `TfidfVectorizer`).
2. **Fitur kata**: 1–2 kata berurutan, misalnya "ubah harga".
3. **Fitur potongan huruf**: potongan huruf di dalam kata, misalnya "hrg", "harg". Ini membuat model tahan typo dan
   singkatan chat tanpa kamus singkatan. Bawaannya 2–5 huruf; hasil tuning memilih 2–4 huruf.
4. **Bobot TF-IDF dengan `sublinear_tf`**: kata umum tidak terlalu mendominasi.

Pembagian data memakai kolom `split` dari dataset, yang dibagi **per pola kalimat** (`group_id`). Variasi dari
kalimat dasar yang sama tidak pernah ada di train dan test sekaligus, jadi skor test tidak terlalu optimis.

## Sumber data dan library

- Dataset: `data-science/intent/intent_dataset.csv`, 1.560 kalimat **sintetis**, 260 per intent (seimbang).
- Challenge set: `data-science/intent/challenge_set.csv`, 60 kalimat di luar template.
- Library: scikit-learn (TF-IDF, Logistic Regression, Linear SVM, GridSearchCV), joblib.

## Hasil

| Model | Akurasi test | Macro-F1 test | Akurasi challenge |
|---|---:|---:|---:|
| TF-IDF + Logistic Regression (bawaan) | 81,6% | 0,810 | 91,7% |
| TF-IDF + Linear SVM | 82,5% | 0,821 | 90,0% |
| **TF-IDF + Logistic Regression (tuning: C=10, huruf 2–4, dipakai)** | **82,8%** | **0,824** | **91,7%** |

Macro-F1 cross-validation per pola (data train): 0,814.

Sebagai pembanding, evaluasi DS (`data-science/intent/evaluasi_dataset_intent.ipynb`) mencoba model embedding:

| Model (evaluasi DS) | CV macro-F1 | Akurasi split | Challenge set |
|---|---:|---:|---:|
| Baseline TF-IDF + LR | 0,817 | 81,6% | 91,7% |
| e5-base + LR + masking | 0,926 | 92,2% | 85,0% |
| TF-IDF + e5-base (masking + teks asli) + LR | 0,924 | 90,3% | 93,3% |

### Alasan memilih TF-IDF + Logistic Regression untuk di-deploy

1. **Muat di server gratis.** Render gratis hanya punya RAM 512 MB. Model e5-base sekitar 1,1 GB.
2. **Punya probabilitas.** Ambang confidence 0,6 butuh `predict_proba`. Linear SVM tidak menyediakannya.
3. **Cepat**: beberapa milidetik per pesan, jauh di bawah batas 15 detik Express.
4. **Bisa diganti tanpa merusak Express.** Kontrak `/v1/chat` tetap sama. Bila nanti ada server yang cukup, model
   embedding cukup dipasang di `app/intent_model.py`.

Kekurangannya: akurasinya lebih rendah dari model embedding, terutama pada kalimat yang maknanya mirip tetapi kata-katanya
berbeda. Ambang confidence membantu: pesan yang membuat model ragu dijawab dengan pertanyaan klarifikasi.

### Pengambil entitas

Hasil `python training/evaluasi_entitas.py` pada 1.560 kalimat dataset:

| Entitas | Kalimat berlabel | Ketepatan |
|---|---:|---:|
| produk | 652 | 100,0% |
| harga | 201 | 99,5% |
| periode | 388 | 96,1% |
| cabang | 99 | 96,0% |

Catatan cara membaca angka ini:
- Kesalahan periode dan cabang sebagian besar karena **typo** ("kemaern", "tko 2"). Aturan kamus tidak menangani typo.
- Ada "periode ditemukan padahal label kosong", misalnya "naik jadi 14rb mulai hari ini". Di dataset, frasa itu memang
  tidak dilabeli, padahal hasil pengambilannya benar.
- Kalimat "omzet sudah tembus sejuta?" menghasilkan harga 1.000.000. Karena itu, **harga hanya dipakai untuk intent
  `ubah_harga`**.
- Ketepatan produk 100% karena daftar produknya sama dengan yang dipakai membuat dataset. Pada produk asli, nama di
  database ("Gula pasir 1 kg") bisa berbeda dari tulisan owner ("gula"), jadi angkanya akan lebih rendah.

## Keterbatasan

- Dataset dan challenge set **sintetis** (challenge set ditulis dengan bantuan AI). Performa pada owner sungguhan
  kemungkinan lebih rendah. Angka final menunggu kalimat uji yang ditulis anggota tim tanpa melihat dataset.
- Model dilatih ulang dengan seluruh data setelah evaluasi, sehingga angka di laporan berasal dari model yang dilatih
  dengan data train saja.
- Model hanya membaca pesan terakhir (`message`), tidak membaca `history`. Pesan lanjutan seperti
  "kalau minggu lalu?" bisa salah ditebak.

## Cara melatih ulang model

Latih ulang bila dataset intent berubah (misalnya generator DS dijalankan ulang) atau bila ingin mencoba parameter lain.
Jalankan dari folder `ai-service`:

```bash
python -m pip install -r requirements-dev.txt
python training/train_intent.py --tuning      # sekitar 1-3 menit
python training/evaluasi_entitas.py           # ketepatan pengambil entitas
python -m pytest
```

Hasilnya:
- `model/intent_model.joblib`: model baru (sekitar 0,5 MB). Commit file ini, karena server memuatnya langsung dari repo.
- `training/hasil_training.md`: laporan lengkap (perbandingan model, F1 per intent, confusion matrix, ambang confidence,
  kalimat challenge yang salah). Commit juga, lalu perbarui tabel **Hasil** di README ini.

Versi scikit-learn dikunci di `requirements.txt` (`scikit-learn==1.9.1`), karena file `.joblib` dari versi lain bisa gagal
dimuat. Kalau versinya diganti, latih ulang model dengan versi baru itu.

## Cara memakai di layanan AI

| Variabel `.env` | Bawaan | Fungsi |
|---|---|---|
| `INTENT_MODEL_PATH` | `model/intent_model.joblib` | Lokasi file model. Kosong atau file tidak ada = memakai aturan kata kunci (stub) |
| `INTENT_THRESHOLD` | `0.6` | Di bawah nilai ini, bot bertanya balik dan `action` selalu `null` |

- `GET /health` menampilkan `model_intent: "loaded"` bila model dimuat, atau `"stub"` bila belum.
- Saat layanan menyala, log menampilkan `Model intent dimuat: ...`. Bila label model berbeda dengan `app/schemas.py`,
  layanan sengaja gagal menyala dan pesan penyebabnya muncul di log.
- Tes kontrak (`tests/test_contract.py`) tetap memakai aturan kata kunci (`INTENT_MODEL_PATH=""` di `tests/conftest.py`),
  supaya hasilnya tidak bergantung pada file model. Perilaku model diuji di `tests/test_intent_model.py`.
- Bentuk respons `/v1/chat` tidak berubah. Yang berubah: `confidence` sekarang probabilitas asli dari model.

## Pekerjaan berikutnya

| Pekerjaan | Penanggung jawab |
|---|---|
| Jawaban `cek_penjualan` dan `analisis_bisnis` dari data transaksi asli (menambah method di `app/data_client.py`) | Septian |
| Uji alur chat dari website dengan backend dan data asli | Rafiq, Ammar |
| Menulis kalimat challenge set tanpa melihat dataset (format di `data-science/intent/README.md`) | Anggota FS |
| Menguji ulang model pada challenge set tulisan tim, lalu memperbarui angka di README ini | Rafiq |
| Menyamakan kamus produk/periode/cabang di `app/entities.py` bila generator DS berubah | Rafiq, Fadhillah |
| Mencoba model embedding e5-small bila ada server dengan RAM cukup | Rafiq, Septian |
| Fitur Tambahan AE-4 dan AE-5: RAG, prompt terstruktur, uji 10 pertanyaan di luar konteks, model sentimen | Rafiq |
