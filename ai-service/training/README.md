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
   └─► tidak: jawaban sesuai intent (sekarang masih jawaban contoh di stub.py)
```

`extract_entities()` sudah siap dan teruji, tetapi **belum dipanggil** di `/v1/chat`. Bagian itu dipakai saat
`build_chat_data()` disambungkan ke data asli (`/export/products`) bersama Septian, karena daftar produk harus diambil
dari database.

## Preprocessing

Model memakai `Pipeline` scikit-learn, jadi semua langkah ini ikut tersimpan di file model dan otomatis dijalankan
saat menebak:

1. **Huruf kecil** (bawaan `TfidfVectorizer`).
2. **Fitur kata**: 1–2 kata berurutan, misalnya "ubah harga".
3. **Fitur potongan huruf**: 2–5 huruf di dalam kata, misalnya "hrg", "harg". Ini membuat model tahan typo dan singkatan
   chat tanpa kamus singkatan.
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
- - Model hanya membaca pesan terakhir (`message`), tidak membaca `history`. Pesan lanjutan seperti
  "kalau minggu lalu?" bisa salah ditebak.


---

# Panduan menjalankan

Semua perintah dijalankan dari folder `ai-service`, sama seperti README layanan AI. Di Windows, selalu pakai `python -m`.

## Langkah 1: Pasang library

```bash
cd ai-service
.venv\Scripts\activate                       # Windows; Mac/Linux: source .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

`requirements.txt` sekarang berisi `scikit-learn`, jadi perintah di atas ikut memasangnya.

## Langkah 2: Cek pengambil entitas

```bash
python -m pytest tests/test_entities.py -q
python training/evaluasi_entitas.py
```

Yang diharapkan: semua tes lulus, dan tabel ketepatan sama dengan tabel di atas.

## Langkah 3: Latih model

```bash
python training/train_intent.py --tuning
```

Yang diharapkan di layar:
1. Jumlah data train/test/challenge.
2. Akurasi dan macro-F1 dua model.
3. Parameter terbaik hasil tuning.
4. `Model disimpan: ...model/intent_model.joblib (... MB)`.
5. `Laporan ditulis: ...training/hasil_training.md`.

Buka `training/hasil_training.md`, lalu salin tabel perbandingan ke bagian **Hasil** di atas.

Pertanyaan untuk dipahami sendiri saat membaca hasil:
- Intent mana yang paling sering tertukar di confusion matrix? Kenapa menurutmu?
- Di tabel ambang, apa yang terjadi pada "pesan langsung dijawab" dan "ketepatan" bila ambang dinaikkan dari 0,6 ke 0,7?
- Apakah tuning menaikkan skor? Kalau tidak, skrip memakai parameter bawaan. Kenapa itu keputusan yang benar?

## Langkah 4: Kunci versi scikit-learn

File `.joblib` hanya aman dimuat dengan versi scikit-learn yang sama dengan saat training.

```bash
python -c "import sklearn; print(sklearn.__version__)"
```

Ganti baris `scikit-learn>=1.5,<2` di `requirements.txt` dengan versi itu, misalnya `scikit-learn==1.7.2`.

## Langkah 5: Jalankan semua tes

```bash
python -m pytest
```

Semua tes lama milik Septian harus tetap lulus. Tes kontrak sengaja memakai aturan kata kunci
(`INTENT_MODEL_PATH=""` di `tests/conftest.py`), jadi hasilnya tidak berubah walaupun model sudah ada.

## Langkah 6: Coba langsung lewat Swagger

```bash
python -m uvicorn app.main:app --reload --port 8000
```

1. Buka http://localhost:8000/health. `model_intent` harus bernilai `"loaded"`.
2. Buka http://localhost:8000/docs → `POST /v1/chat` → Try it out. Isi `x-internal-key` dengan nilai di `.env`.
3. Coba beberapa pesan dan lihat `intent` dan `confidence`:
   - "brp harga gula?"
   - "ganti harga gula jd 18rb"
   - "omzet kmrn brp"
   - "kenapa omzet turun"
   - "cara impor csv gimana"
   - "bikinin pantun"
   - "gula" (pesan ambigu, seharusnya bot bertanya balik)

Bila `model_intent` masih `"stub"`, cek apakah file `model/intent_model.joblib` ada dan `INTENT_MODEL_PATH` di `.env`
benar. Pesan penyebabnya muncul di log terminal.

## Langkah 7: Commit dan push

Cek dulu yang berubah:

```bash
cd ..
git status
git diff
```

Pastikan **tidak ada** `.env` di daftar. Lalu commit per bagian supaya riwayatnya mudah dibaca:

```bash
git add ai-service/app/entities.py ai-service/tests/test_entities.py ai-service/training/evaluasi_entitas.py
git commit -m "feat(ai): pengambil entitas produk, harga, periode, cabang"

git add ai-service/app/intent_model.py ai-service/app/config.py ai-service/app/stub.py ai-service/app/main.py ai-service/tests/conftest.py ai-service/tests/test_intent_model.py ai-service/.env.example ai-service/requirements.txt
git commit -m "feat(ai): muat model intent dan ambang confidence di /v1/chat"

git add ai-service/training/train_intent.py ai-service/training/README.md ai-service/training/hasil_training.md ai-service/model/intent_model.joblib ai-service/README.md
git commit -m "feat(ai): training dan perbandingan model intent (AE-1)"

git push
```

File model ikut di-commit supaya server (Render) bisa langsung memuatnya. Bila ukurannya lebih dari sekitar 50 MB,
jangan di-commit dan diskusikan dengan Septian (misalnya training dijalankan saat build).

## Langkah 8: Kabari tim

- **Fadhillah:** dataset 6 intent disetujui dan dipakai. Minta konfirmasi bila kamus produk/periode/cabang di generator
  berubah, karena kamusnya disalin di `app/entities.py`.
- **Septian:** `stub_classify()` sudah diganti lewat `classify()`; `extract_entities()` siap dipakai saat
  `build_chat_data()` disambungkan ke `/export/products`. Variabel baru di `.env`: `INTENT_MODEL_PATH`, `INTENT_THRESHOLD`.
- **Ammar:** bentuk respons `/v1/chat` tidak berubah. Yang baru: `confidence` sekarang angka asli dari model, dan saat
  confidence di bawah 0,6 bot membalas pertanyaan klarifikasi dengan `action: null`.
- **Anggota FS:** minta mereka menulis kalimat challenge set tanpa melihat dataset (format di `data-science/intent/README.md`).

## Langkah berikutnya

1. Sambungkan `extract_entities()` ke `build_chat_data()` dengan daftar produk dari `/export/products` (bersama Septian).
2. Uji pada challenge set tulisan tim, lalu perbarui angka di README ini.
3. Bila ada server dengan RAM cukup, coba model embedding e5-small dari evaluasi DS.
4. Fitur Tambahan (AE-4, AE-5): RAG, prompt terstruktur, uji 10 pertanyaan di luar konteks, model sentimen.
