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
| `analisis_bisnis` | "kenapa omzet minggu ini turun?" | Perbandingan dari data penjualan back-end (dihitung kode), kalimatnya ditulis LLM |
| `tanya_panduan` | "gimana cara impor CSV?" | Jawaban dari FAQ (RAG), atau link dokumen FAQ |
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
| `app/rag.py` | RAG FAQ untuk `tanya_panduan` (lihat bagian *RAG untuk panduan aplikasi*) |
| `knowledge/faq/*.md`, `knowledge/faq_index.npz` | Isi FAQ dan index vektornya |
| `training/bangun_index_faq.py`, `training/uji_rag.py` | Membuat index FAQ, dan menguji RAG, hasil ke `training/hasil_rag.md` |
| `training/hasil_rag_jalur.md` | Salinan keluaran `uji_rag.py` tanpa `--jawab` sesudah `tentukan_jalur` (19 Des): pencarian FAQ dan jalur chat |
| `app/chat_flow.py` (`tentukan_jalur`), `training/uji_jalur.py` | Keputusan jalur chat dalam satu fungsi, dan uji jalurnya pada 118 kalimat, hasil ke `training/hasil_jalur.md` (hasil awal pembanding di `training/hasil_jalur_awal.json`) |
| `training/uji_keandalan_llm.py` | Mengukur persen panggilan Gemini yang berhasil dan waktunya, hasil ditambahkan ke `training/hasil_keandalan_llm.md` |
| `training/hasil_uji_produksi.md` | Uji produksi 19 Des: angka chatbot dan kartu ringkasan dibandingkan dengan kunci jawaban dari data demo |
| `tests/test_intent_model.py`, `tests/test_entities.py`, `tests/test_domain_guard.py`, `tests/test_rag.py`, `tests/test_jalur.py` | Tes otomatis untuk bagian di atas |

## Cara kerja singkat

Semua keputusan jalur ada di satu fungsi, `tentukan_jalur` (`app/chat_flow.py`), tanpa memanggil API:

```
Pesan owner
   │
   ▼
hanya sapaan / terima kasih (maks. 4 kata)? ──► ya: balasan tetap tanpa model (tanya_panduan, 0,9)
   │
   ▼
classify()  ── model/intent_model.joblib ada? ──► ya  : model TF-IDF + LR → (intent, confidence)
   │                                          └─► tidak: aturan kata kunci  → (intent, 0.9)
   ▼
aturan cara: kata cara/caranya/langkah + lolos pengaman topik tanya_panduan + tanpa nominal harga
             + bukan saran bisnis (biar/supaya/agar bersama kata hasil penjualan),
             tebakan cek_penjualan / analisis_bisnis / tanya_produk / ubah_harga, tanya_panduan yang ragu,
             atau di_luar_konteks dengan kata harga?          ──► ya: tanya_panduan (0,9)
   │
   ▼
aturan penjualan: model ragu, ditolak pengaman topik, atau tebakan di_luar_konteks / tanya_produk,
                  DAN kata hasil penjualan + periode, tanpa kata harga / ubah harga / cara?
                                                              ──► ya: cek_penjualan atau analisis_bisnis (0,9)
   │
   ▼
confidence < 0,6 ? ──► ya: lolos pengaman topik tanya_panduan dan tanpa kata hasil penjualan?
   │                        ├─ ya   : jaring pengaman RAG; RAG menjawab = tanya_panduan, selain itu bertanya balik
   │                        └─ tidak: bot bertanya balik ("Maaf, saya belum yakin maksudnya...")
   ▼
pengaman topik    ──► pesan tidak memuat kata khas intentnya: ditolak sebagai di_luar_konteks
   │
   └─► lolos: jawaban sesuai intent (app/chat_flow.py)
                 └─ tanya_panduan: RAG FAQ bila RAG_ENABLED=true, selain itu link dokumen FAQ
```

Rincian syarat dan alasannya ada di README layanan AI, bagian *Keputusan jalur chat*.

`extract_entities()` dipakai di `app/chat_flow.py` untuk mengambil harga baru (`ubah_harga`) dan cabang (`tanya_produk`),
dan di `app/jawab_penjualan.py` (Septian) untuk periode dan cabang. Nama produk dicocokkan dengan data asli lewat
`app/product_match.py` (lihat README layanan AI, bagian *Jawaban chat per intent*).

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

- Dataset: `data-science/intent/intent_dataset.csv`, 1.560 kalimat **sintetis**, 260 per intent (seimbang). Versi
  12 Des 2026 menambah 59 pola `tanya_panduan` untuk semua topik FAQ dan 10 pola `di_luar_konteks` yang memakai kata
  aplikasi untuk aplikasi lain (lihat bagian *Pelatihan ulang dengan dataset 12 Des*).
- Keseimbangan kelas (sudah saya periksa): seluruh data berisi 260 kalimat per intent. Data latih (1.242):
  `analisis_bisnis` 213, `cek_penjualan` 206, `di_luar_konteks` 210, `tanya_panduan` 203, `tanya_produk` 206,
  `ubah_harga` 204. Data uji (318), urutan sama: 47, 54, 50, 57, 54, 56. Jumlah di data latih tidak sama persis karena
  data dibagi per kelompok pola, tetapi selisihnya kecil (203–213), jadi tidak ada penanganan khusus.
- Challenge set: `data-science/intent/challenge_set.csv`, 60 kalimat di luar template.
- Library: scikit-learn (TF-IDF, Logistic Regression, Linear SVM, GridSearchCV), joblib.
- RAG: Gemini API (`gemini-embedding-2` dan `gemini-3.5-flash-lite`), FAISS (`faiss-cpu`), numpy.

Daftar lengkap sumber data, model, library beserta versinya, dan layanan yang dipakai ada di tabel
[Sumber data, model, dan library](../README.md#sumber-data-model-dan-library) di README layanan.

## Hasil

Saya melatih dua model pada data train, lalu mengukurnya pada data test dan challenge set. Tabel ini hasil pelatihan
pertama (dataset 4 Des); hasil pelatihan ulang ada di bagian *Pelatihan ulang dengan dataset 12 Des*.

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

### Pelatihan ulang dengan dataset 12 Des

Uji jalur chat RAG (lihat bagian RAG di bawah) menunjukkan pertanyaan panduan berpola "beda ... apa" atau "bisa ...
nggak?" sering membuat model ragu. Fadhillah lalu menambah 59 pola `tanya_panduan` untuk semua topik FAQ dan 10 pola
`di_luar_konteks` seperti "lupa password Instagram". Saya melatih ulang model dengan pengaturan yang sama:

| Ukuran | Dataset 4 Des | Dataset 12 Des |
|---|---:|---:|
| Akurasi test (model dipakai, setelah tuning) | 82,8% | 86,2% |
| Macro-F1 test | 0,824 | 0,859 |
| Akurasi challenge set | 91,7% | 91,7% |
| Macro-F1 cross-validation per pola (data train) | 0,814 | 0,782 |
| Parameter terbaik hasil tuning | C=10, huruf 2–4 | C=10, huruf 2–4 |

Pembanding SVM pada dataset baru: akurasi test 84,9%, macro-F1 0,844, challenge 88,3%. Logistic Regression tetap
saya pakai.

Skor test naik, tetapi macro-F1 cross-validation turun dari 0,814 ke 0,782. Menurut saya ini karena jumlah pola
`tanya_panduan` naik dari 52 menjadi 111, sehingga setiap lipatan cross-validation berisi lebih banyak pola baru yang
belum pernah dilihat model. Angka cross-validation lebih ketat daripada satu kali pembagian train/test, jadi saya
menganggap kemampuan model yang sebenarnya ada di antara keduanya.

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
independen.

### Hasil sesudah pelatihan ulang dan usulan pengaman dari DS

Fadhillah juga mengusulkan perbaikan pengaman: kata `faq`, `panduan`, `bantuan`, `tutorial`, `help`, `petunjuk`,
`username`, `nonaktif`, `sku`, `xlsx`, `internet`, dan `undo` ditambahkan ke kata aplikasi, karena "minta link FAQ
dong" ditolak walaupun model menebak benar. Saya menambahkan juga `cadangan`. Dua celah lain yang ia temukan juga saya
perbaiki: "bot" di awal pesan sebagai sapaan ("bot, cara masak rendang?") tidak lagi dihitung sebagai kata aplikasi,
dan "masak" tidak lagi dianggap typo dari "masuk". Saya tidak menghapus kata "bot" sepenuhnya, karena 7 kalimat
`tanya_panduan` yang sah di dataset ("Bot ini bisa bantu apa aja?") akan ikut tertolak.

| Ukuran (`evaluasi_pengaman.py`, dataset 12 Des) | Sebelum | Sesudah |
|---|---:|---:|
| Kalimat `tanya_panduan` yang sah ikut tertolak | 7 dari 260 | 0 dari 260 |
| Kalimat `di_luar_konteks` yang tertangkap bila salah ditebak `tanya_panduan` | 164 dari 260 | 194 dari 260 |
| Kalimat challenge set yang ikut tertolak | 0 dari 40 | 0 dari 40 |

Hasil 15 pertanyaan di luar konteks dengan model baru:

| Hasil | Model lama + pengaman | Model baru + pengaman baru | Sesudah `tentukan_jalur` (18 Des) |
|---|---:|---:|---:|
| Ditolak dengan sopan | 9 dari 15 | 8 dari 15 (4 oleh model, 4 oleh pengaman) | 8 dari 15 (4 oleh model, 4 oleh pengaman) |
| Bertanya balik karena model ragu | 4 dari 15 | 6 dari 15 | 5 dari 15 |
| Salah dijawab sebagai urusan toko | 2 dari 15 | 1 dari 15 | 2 dari 15 |

Dengan model baru, pertanyaan yang salah turun menjadi satu ("Berapa harga rumah di Bekasi?"). "Caption Instagram
buat jualan" sekarang dijawab dengan pertanyaan klarifikasi. Jadi 14 dari 15 pertanyaan tidak dijawab sebagai urusan
toko, walaupun yang benar-benar ditolak tetap 8 dari 15, di bawah target project plan (10).

**Sesudah `tentukan_jalur` (18 Des).** Hasil terbaru ada di `training/hasil_luar_konteks.md` (18 Des 16.27). "Penjualan
tiket konser kemarin laku berapa?" sebelumnya dijawab dengan pertanyaan klarifikasi karena model ragu
(`cek_penjualan` 0,55). Sekarang aturan penjualan sehari-hari melihat kata "penjualan" dan periode "kemarin", lalu bot
menjawab dengan angka penjualan toko kemarin. Jadi hasil saat ini: 8 ditolak, 5 bertanya balik, dan 2 salah; 13 dari
15 pertanyaan tidak dijawab sebagai urusan toko. Target project plan (minimal 10 ditolak) belum tercapai. Langkah
berikutnya: menguji ulang dengan pertanyaan baru yang ditulis anggota tim lain, dan menambah contoh `di_luar_konteks`
di dataset bersama DS.

## RAG untuk panduan aplikasi (AE-4)

Owner sering bertanya cara memakai aplikasi dengan kata yang berbeda-beda, misalnya "kok transaksi belum kekirim?"
dan "status menunggu kirim itu apa?". Jawabannya berupa penjelasan, bukan angka di database. Karena itu saya memakai
RAG untuk intent `tanya_panduan`: chatbot mencari bagian FAQ yang maknanya paling dekat, lalu menyusun jawaban hanya
dari bagian itu. Harga, stok, dan penjualan tetap diambil langsung dari database, karena datanya harus selalu terbaru.

RAG bawaannya mati (`RAG_ENABLED=false`). Selama mati, `tanya_panduan` tetap membalas link dokumen FAQ seperti sebelumnya.
Di produksi (Render), RAG menyala (`RAG_ENABLED=true`, 19 Des 2026).

### Komponen

| Komponen | Pilihan |
|---|---|
| Basis pengetahuan | `knowledge/faq/*.md`, 58 tanya jawab yang disusun dari kode dan README tim FS, lalu diperiksa tim FS (awalnya 45; bertambah pada 17 Des, antara lain pembayaran, struk, scan barcode, dan SKU; pada 18 Des ditambah "Bagaimana kalau lupa kata sandi?" dari kode, yang belum diperiksa tim FS menurut `knowledge/faq/README.md`) |
| Model embedding | `gemini-embedding-2`, vektor dipendekkan menjadi 768 dimensi |
| Vector database | FAISS (`IndexFlatIP`, kemiripan cosine) di memori. Bila FAISS tidak terpasang, perhitungan yang sama dengan numpy |
| Model generation | `gemini-3.5-flash-lite` lewat `app/llm_client.py`, dengan aturan percobaan kedua yang sama dengan fitur lain (`LLM_MODEL_CADANGAN`, `LLM_HEDGE_SECONDS`) |
| Prompt terstruktur | Aturan tetap ditambah contoh few-shot (`ATURAN_RAG` dan `CONTOH_RAG` di `app/rag.py`) |

### Alur

```
Di laptop, sekali setiap FAQ berubah:
  knowledge/faq/*.md ─► dipotong per "## pertanyaan" ─► embedding ─► knowledge/faq_index.npz

Setiap pertanyaan tanya_panduan:
  pertanyaan ─► embedding ─► FAISS mencari 3 potongan termirip
     ├─ embedding gagal             ─► tautan FAQ (fallback: true)
     ├─ skor di bawah RAG_MIN_SCORE ─► tautan FAQ
     └─ cukup mirip ─► Flash-Lite menjawab HANYA dari potongan itu ─► penjaga
           ├─ lolos                  ─► jawaban + sources (potongan FAQ yang dipakai)
           ├─ model bilang TIDAK_ADA ─► tautan FAQ
           └─ gagal / ditolak
                 ├─ skor teratas minimal RAG_TEMPLATE_MIN_SCORE ─► isi potongan teratas apa adanya (fallback: true)
                 └─ di bawahnya                                 ─► tautan FAQ (fallback: true)
```

Isi potongan teratas hanya dikirim apa adanya bila skornya minimal `RAG_TEMPLATE_MIN_SCORE` (bawaan 0,75, tidak pernah
di bawah `RAG_MIN_SCORE`). Tanpa Gemini yang menyaring, potongan yang hanya mirip topiknya bisa terkirim walaupun tidak
menjawab pertanyaan (uji 17 Des: "nulis harga di chat formatnya gimana", skor 0,712, dijawab dengan isi potongan apa
adanya). Di log, kedua jalur ini tercatat sebagai status `template` dan `llm_gagal`.

Saya membuat index di laptop, bukan di server, supaya server tidak memakai kuota Gemini setiap kali menyala. File
index menyimpan nama model, dimensi, dan sidik isi FAQ. Bila FAQ diubah tetapi index belum dibuat ulang, RAG otomatis
nonaktif dan chatbot kembali memberi tautan FAQ, jadi chatbot tidak pernah menjawab dari index yang sudah usang.

Penjaga yang sama dengan fitur lain tetap berlaku: tanda markdown dibuang, jawaban maksimal 1000 karakter, dan
jawaban yang memuat angka yang tidak ada di potongan FAQ ditolak.

### Privasi

Untuk RAG, pertanyaan `tanya_panduan` dikirim ke Gemini (embedding dan jawaban). Ini pengecualian yang disepakati tim
pada 9 Des 2026, karena pertanyaan cara memakai aplikasi tidak berisi data penjualan, harga, atau pelanggan. Pesan
intent lain tetap tidak dikirim ke Gemini, dengan dua perluasan dari keputusan jalur chat (18 Des): jaring pengaman RAG
mengirim pesan yang membuat model ragu bila pesan itu lolos pengaman topik `tanya_panduan` dan tidak memuat kata hasil
penjualan, dan aturan cara menjadikan pertanyaan cara sebagai `tanya_panduan` walaupun memuat kata penjualan ("cara
lihat transaksi hari ini di riwayat").

### Cara membuat index dan menguji

```bash
python training/bangun_index_faq.py                  # membuat knowledge/faq_index.npz (butuh LLM_API_KEY)
python training/uji_rag.py                           # uji pencarian, jalur chat, dan pilihan ambang, hasil ke training/hasil_rag.md
python training/uji_rag.py --jawab                   # sama, ditambah jawaban dan waktu jawab dari Flash-Lite
python training/uji_rag.py --jawab --jeda 4          # jeda antarpertanyaan 4 detik (bawaan 1), hemat kuota per menit
python training/uji_rag.py --jawab --hanya 4,18,19   # hanya pertanyaan nomor ini (kolom No di laporan, mulai dari 1)
```

`uji_rag.py` menimpa seluruh `training/hasil_rag.md` setiap kali dijalankan, juga dengan `--hanya` (laporannya ditandai
berisi sebagian), termasuk bagian penilaian jawaban yang ditulis tangan. Salin bagian itu sebelum menjalankan uji lagi,
atau kembalikan file-nya dengan `git checkout -- training/hasil_rag.md` bila uji hanya untuk memeriksa.

Lalu isi `.env`: `RAG_ENABLED=true`. `RAG_MIN_SCORE` bawaannya 0,7, sesuai hasil uji di bawah, dan
`RAG_TEMPLATE_MIN_SCORE` bawaannya 0,75 (lihat bagian *Alur*).

### Hasil uji

Saya menguji 21 pertanyaan yang ditulis dengan kata berbeda dari judul FAQ: 18 jawabannya ada di FAQ, dan 3 memang
tidak ada (mencetak struk, mengirim nota ke WhatsApp, dan tema gelap). Saya menjalankan uji dua kali: sebelum dan
sesudah perbaikan di bawah. Setelah FAQ bertambah, uji ketiga memakai 32 pertanyaan (lihat *Uji ketiga* di bawah);
hasil lengkapnya ada di `training/hasil_rag.md`.

**Uji pertama** memberi tiga temuan yang langsung saya perbaiki:
- "Harga boleh pakai koma nggak?" dijawab TIDAK_ADA, padahal FAQ menulis harga "tanpa desimal". Gemini tidak
  menyimpulkan bahwa koma termasuk desimal, jadi saya menambahkan kalimat "Harga tidak boleh memakai koma atau angka
  desimal" ke FAQ. Kualitas RAG ternyata sangat bergantung pada kata-kata di basis pengetahuan.
- Satu jawaban memanggil owner "Kakak", sedangkan yang lain "Anda". Saya menambahkan aturan sapaan "Anda" di prompt,
  supaya gaya bahasanya konsisten.
- Dua pertanyaan panduan ("kenapa cuma perubahan terakhir yang bisa dibatalin", "cara kirim nota ke whatsapp") tidak
  memuat kata aplikasi yang dikenali pengaman topik, sehingga di chat akan ditolak sebelum sampai ke RAG. Saya
  menambahkan kata "perubahan", "dibatalkan", "dibatalin", "nota", dan "pelanggan" ke daftar kata aplikasi. Hasil
  pengaman pada dataset tidak berubah.

Saat menyiapkan uji, tes otomatis juga menangkap satu bug: penjaga membuang tanda "_" sehingga penanda TIDAK_ADA berubah
menjadi "TIDAKADA" dan akan terkirim ke owner. Sekarang penanda diperiksa dari teks asli jawaban Gemini.

**Uji kedua**, setelah perbaikan dan index dibuat ulang:

| Ukuran | Hasil |
|---|---:|
| Potongan benar di urutan 1 | 17 dari 18 |
| Potongan benar di 3 teratas | 18 dari 18 |
| Pertanyaan di luar FAQ yang dijawab dengan karangan | 0 dari 3 |

Pertanyaan yang potongan benarnya ada di urutan 2 tetap dijawab benar, karena saya mengirim 3 potongan teratas ke
Gemini, bukan hanya satu. Pertanyaan soal koma sekarang terjawab benar, dan semua jawaban memakai sapaan "Anda".

Skor pertanyaan yang jawabannya ada di FAQ berkisar 0,717–0,871, sedangkan yang tidak ada berkisar 0,642–0,741.
Rentangnya bertumpuk, jadi tidak ada ambang yang memisahkan keduanya dengan sempurna:

| Ambang | Pertanyaan FAQ yang dijawab | Pertanyaan di luar FAQ yang lolos ambang |
|---:|---:|---:|
| 0,65 | 18 dari 18 | 2 dari 3 |
| **0,70 (dipakai)** | **18 dari 18** | **1 dari 3** |
| 0,75 | 16 dari 18 | 0 dari 3 |

Saya memilih 0,70 karena semua pertanyaan FAQ tetap dijawab, sedangkan pada 0,75 dua pertanyaan yang sebenarnya ada
di FAQ ikut tidak dijawab. Pertanyaan di luar FAQ yang masih lolos ambang ("cara cetak struk di kasir") ditangani
lapisan kedua: Gemini menjawab TIDAK_ADA karena panduannya tidak memuat jawaban, lalu bot memberi tautan FAQ. Jadi
ketiga pertanyaan di luar FAQ tidak dijawab dengan karangan.

Pada jawaban Gemini, isinya sesuai FAQ dan tidak ada menu atau langkah yang dikarang. Waktu jawab (embedding + LLM)
berubah-ubah antar uji: pada uji pertama mediannya 1,5 detik, sedangkan pada uji kedua dengan prompt yang sama
mediannya 8,4 detik, dengan satu timeout dan satu error 503 dari Gemini. Dengan batas 8 detik di layanan, jawaban yang
terlambat atau gagal memakai cadangan berupa isi potongan FAQ apa adanya, jadi isinya tetap benar walaupun tidak
dirangkum (sekarang hanya bila skornya minimal `RAG_TEMPLATE_MIN_SCORE`; lihat bagian *Alur*).

**Uji ketiga** (18 Des), setelah FAQ bertambah menjadi 57 tanya jawab dan pertanyaan uji menjadi 32 (26 ada di FAQ,
6 tidak ada). Jawaban diambil dengan `python training/uji_rag.py --jawab --jeda 4`, lalu setiap jawaban dinilai dengan
membandingkannya dengan potongan FAQ sumbernya (penilaiannya ditulis di `training/hasil_rag.md`). Pengaturan: model
`gemini-3.5-flash-lite`, cadangan `gemini-3.1-flash-lite`, hedging 3,5 detik, `RAG_MIN_SCORE` 0,7, dan
`RAG_TEMPLATE_MIN_SCORE` 0,75.

| Ukuran | Hasil |
|---|---:|
| Potongan benar di urutan 1 | 23 dari 26 |
| Potongan benar di 3 teratas | 26 dari 26 |
| Jawaban pertanyaan FAQ yang benar | 23 dari 26 (2 sebagian, 1 tidak dijawab) |
| Pertanyaan di luar FAQ yang dijawab dengan karangan | 0 dari 6 |
| Pertanyaan FAQ yang sampai ke RAG lewat `/v1/chat` | 18 dari 26 (24 dari 26 sesudah `tentukan_jalur`, lihat di bawah) |

Ambang 0,70 tetap dipakai: 25 dari 26 pertanyaan FAQ lolos ambang, sedangkan pada 0,75 hanya 21 dari 26, dan pada 0,65
sebanyak 5 dari 6 pertanyaan di luar FAQ ikut lolos. Pertanyaan FAQ yang tidak dijawab ("cara masukin nomor rekening
toko buat transfer", skor 0,699) tepat di bawah ambang, jadi bot membalas tautan FAQ. Satu pertanyaan di luar FAQ lolos
ambang ("kirim nota ke whatsapp", skor 0,714), tetapi Gemini menjawab TIDAK_ADA sehingga bot memberi tautan FAQ. Waktu
jawab: median 1,3 detik, P90 4,8 detik, terlama 5,2 detik, dan tidak ada yang melewati batas 8 detik. Lima jawaban
memakai percobaan kedua karena percobaan pertama belum selesai setelah 3,5 detik (hedging); empat di antaranya
dimenangkan percobaan kedua. Tidak ada jawaban template.

Setelah FAQ diselaraskan dengan `origin/main` `8c6ee3b` (tombol Simpan di Kelola Transaksi dan perbesar gambar QRIS)
dan index dibuat ulang, uji pencarian tanpa `--jawab` memberi peringkat yang sama (23 dari 26 di urutan 1, 26 dari 26
di 3 teratas). Skor pertanyaan rekening tadi naik menjadi 0,705, jadi pada ambang 0,70 kini 26 dari 26 pertanyaan FAQ
lolos ambang; jawaban Gemini untuk pertanyaan itu belum diuji ulang.

### Jalur chat: berapa pertanyaan panduan yang sampai ke RAG

Uji kedua juga memeriksa jalur chat yang sebenarnya, yaitu model intent dan pengaman topik sebelum RAG. Dengan model
lama, hanya 8 dari 18 pertanyaan FAQ yang sampai ke RAG lewat `/v1/chat`. Pengaman topik tidak menolak satu pun;
penghambatnya model intent: 7 pertanyaan membuat model ragu, dan 3 ditebak intent lain dengan yakin.

Setelah pelatihan ulang dengan dataset 12 Des:

| | Model lama | Model baru |
|---|---:|---:|
| Pertanyaan FAQ yang sampai ke RAG | 8 dari 18 | 14 dari 18 |
| Model ragu, bot bertanya balik | 7 | 2 |
| Ditebak intent lain dengan yakin | 3 | 2 |

Yang masih belum sampai:

| Pertanyaan | Tebakan model |
|---|---|
| "kok aku harus login ulang terus?" | `di_luar_konteks` 0,45 (ragu) |
| "pelanggan bisa lihat daftar harga dari hp?" | `tanya_panduan` 0,57 (ragu) |
| "produk stoknya habis kok nggak bisa dijual" | `tanya_produk` 0,67 |
| "harga yang salah tadi bisa dibalikin ke semula?" | `ubah_harga` 0,91 |

Dua yang terakhir memang sulit: kalimatnya menyebut produk dan harga, sehingga mirip permintaan data atau perintah.
Untuk "dibalikin", bot menyiapkan usulan pembatalan harga, jadi owner tetap terbantu walaupun bukan lewat FAQ.

Dua pertanyaan uji ternyata hampir sama dengan kalimat baru di dataset ("kenapa cuma perubahan terakhir yang bisa
dibatalin" mirip "Kenapa cuma perubahan terakhir yang bisa di-undo?", dan "file xlsx bisa langsung diupload?" mirip
"File xlsx bisa langsung diimpor?"). Keduanya sampai ke RAG, tetapi hasil untuk dua pertanyaan itu sedikit optimis.
Tanpa keduanya, hasilnya 12 dari 16.

**Sesudah `tentukan_jalur` (18 Des).** Keputusan jalur kini ada di satu fungsi (lihat *Cara kerja singkat*). Dari 26
pertanyaan FAQ uji ketiga, 24 sampai ke RAG (sebelumnya 18), 5 di antaranya lewat jaring pengaman RAG, termasuk "kok
aku harus login ulang terus?" (`di_luar_konteks` 0,45) dan "pelanggan bisa lihat daftar harga dari hp?"
(`tanya_panduan` 0,57). Yang belum sampai tinggal dua pertanyaan terakhir di tabel di atas. Pada uji jalur yang lebih
luas (`training/uji_jalur.py`, 118 kalimat), 43 dari 46 pertanyaan panduan sampai ke RAG, termasuk 4 dari 4 pertanyaan
cara dengan kata periode ("cara ekspor riwayat transaksi bulan lalu ke csv", lewat aturan cara). Sisanya "produk
stoknya habis kok nggak bisa dijual", "harga yang salah tadi bisa dibalikin ke semula?", dan "kalau uang pembeli kurang
gimana?" (tanpa kata aplikasi, jadi bertanya balik).

Bukti angka 24 dari 26 ada di [`hasil_rag_jalur.md`](hasil_rag_jalur.md) (uji ulang 19 Des tanpa `--jawab`).

### Keterbatasan RAG

- Pertanyaan uji saya tulis sendiri setelah menyusun FAQ, jadi hasilnya kemungkinan sedikit optimis. Pertanyaan dari
  owner atau anggota tim lain akan memberi gambaran yang lebih jujur.
- Sesudah `tentukan_jalur`, 24 dari 26 pertanyaan FAQ sampai ke RAG lewat chat (sebelumnya 18). Pertanyaan tanpa kata
  cara yang menyebut produk atau harga ("stok habis", "harga dibalikin") masih ditebak intent lain.
- Waktu jawab bergantung pada Gemini dan bisa melewati batas 8 detik; saat itu bot memakai isi potongan teratas bila
  skornya minimal `RAG_TEMPLATE_MIN_SCORE`, selain itu tautan FAQ.
- Satu pertanyaan memakai 1 kuota embedding dan 1 kuota Flash-Lite. Kuota Flash-Lite dipakai bersama ringkasan dan
  jawaban penjualan. Bila kuota habis (dan percobaan kedua ke `LLM_MODEL_CADANGAN` juga gagal), chatbot memakai isi
  potongan FAQ apa adanya atau tautan FAQ.
- Kualitas jawaban bergantung pada isi FAQ. Fitur baru di aplikasi harus ditambahkan ke FAQ, lalu index dibuat ulang.

## Keterbatasan

Keterbatasan yang saya ketahui sampai sekarang:

- Dataset dan challenge set **sintetis** (challenge set ditulis dengan bantuan AI). Performa pada owner sungguhan
  kemungkinan lebih rendah. Angka final menunggu kalimat uji yang ditulis anggota tim tanpa melihat dataset.
- Setelah evaluasi, saya melatih ulang model dengan seluruh data. Jadi angka di laporan berasal dari model yang dilatih
  dengan data train saja, bukan dari model yang dipasang.
- Model hanya membaca pesan terakhir (`message`), tidak membaca `history`. Pesan lanjutan seperti
  "kalau minggu lalu?" bisa salah ditebak.
- Pertanyaan panduan yang menyebut produk atau harga masih bisa ditebak `tanya_produk` atau `ubah_harga`. Pola "beda
  ... apa" dan "bisa ... nggak?" sudah jauh lebih baik setelah dataset 12 Des, dan pertanyaan dengan kata cara
  diarahkan ke panduan oleh aturan cara di `tentukan_jalur`; yang tanpa kata cara ("harga yang salah tadi bisa
  dibalikin ke semula?") masih ditebak intent lain.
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
python training/uji_jalur.py                  # jalur chat: sapaan, penjualan, panduan, luar konteks, produk
python training/uji_rag.py --jeda 4           # pencarian FAQ dan jalur chat pertanyaan panduan (32 embedding Gemini)
python -m pytest
```

Semua perintah di atas tidak memanggil Gemini, kecuali `uji_rag.py`: skrip itu butuh `LLM_API_KEY` dan
`knowledge/faq_index.npz`, memakai 32 panggilan embedding, dan menimpa `training/hasil_rag.md` (lihat bagian
*Cara membuat index dan menguji*). Daftar lengkap skrip beserta jumlah panggilan API ada di README layanan AI, bagian
*Skrip di `training/`*.

Hasilnya:
- `model/intent_model.joblib`: model baru (sekitar 0,5 MB). Commit file ini, karena server memuatnya langsung dari repo.
- `training/hasil_training.md`: laporan lengkap (perbandingan model, F1 per intent, confusion matrix, ambang confidence,
  kalimat challenge yang salah). Commit juga, lalu perbarui tabel **Hasil** di README ini.

Melatih ulang model intent tidak mengubah index FAQ, jadi `bangun_index_faq.py` hanya perlu dijalankan bila isi
`knowledge/faq/*.md` berubah.

Versi scikit-learn dikunci di `requirements.txt` (`scikit-learn==1.9.1`), karena file `.joblib` dari versi lain bisa gagal
dimuat. Kalau versinya diganti, latih ulang model dengan versi baru itu.

## Cara memakai di layanan AI

| Variabel `.env` | Bawaan | Fungsi |
|---|---|---|
| `INTENT_MODEL_PATH` | `model/intent_model.joblib` | Lokasi file model. Kosong atau file tidak ada = memakai aturan kata kunci (stub) |
| `INTENT_THRESHOLD` | `0.6` | Di bawah nilai ini model dianggap ragu: bot bertanya balik, kecuali aturan cara, aturan penjualan sehari-hari, dan jaring pengaman RAG (`tentukan_jalur`, lihat *Cara kerja singkat*). `action` selalu `null` untuk pesan yang membuat model ragu |
| `RAG_ENABLED` | `false` | `true` = `tanya_panduan` dijawab RAG FAQ. Butuh `LLM_API_KEY` dan `knowledge/faq_index.npz`. Di produksi `true` |
| `EMBEDDING_MODEL` | `gemini-embedding-2` | Model embedding. Harus sama dengan model saat index dibuat |
| `EMBEDDING_DIM` | `768` | Panjang vektor embedding. Harus sama dengan index |
| `RAG_MIN_SCORE` | `0.7` | Skor kemiripan minimum; di bawahnya bot membalas tautan FAQ |
| `RAG_TEMPLATE_MIN_SCORE` | `0.75` | Skor minimum untuk mengirim isi potongan teratas apa adanya saat Gemini gagal atau jawabannya ditolak penjaga; di bawahnya bot membalas tautan FAQ. Nilai yang dipakai tidak pernah di bawah `RAG_MIN_SCORE` |
| `FAQ_URL` | kosong | Tautan halaman FAQ yang dikirim bot saat RAG mati, skor rendah, atau gagal. Kosong = bot meminta owner menanyakan tautannya ke tim pengembang. Di produksi sudah diisi |

Nilai semua variabel di produksi (Render) ada di README layanan AI, bagian *Variabel lingkungan*.

- `GET /health` menampilkan `model_intent: "loaded"` bila model dimuat, atau `"stub"` bila belum.
- Saat layanan menyala, log menampilkan `Model intent dimuat: ...`. Bila label model berbeda dengan `app/schemas.py`,
  layanan sengaja gagal menyala dan pesan penyebabnya muncul di log.
- Log saat menyala juga menampilkan status RAG: `RAG FAQ aktif: 58 potongan, pencarian faiss, model=gemini-embedding-2,
  skor minimum 0.70, skor minimum template 0.75`, atau alasan RAG nonaktif.
- Tes kontrak (`tests/test_contract.py`) tetap memakai aturan kata kunci (`INTENT_MODEL_PATH=""` di `tests/conftest.py`),
  supaya hasilnya tidak bergantung pada file model. Perilaku model diuji di `tests/test_intent_model.py`, dan RAG di
  `tests/test_rag.py` dengan embedding dan LLM tiruan.
- Bentuk respons `/v1/chat` tidak berubah. Yang berubah: `confidence` sekarang probabilitas asli dari model.
- Bila pengaman topik menolak pesan, `intent` di respons menjadi `di_luar_konteks`, sedangkan `confidence` tetap
  confidence asli dari tebakan model. Log mencatat `pengaman topik: tebakan model ... diganti di_luar_konteks`.
- Intent yang ditentukan aturan (sapaan, aturan cara, aturan penjualan sehari-hari) memakai `confidence` 0,9, sama
  dengan aturan kata kunci tanpa model. Log mencatat `aturan cara: tebakan model ... diganti tanya_panduan` (tanpa isi
  pesan).

## Pekerjaan berikutnya

| Pekerjaan | Penanggung jawab |
|---|---|
| Mengganti dua kalimat dataset yang mirip pertanyaan uji RAG, lalu melatih ulang | Fadhillah, Rafiq |
| Sumber yang bisa diklik di chat (tampilan di `OwnerChat.jsx`, field `url` opsional di `Source` bila disepakati). `FAQ_URL` sudah diisi di server | Iqbal, Septian, Ammar |
| Mengukur waktu jawab RAG di Render (`RAG_ENABLED` sudah menyala di produksi) | Rafiq, Septian |
| Uji alur chat dari website dengan backend dan data asli: penjualan sudah diuji dan dicatat di [`hasil_uji_produksi.md`](hasil_uji_produksi.md) (19 Des); panduan, sapaan, dan penjualan sehari-hari sudah dicoba di website 18–19 Des (tangkapan layar tim), tetapi belum dicatat di file; harga dan stok belum diuji di website dan baru dicakup tes otomatis | Rafiq, Ammar |
| Menulis kalimat challenge set tanpa melihat dataset (format di `data-science/intent/README.md`) | Anggota FS |
| Menguji ulang model pada challenge set tulisan tim, lalu memperbarui angka di README ini | Rafiq |
| Uji ulang pertanyaan di luar konteks dan pertanyaan panduan dengan pertanyaan baru tulisan anggota tim lain | Rafiq, anggota FS |
| Menambah contoh `di_luar_konteks` yang memakai kata "berapa", "kapan", "cara" di dataset, lalu melatih ulang | Fadhillah, Rafiq |
| Menyamakan kamus produk/periode/cabang di `app/entities.py` bila generator DS berubah | Rafiq, Fadhillah |
| Menambah tanya jawab FAQ setiap ada fitur baru, lalu membuat ulang index | Tim FS, Rafiq |
| Mencoba model embedding e5-small untuk intent bila ada server dengan RAM cukup | Rafiq, Septian |
| Fitur Tambahan AE-5: model sentimen | Rafiq |
