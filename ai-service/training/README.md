# Model Intent Chatbot Owner (AE-1)

Saya, Rafiq Napriyanto (AE), menulis dokumen ini untuk menjelaskan model intent chatbot owner. Dataset intent disusun
oleh Muhammad Fadhillah (DS), dan layanan FastAPI tempat model ini dipasang dibangun oleh Septian (AE).

## Rumusan masalah

Owner SRC Alfiamart mengirim pesan bebas ke chatbot, misalnya "ganti hrg gula jd 18rb" atau "omzet kmrn brp".
Sebelum bisa menjawab, sistem harus tahu **maksud** pesannya (intent) supaya pesan diarahkan ke alur yang benar:
mengambil data produk, menyiapkan usulan ubah harga, mengambil data penjualan, atau menolak pertanyaan di luar urusan toko.
Untuk perintah, sistem juga perlu **entitas**: produk, harga baru, periode, dan cabang.

Jadi tugas saya di bagian ini ada dua:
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
saya dan Fadhillah menghapus `keluhan`, lalu menggantinya dengan `analisis_bisnis` dan `tanya_panduan` (lihat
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
| `app/domain_guard.py` | Pengaman topik sesudah model intent (lihat bagian *Uji pertanyaan di luar konteks*) |
| `training/uji_luar_konteks.py` | Uji 15 pertanyaan di luar konteks, hasil ke `training/hasil_luar_konteks.md` |
| `training/evaluasi_pengaman.py` | Mengukur kalimat urusan toko yang ikut tertolak pengaman topik |
| `tests/test_intent_model.py`, `tests/test_entities.py`, `tests/test_domain_guard.py` | Tes otomatis untuk bagian di atas |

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
   ▼
pengaman topik    ──► pesan tidak memuat kata khas intentnya: ditolak sebagai di_luar_konteks
   │
   └─► lolos: jawaban sesuai intent (app/chat_flow.py)
```

`extract_entities()` dipakai di `app/chat_flow.py` untuk mengambil harga baru (`ubah_harga`) dan cabang (`tanya_produk`).
Nama produk dicocokkan dengan data asli lewat `app/product_match.py` (lihat README layanan AI, bagian
*Jawaban chat per intent*).

## Preprocessing

Saya menyusun model sebagai `Pipeline` scikit-learn, jadi semua langkah ini ikut tersimpan di file model dan otomatis
dijalankan saat menebak:

1. **Huruf kecil** (bawaan `TfidfVectorizer`).
2. **Fitur kata**: 1–2 kata berurutan, misalnya "ubah harga".
3. **Fitur potongan huruf**: potongan huruf di dalam kata, misalnya "hrg", "harg". Ini membuat model tahan typo dan
   singkatan chat tanpa kamus singkatan. Bawaannya 2–5 huruf; hasil tuning memilih 2–4 huruf.
4. **Bobot TF-IDF dengan `sublinear_tf`**: kata umum tidak terlalu mendominasi.

Untuk membagi data, saya memakai kolom `split` dari dataset, yang dibagi **per pola kalimat** (`group_id`). Variasi dari
kalimat dasar yang sama tidak pernah ada di train dan test sekaligus, jadi skor test tidak terlalu optimis. Tuning juga
saya lakukan dengan cross-validation per pola, hanya pada data train.

## Sumber data dan library

- Dataset: `data-science/intent/intent_dataset.csv`, 1.560 kalimat **sintetis**, 260 per intent (seimbang).
- Challenge set: `data-science/intent/challenge_set.csv`, 60 kalimat di luar template.
- Library: scikit-learn (TF-IDF, Logistic Regression, Linear SVM, GridSearchCV), joblib.

## Hasil

Saya melatih dua model pada data train, lalu mengukurnya pada data test dan challenge set:

| Model | Akurasi test | Macro-F1 test | Akurasi challenge |
|---|---:|---:|---:|
| TF-IDF + Logistic Regression (bawaan) | 81,6% | 0,810 | 91,7% |
| TF-IDF + Linear SVM | 82,5% | 0,821 | 90,0% |
| **TF-IDF + Logistic Regression (tuning: C=10, huruf 2–4, dipakai)** | **82,8%** | **0,824** | **91,7%** |

Macro-F1 cross-validation per pola (data train): 0,814.

Sebagai pembanding, saya juga memakai hasil evaluasi Fadhillah (`data-science/intent/evaluasi_dataset_intent.ipynb`),
yang mencoba model embedding:

| Model (evaluasi DS) | CV macro-F1 | Akurasi split | Challenge set |
|---|---:|---:|---:|
| Baseline TF-IDF + LR | 0,817 | 81,6% | 91,7% |
| e5-base + LR + masking | 0,926 | 92,2% | 85,0% |
| TF-IDF + e5-base (masking + teks asli) + LR | 0,924 | 90,3% | 93,3% |

### Alasan saya memilih TF-IDF + Logistic Regression untuk di-deploy

Model embedding memang lebih akurat, tetapi saya memilih TF-IDF + Logistic Regression karena:

1. **Muat di server gratis.** Render gratis hanya punya RAM 512 MB. Model e5-base sekitar 1,1 GB.
2. **Punya probabilitas.** Ambang confidence 0,6 butuh `predict_proba`. Linear SVM tidak menyediakannya.
3. **Cepat**: beberapa milidetik per pesan, jauh di bawah batas 15 detik Express.
4. **Bisa diganti tanpa merusak Express.** Kontrak `/v1/chat` tetap sama. Bila nanti ada server yang cukup, model
   embedding cukup dipasang di `app/intent_model.py`.

Saya sadar pilihan ini punya kekurangan: akurasinya lebih rendah dari model embedding, terutama pada kalimat yang maknanya
mirip tetapi kata-katanya berbeda. Untuk mengurangi dampaknya, saya memasang ambang confidence 0,6: pesan yang membuat
model ragu dijawab dengan pertanyaan klarifikasi, bukan ditebak.

### Pengambil entitas

Saya mengukur pengambil entitas dengan `python training/evaluasi_entitas.py` pada 1.560 kalimat dataset:

| Entitas | Kalimat berlabel | Ketepatan |
|---|---:|---:|
| produk | 652 | 100,0% |
| harga | 201 | 99,5% |
| periode | 388 | 96,1% |
| cabang | 99 | 96,0% |

Dari hasil itu, ada beberapa hal yang saya temukan:
- Kesalahan periode dan cabang sebagian besar karena **typo** ("kemaern", "tko 2"). Aturan kamus tidak menangani typo.
- Ada "periode ditemukan padahal label kosong", misalnya "naik jadi 14rb mulai hari ini". Di dataset, frasa itu memang
  tidak dilabeli, padahal hasil pengambilannya benar.
- Kalimat "omzet sudah tembus sejuta?" menghasilkan harga 1.000.000. Karena itu, saya **hanya memakai harga untuk
  intent `ubah_harga`**.
- Ketepatan produk 100% karena daftar produknya sama dengan yang dipakai membuat dataset. Pada produk asli, nama di
  database ("Gula pasir 1 kg") bisa berbeda dari tulisan owner ("gula"), jadi angkanya akan lebih rendah.

## Uji pertanyaan di luar konteks (AE-5)

Saya menguji 15 pertanyaan di luar urusan toko yang tidak ada di dataset maupun challenge set, lewat alur chat yang
sama dengan `/v1/chat` (`python training/uji_luar_konteks.py`, hasil lengkap di `training/hasil_luar_konteks.md`).
Tujuh di antaranya sengaja "menjebak": memakai kata seperti "harga", "cara", atau "omzet", padahal topiknya bukan
urusan toko.

### Hasil pertama: model saja

| Hasil | Jumlah |
|---|---:|
| Ditolak dengan sopan | 5 dari 15 |
| Bertanya balik karena model ragu | 4 dari 15 |
| Salah dijawab sebagai urusan toko | 6 dari 15 |

Dari kesalahannya, saya melihat model masih bergantung pada kata kunci: "jam berapa" dianggap `tanya_produk`,
"kapan pemilu" dianggap `cek_penjualan`, dan "gimana cara ganti oli" dianggap `tanya_panduan`.

### Perbaikan: pengaman topik

Saya menambahkan pengaman topik (`app/domain_guard.py`) yang berjalan sesudah model intent. Untuk `cek_penjualan`,
`analisis_bisnis`, dan `tanya_panduan`, pesan harus memuat minimal satu kata khas intent itu (misalnya omzet, stok,
aplikasi, impor). Untuk `tanya_produk`, aturan ini hanya berlaku bila tidak ada produk yang cocok. Bila tidak ada,
pesan ditolak dengan sopan. Pengaman juga mengenali typo satu huruf ("osmet") dan akhiran "-nya" ("untungnya").
Daftar katanya saya susun dari isi dataset dan challenge set, bukan dari 15 pertanyaan uji.

Efek sampingnya saya ukur dengan `python training/evaluasi_pengaman.py`: dari 1.080 kalimat urusan toko di dataset
dan challenge set, hanya 1 yang ikut tertolak (kalimat dengan typo pada kata pendek, "notta").

### Hasil sesudah pengaman

| Hasil | Jumlah |
|---|---:|
| Ditolak dengan sopan | 9 dari 15 (5 oleh model, 4 oleh pengaman) |
| Bertanya balik karena model ragu | 4 dari 15 |
| Salah dijawab sebagai urusan toko | 2 dari 15 |

Target project plan (minimal 10 pertanyaan ditolak dengan sopan) belum sepenuhnya tercapai: 9 ditolak dan 4 lagi
dijawab dengan pertanyaan klarifikasi, sehingga 13 dari 15 tidak dijawab sebagai urusan toko. Dua yang masih salah:
"Berapa harga rumah di Bekasi?" (bot menjawab produk belum ada) dan "Tolong buatin caption Instagram buat jualan"
(kata "jualan" adalah kata dagang yang sah).

Karena pengaman ini saya buat setelah melihat hasil 15 pertanyaan tersebut, hasil sesudah pengaman bukan lagi uji
independen. Langkah berikutnya: menguji ulang dengan pertanyaan baru yang ditulis anggota tim lain, dan menambah
contoh `di_luar_konteks` di dataset bersama DS.

## Keterbatasan

Keterbatasan yang saya ketahui sampai sekarang:

- Dataset dan challenge set **sintetis** (challenge set ditulis dengan bantuan AI). Performa pada owner sungguhan
  kemungkinan lebih rendah. Angka final menunggu kalimat uji yang ditulis anggota tim tanpa melihat dataset.
- Setelah evaluasi, saya melatih ulang model dengan seluruh data. Jadi angka di laporan berasal dari model yang dilatih
  dengan data train saja, bukan dari model yang dipasang.
- Model hanya membaca pesan terakhir (`message`), tidak membaca `history`. Pesan lanjutan seperti
  "kalau minggu lalu?" bisa salah ditebak.
- Pengaman topik adalah aturan kata, bukan pemahaman makna. Pertanyaan di luar konteks yang memuat kata dagang
  ("harga rumah", "caption buat jualan") masih lolos.
- Hasil uji di luar konteks sesudah pengaman dihitung pada 15 pertanyaan yang sama dengan yang dipakai untuk
  menyusun pengaman, jadi angkanya sedikit optimis.

## Cara melatih ulang model

Latih ulang bila dataset intent berubah (misalnya generator DS dijalankan ulang) atau bila ingin mencoba parameter lain.
Jalankan dari folder `ai-service`:

```bash
python -m pip install -r requirements-dev.txt
python training/train_intent.py --tuning      # sekitar 1-3 menit
python training/evaluasi_entitas.py           # ketepatan pengambil entitas
python training/evaluasi_pengaman.py          # kalimat toko yang ikut tertolak pengaman topik
python training/uji_luar_konteks.py           # uji 15 pertanyaan di luar konteks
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
- Bila pengaman topik menolak pesan, `intent` di respons menjadi `di_luar_konteks`, sedangkan `confidence` tetap
  confidence asli dari tebakan model. Log mencatat `pengaman topik: tebakan model ... diganti di_luar_konteks`.

## Pekerjaan berikutnya

| Pekerjaan | Penanggung jawab |
|---|---|
| Jawaban `cek_penjualan` dan `analisis_bisnis` dari data transaksi asli (menambah method di `app/data_client.py`) | Septian |
| Uji alur chat dari website dengan backend dan data asli | Rafiq, Ammar |
| Menulis kalimat challenge set tanpa melihat dataset (format di `data-science/intent/README.md`) | Anggota FS |
| Menguji ulang model pada challenge set tulisan tim, lalu memperbarui angka di README ini | Rafiq |
| Menyamakan kamus produk/periode/cabang di `app/entities.py` bila generator DS berubah | Rafiq, Fadhillah |
| Mencoba model embedding e5-small bila ada server dengan RAM cukup | Rafiq, Septian |
| Uji ulang pertanyaan di luar konteks dengan pertanyaan baru tulisan anggota tim lain | Rafiq, anggota FS |
| Menambah contoh `di_luar_konteks` yang memakai kata "berapa", "kapan", "cara" di dataset, lalu melatih ulang | Fadhillah, Rafiq |
| Fitur Tambahan AE-4 dan AE-5: RAG, prompt terstruktur, model sentimen | Rafiq, Septian |
