# Layanan AI SRC Alfiamart

Layanan AI ini menjawab pertanyaan owner di asisten chat dan menyiapkan kartu ringkasan bisnis di dasbor SRC Alfiamart.
Owner membuka aplikasi di browser, front-end meneruskan pesannya ke back-end Express, dan back-end memanggil layanan AI.
Layanan AI lalu mengambil data produk, harga, dan penjualan yang dibutuhkan dari back-end (`/export/*`), yang
membacanya dari database, dan mengembalikan jawaban ke back-end untuk ditampilkan: browser → front-end → back-end
Express → layanan AI → back-end `/export/*` → database. Layanan ini tidak pernah dipanggil langsung oleh browser dan
tidak tersambung ke database. Versi produksinya berjalan di Render di https://src-alfiamart.onrender.com, dengan cek
hidup di https://src-alfiamart.onrender.com/health dan dokumentasi API (Swagger) di
https://src-alfiamart.onrender.com/docs. Endpoint chat dan ringkasan di `/docs` butuh header `X-Internal-Key`, dan
kunci itu tidak dibagikan. Untuk mencobanya, pakai chatbot di website, atau jalankan layanan di laptop (bagian
[Menjalankan dan menguji di laptop](#menjalankan-dan-menguji-di-laptop)) dengan kunci dari `.env` sendiri. `/health`
terbuka tanpa kunci.

## Fitur

**Chatbot owner** (`POST /v1/chat`). Model machine learning mengenali maksud (intent) setiap pesan, lalu pesan
diarahkan ke jawaban yang sesuai:

| Pertanyaan owner | Contoh | Jawaban bot |
|---|---|---|
| Harga dan stok (`tanya_produk`) | "harga indomie goreng berapa?" | Harga dan stok per cabang dari database |
| Ubah harga (`ubah_harga`) | "naikin harga gula jadi 18rb", "batalin perubahan harga telur" | Usulan perubahan atau pembatalan harga. Owner yang menyimpannya lewat pratinjau; AI tidak pernah mengubah harga |
| Penjualan (`cek_penjualan`) | "omzet kemarin berapa?" | Jumlah transaksi, item terjual, omzet, perubahan dibanding periode sebelumnya, omzet per cabang, dan produk terlaris |
| Analisis (`analisis_bisnis`) | "kenapa omzet minggu ini turun?" | Perbandingan dengan periode sebelumnya, perubahan per cabang, produk yang paling naik dan turun, dan satu saran |
| Cara memakai aplikasi (`tanya_panduan`) | "cara impor CSV gimana?" | Jawaban dari FAQ aplikasi (RAG) |
| Di luar urusan toko (`di_luar_konteks`) | "bikinin pantun" | Penolakan sopan |
| Sapaan dan terima kasih | "halo", "makasih" | Balasan tetap, tanpa model |

Bila model belum yakin (keyakinan di bawah 0,6), bot bertanya balik, bukan menebak. Owner bisa menyebut periode dan
cabang ("omzet cabang 2 kemarin berapa?").

**Ringkasan bisnis** (`GET /v1/summaries`). Kartu di dasbor untuk penjualan dan perubahan harga, untuk 7 periode:
hari ini, kemarin, 7 hari terakhir, minggu ini, minggu lalu, bulan ini, dan bulan lalu. Kartu penjualan berisi jumlah
transaksi, item terjual, omzet, persen perubahan omzet dibanding periode sebelumnya, omzet per cabang, dan 5 produk
terlaris. Kartu perubahan harga berisi produk yang harganya berubah, dengan harga lama dan harga baru. Untuk periode
yang sama dan tanpa menyebut cabang, jawaban chat penjualan memakai angka yang sama persis dengan kartu.

**Panduan aplikasi dari FAQ (RAG).** Ada 58 tanya-jawab cara memakai aplikasi di `knowledge/faq/`. Untuk pertanyaan
panduan, bot mencari bagian FAQ yang maknanya paling dekat, lalu Gemini menyusun jawaban hanya dari bagian itu. Bila
tidak ada bagian yang cukup mirip, bot memberi tautan halaman FAQ, bukan mengarang jawaban.

**Jaring pengaman.** Beberapa aturan menjaga supaya pesan sampai ke jawaban yang tepat:
- Pertanyaan panduan yang membuat model ragu dicari dulu di FAQ, dan hanya dijawab bila ada bagian FAQ yang cukup
  mirip. Dengan jaring ini dan aturan di bawah, 24 dari 26 pertanyaan FAQ uji sampai ke RAG (sebelumnya 18), 5 di
  antaranya lewat jaring pengaman.
- Pertanyaan cara ("cara ekspor riwayat transaksi bulan lalu ke csv") diarahkan ke panduan, dan pertanyaan penjualan
  sehari-hari ("kemarin rame nggak?") ke jawaban penjualan, walaupun model menebak lain.
- Pengaman topik menolak pesan yang tidak memuat kata khas urusan toko, walaupun model menebaknya sebagai urusan toko
  ("Kapan pemilu berikutnya?").

**Keandalan LLM.** Gemini kadang lambat, sibuk, atau kehabisan kuota per menit. Setiap panggilan dibatasi 8 detik.
Bila server Gemini error, kuota per menit habis, atau Gemini belum menjawab setelah 3,5 detik, permintaan kedua dikirim
ke model cadangan dan jawaban yang lebih dulu berhasil dipakai. Bila tetap gagal, jawaban disusun template dari angka
yang sama dan ditandai `fallback: true`, sehingga layar menampilkan label "Jawaban cadangan". Pengambilan data dari
back-end dibatasi 5 detik. Dengan begitu owner selalu mendapat jawaban sebelum back-end berhenti menunggu di detik
ke-15.

### Prinsip: angka dihitung kode, LLM hanya menulis

Semua angka yang dilihat owner (omzet, jumlah transaksi, persen perubahan, harga, stok) dihitung program dari data di
database. Gemini hanya menerima angka yang sudah jadi dan diminta merangkai kalimat. Sebelum dikirim ke owner,
jawabannya diperiksa penjaga (`app/guard.py`): bila memuat angka yang tidak ada di data, atau menghilangkan angka yang
wajib disebut, jawaban ditolak dan diganti kalimat template dari angka yang sama. Jadi kesalahan tulis LLM tidak bisa
mengubah angka yang dilihat owner. Untuk chat penjualan, pesan owner tidak dikirim ke Gemini; yang dikirim hanya angka
agregat. Pertanyaan cara memakai aplikasi dikirim ke Gemini untuk RAG, sesuai keputusan tim 9 Des 2026.

## Bukti per indikator AE

Indikator dikutip dari Project Plan. Angka di kolom Catatan diambil dari file hasil di `training/`.

| Indikator | Status | Bukti di repo | Catatan |
|---|---|---|---|
| **AE-1 (Wajib).** Model mengklasifikasikan kalimat uji ke intent yang benar; README memuat rumusan masalah, tahap preprocessing, sumber data/library, tabel perbandingan metrik, dan alasan pemilihan model terbaik. | Selesai | [`training/README.md`](training/README.md), `training/train_intent.py`, `training/hasil_training.md`, `model/intent_model.joblib`, `app/intent_model.py`, `app/entities.py`, `tests/test_intent_model.py` | 6 label intent. TF-IDF + Logistic Regression (dipakai): akurasi test 86,2%, macro-F1 0,859, challenge set 91,7%. Pembanding TF-IDF + Linear SVM: 84,9%, 0,844, 88,3%; hasil model embedding dari evaluasi DS juga dibandingkan. Dataset sintetis, 1.560 kalimat. Intent `keluhan` di Project Plan diganti `analisis_bisnis` dan `tanya_panduan`, karena bot hanya dipakai owner sehingga alur "keluhan diteruskan ke owner" tidak relevan (`data-science/intent/README.md`) |
| **AE-2 (Wajib).** Jawaban dan ringkasan sesuai data produk, harga, dan penjualan di database; dipanggil melalui back-end. | Selesai | [`training/hasil_uji_produksi.md`](training/hasil_uji_produksi.md), `app/data_client.py`, `app/fakta.py`, `app/jawab_penjualan.py`, `app/ringkasan.py`, `app/chat_flow.py`, `tests/test_fakta.py`, `tests/test_ringkasan_backend.py`, `tests/test_jawab_penjualan.py`, `tests/test_chat_flow.py` | Uji produksi 19 Des 17.47 WIB lewat website: penjualan kemarin, per cabang, dan 5 produk terlaris sama persis dengan kunci jawaban dari data demo; "hari ini" berselisih tepat satu transaksi uji tim. Uji produksi ini mencakup penjualan; jawaban harga dan stok diuji dengan tes otomatis. Data demo adalah data simulasi berlabel |
| **AE-3 (Wajib).** Endpoint model dapat diakses online oleh back-end dan mengembalikan hasil sesuai kontrak API. | Selesai | [`docs/kontrak-api-layanan-ai.md`](docs/kontrak-api-layanan-ai.md), https://src-alfiamart.onrender.com (`/health`, `/docs`), `app/schemas.py`, `app/main.py`, `app/security.py`, `tests/test_contract.py`, `tests/snapshot_openapi_chat.json`, `tests/snapshot_openapi_ringkasan.json`, `backend/src/services/aiClient.js` | Back-end memanggil `POST /v1/chat` dan `GET /v1/summaries` dengan header `X-Internal-Key` dan menunggu paling lama 15 detik; bila layanan AI lambat atau error, back-end menampilkan pesan cadangan. Bentuk request dan response dikunci tes kontrak dan potret skema OpenAPI. Kontrak yang disepakati 24–30 Nov ada di [`docs/kontrak-api-layanan-ai.md`](docs/kontrak-api-layanan-ai.md). Di `/docs` produksi, endpoint chat dan ringkasan butuh `X-Internal-Key` yang tidak dibagikan; `/health` terbuka tanpa kunci |
| **AE-4 (Tambahan).** Pertanyaan produk/harga dijawab sesuai basis pengetahuan dan dapat ditelusuri ke sumbernya; setiap intent pada skenario uji diarahkan ke alur yang benar. | Selesai | `app/rag.py`, `knowledge/faq/`, `knowledge/faq_index.npz`, `training/uji_rag.py`, `training/hasil_rag.md`, [`training/hasil_rag_jalur.md`](training/hasil_rag_jalur.md), `app/chat_flow.py` (`tentukan_jalur`), `training/uji_jalur.py`, `training/hasil_jalur.md`, `tests/test_rag.py`, `tests/test_jalur.py` | 58 tanya-jawab FAQ, embedding `gemini-embedding-2` dan FAISS. Uji 18 Des pada 26 pertanyaan FAQ: potongan benar di urutan 1 23/26, di 3 teratas 26/26; jawaban benar 23, sebagian 2, tidak dijawab 1; 0 dari 6 pertanyaan di luar FAQ dijawab dengan karangan. Lewat chat, 24 dari 26 sampai ke RAG ([`training/hasil_rag_jalur.md`](training/hasil_rag_jalur.md)). Uji jalur 118 kalimat: panduan 43/46, penjualan sehari-hari 21/21, sapaan 15/15, produk 15/15 tanpa perubahan jalur. Di Project Plan, pertanyaan produk diarahkan ke RAG. Di layanan ini RAG dipakai untuk panduan aplikasi, sedangkan pertanyaan produk dan harga dijawab dari data terbaru di database dengan SKU di `sources`, jadi tetap dapat ditelusuri ke sumbernya. Alur keluhan ke owner tidak ada (lihat AE-1) |
| **AE-5 (Tambahan).** Gaya bahasa konsisten; minimal 10 pertanyaan di luar konteks ditolak dengan sopan dan hasil uji dicatat di README; pengaruh teknik dan metrik uji (mis. F1-score) tercantum di README; model sentimen tampil di aplikasi web atau dasbor DS. | Sebagian | Prompt: `app/rag.py` (`ATURAN_RAG`, `CONTOH_RAG`), `app/ringkasan.py` (`ATURAN_RINGKASAN`), `app/jawab_penjualan.py` (`ATURAN_CHAT_PENJUALAN`, `TUGAS`). Luar konteks: `training/uji_luar_konteks.py`, `training/hasil_luar_konteks.md`, `app/domain_guard.py`, `training/evaluasi_pengaman.py`. Metrik: `training/hasil_training.md`, `training/hasil_rag.md`, `training/hasil_jalur.md`, `training/hasil_keandalan_llm.md` | Prompt terstruktur (aturan tetap, data terpisah, contoh few-shot untuk RAG) dan metrik uji: selesai. Luar konteks: dari 15 pertanyaan, 8 ditolak dengan sopan, 5 dijawab dengan pertanyaan klarifikasi, dan 2 salah dijawab sebagai urusan toko (uji 18 Des), jadi target minimal 10 ditolak belum tercapai. Keseimbangan kelas: 260 kalimat per intent; per intent, data latih 203–213 dan data uji 47–57 ([`training/README.md`](training/README.md#sumber-data-dan-library)). Pengaruh tuning pada macro-F1 test TF-IDF + Logistic Regression: dataset 4 Des 0,810 (bawaan) menjadi 0,824 (C=10, n-gram huruf 2–4); dataset 12 Des 0,852 (C=1, huruf 2–5) menjadi 0,859 (`training/hasil_training.md`). Model sentimen: tidak dikerjakan |
| **AE-6 (Tambahan).** Dokumentasi API dapat dicoba langsung; pesan jelas saat error atau kuota habis; chatbot dapat dipakai lewat Telegram atau WhatsApp. | Sebagian | `/docs` (`app/main.py`), `app/errors.py`, `app/llm_client.py`, `app/data_client.py`, `app/request_context.py`, `training/uji_keandalan_llm.py`, `training/hasil_keandalan_llm.md`, `tests/test_llm_client.py`, `tests/test_llm_ulang.py`, `tests/test_llm_hedging.py`, `tests/test_klien_data.py` | Swagger, format error seragam (400, 401, 503, 500), masalah LLM atau data dijawab `fallback: true`, batas waktu berlapis (data 5 detik, LLM 8 detik, back-end 15 detik), percobaan kedua untuk error server dan kuota, dan hedging ke model cadangan: selesai. Di `/docs` produksi, endpoint chat dan ringkasan butuh `X-Internal-Key` yang tidak dibagikan; untuk mencobanya, pakai chatbot di website atau jalankan di laptop ([Menjalankan dan menguji di laptop](#menjalankan-dan-menguji-di-laptop)). `/health` terbuka tanpa kunci. Telegram dan WhatsApp: tidak dikerjakan. Integrasi Telegram dihapus atas keputusan tim 5 Des 2026: chatbot sudah tersedia di halaman chat website, jadi kanal chat eksternal tidak menambah fungsi baru. Satu-satunya pembeda, notifikasi ke owner, dinilai dampaknya kecil. Alasan yang sama berlaku untuk WhatsApp. Kanal hanya web, dan nilai `telegram` di field `channel` tetap diterima demi kontrak. SLM/LLM lokal: tidak dikerjakan (di plan bersyarat 'bila memungkinkan') |

Yang berstatus sebagian atau tidak dikerjakan:
- AE-5: target minimal 10 pertanyaan di luar konteks ditolak belum tercapai (8 dari 15 ditolak, 5 dijawab dengan
  pertanyaan klarifikasi, 2 salah).
- AE-5: model sentimen tidak dikerjakan.
- AE-6: integrasi Telegram dan WhatsApp tidak dikerjakan. Integrasi Telegram dihapus atas keputusan tim 5 Des 2026;
  alasannya di tabel.
- AE-6: SLM/LLM lokal tidak dikerjakan (di plan bersyarat 'bila memungkinkan').
- AE-6: di `/docs` produksi, endpoint chat dan ringkasan hanya bisa dicoba dengan `X-Internal-Key`, yang tidak
  dibagikan.
- Perubahan cakupan AE-4: pertanyaan produk dan harga dijawab dari data database dengan SKU di `sources`, bukan dari
  RAG; RAG dipakai untuk panduan aplikasi.
- Perubahan cakupan AE-1: intent `keluhan` dan alur "keluhan diteruskan ke owner" diganti `analisis_bisnis` dan
  `tanya_panduan`, karena bot hanya dipakai owner.

## Sumber data, model, dan library

Data sintetis, buatan AI, dan simulasi ditandai tebal di kolom Jenis. Versi library sama dengan `requirements.txt` dan
`requirements-dev.txt`.

| Item | Jenis | Sumber atau pembuat | Dipakai untuk | Keterangan |
|---|---|---|---|---|
| Dataset intent (`data-science/intent/intent_dataset.csv`) | Data **sintetis** | Tim Data Science (Fadhillah), generator `build_intent_dataset.py` (seed 42) | Melatih dan menguji model intent | 1.560 kalimat, 260 per intent, dari 357 pola tulisan tangan yang diisi slot dan diberi augmentasi ringan; dibagi train/test per kelompok pola. Bukan percakapan asli, jadi hasilnya belum tentu sama dengan pesan owner sungguhan |
| Challenge set (`data-science/intent/challenge_set.csv`) | Data **buatan AI** | Ditulis asisten AI (`claude`) yang ikut menyusun template | Menguji model pada kalimat di luar template | 60 kalimat, 10 per intent. Uji ketahanan, bukan uji independen |
| Basis FAQ (`knowledge/faq/*.md`) | Dokumen | Tim AE (Septian, Rafiq), disusun dari kode dan README aplikasi; pemeriksa per file di [`knowledge/faq/README.md`](knowledge/faq/README.md) | RAG untuk `tanya_panduan`; index `knowledge/faq_index.npz` dibuat `training/bangun_index_faq.py` | 58 tanya-jawab, mengikuti `origin/main` commit `8c6ee3b` (18 Des 2026) |
| Data produk, harga, dan transaksi (`/export/products`, `/export/transactions`, `/export/price-history`) | Data database aplikasi | Back-end Express dan database, dikelola tim FS dan DS | Jawaban chat dan ringkasan di produksi | Diambil setiap ada permintaan dan tidak disimpan layanan AI. Di produksi isinya data demo (baris berikut) ditambah transaksi uji tim |
| Data demo (`data-science/data/demo/`) | Data **simulasi** | Tim Data Science (Fadhillah), program `buat_data_demo.py` (seed tetap) | Transaksi demo di database, dan kunci jawaban [`training/hasil_uji_produksi.md`](training/hasil_uji_produksi.md) | 28 produk, 13.019 baris item, 1 Okt–21 Des 2026. Nama dan satuan produk mengikuti laporan stok asli toko; harga, stok, dan jumlah terjual simulasi. Bukan penjualan asli, jadi tidak dipakai untuk menarik kesimpulan bisnis |
| Data contoh (`PRODUK_CONTOH`, `RIWAYAT_CONTOH` di `app/data_client.py`; `sample_reply_penjualan`, `build_summary` di `app/stub.py`) | Data **contoh buatan** | Tim AE | Menjalankan layanan di laptop tanpa back-end (`USE_SAMPLE_DATA=true`) dan tes otomatis | Angka karangan. Tidak dipakai di produksi (`USE_SAMPLE_DATA=false`) |
| `model/intent_model.joblib` | Model, dilatih tim | Tim AE (Rafiq), `training/train_intent.py` dengan scikit-learn | Menebak intent pesan owner | TF-IDF + Logistic Regression, dilatih dengan dataset 12 Des. Hasil di [`training/hasil_training.md`](training/hasil_training.md) |
| `gemini-3.5-flash-lite` | LLM, layanan luar | Google, lewat Gemini API | Menulis kalimat ringkasan, jawaban chat penjualan, dan jawaban RAG | Model utama (`LLM_MODEL`). Hanya menerima angka agregat atau pertanyaan panduan; angka di jawabannya diperiksa penjaga |
| `gemini-3.1-flash-lite` | LLM, layanan luar | Google, lewat Gemini API | Percobaan kedua dan hedging | Model cadangan di produksi (`LLM_MODEL_CADANGAN`) |
| `gemini-embedding-2` | Model embedding, layanan luar | Google, lewat Gemini API | Vektor FAQ dan pertanyaan panduan untuk RAG | 768 dimensi (`EMBEDDING_DIM`) |
| `paraphrase-multilingual-MiniLM-L12-v2`, `intfloat/multilingual-e5-small`, `intfloat/multilingual-e5-base` | Model embedding pembanding | Model terbuka, diuji tim DS di `data-science/intent/evaluasi_dataset_intent.ipynb` | Perbandingan model intent | Hanya pembanding, tidak dipasang. Alasannya di [`training/README.md`](training/README.md#alasan-saya-memilih-tf-idf--logistic-regression-untuk-di-deploy) |
| `fastapi==0.165.0` | Library | [PyPI](https://pypi.org/project/fastapi/) | Kerangka API, validasi request, dan `/docs` | |
| `uvicorn[standard]==0.54.0` | Library | [PyPI](https://pypi.org/project/uvicorn/) | Server yang menjalankan aplikasi | |
| `python-dotenv==1.2.4` | Library | [PyPI](https://pypi.org/project/python-dotenv/) | Membaca `.env` | |
| `google-genai==3.7.0` | Library | [PyPI](https://pypi.org/project/google-genai/) | Klien Gemini API (`app/llm_client.py`) | |
| `pydantic==2.14.4` | Library | [PyPI](https://pypi.org/project/pydantic/) | Bentuk request dan response (`app/schemas.py`) | Dependensi FastAPI, ikut dikunci |
| `starlette==1.10.0` | Library | [PyPI](https://pypi.org/project/starlette/) | Penanganan error dan lifespan | Dependensi FastAPI, ikut dikunci |
| `scikit-learn==1.9.1` | Library | [PyPI](https://pypi.org/project/scikit-learn/) | TF-IDF, Logistic Regression, Linear SVM, GridSearchCV | Versi saat training dan saat layanan berjalan harus sama |
| `numpy==2.5.5` | Library | [PyPI](https://pypi.org/project/numpy/) | Vektor embedding, dan pencarian FAQ bila FAISS tidak terpasang | |
| `scipy==1.18.1` | Library | [PyPI](https://pypi.org/project/scipy/) | Matriks TF-IDF | Dependensi scikit-learn, ikut dikunci |
| `joblib==1.6.0` | Library | [PyPI](https://pypi.org/project/joblib/) | Menyimpan dan memuat model intent | |
| `httpx==0.28.1` | Library | [PyPI](https://pypi.org/project/httpx/) | Klien HTTP ke `/export/*` | `requirements-dev.txt` juga mencantumkan `httpx>=0.27` untuk tes |
| `faiss-cpu==1.12.0` | Library | [PyPI](https://pypi.org/project/faiss-cpu/) | Pencarian vektor FAQ | Opsional; tanpa FAISS, pencarian memakai numpy |
| `pytest>=8` | Library (tes) | [PyPI](https://pypi.org/project/pytest/) | Tes otomatis | Hanya di `requirements-dev.txt` |
| Gemini API | Layanan luar | Google AI Studio, [dokumentasi](https://ai.google.dev/gemini-api/docs) | LLM dan embedding | Kuota gratis. Kuota habis dijawab template dengan `fallback: true` |
| Render | Hosting | [render.com](https://render.com) | Menjalankan layanan AI produksi | Paket gratis: layanan tidur saat lama tidak dipakai, jadi permintaan pertama bisa lambat |
| GitHub | Repositori | [github.com](https://github.com) | Kode dan pull request tim | |

## Menjalankan dan menguji di laptop

Butuh Python 3.11 atau lebih baru. Jalankan dari folder `ai-service`:

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows (PowerShell)
# source .venv/bin/activate     # Mac/Linux
python -m pip install -r requirements-dev.txt
copy .env.example .env          # Windows; Mac/Linux: cp .env.example .env
python -m uvicorn app.main:app --reload --port 8000
```

- Isi `INTERNAL_API_KEY` di `.env` dengan nilai acak (`python -c "import secrets; print(secrets.token_urlsafe(32))"`);
  layanan menolak menyala bila nilainya kosong atau masih teks contoh. Variabel lain dijelaskan di
  [Variabel lingkungan](#variabel-lingkungan).
- Di Windows 11, selalu jalankan lewat `python -m`, karena Smart App Control bisa memblokir `pip.exe`, `pytest.exe`, dan
  `uvicorn.exe`.
- `uvicorn --reload` tidak membaca ulang `.env`. Restart server setelah `.env` berubah.
- Bila back-end Express tidak ikut dijalankan, isi `USE_SAMPLE_DATA=true` supaya chatbot memakai data contoh. Tanpa itu,
  pertanyaan yang butuh data dijawab "Data belum bisa diambil" (lihat [Sumber data](#sumber-data)).
- Cek hidup: http://localhost:8000/health (`llm: aktif` berarti kunci Gemini terpasang, `model_intent: loaded` berarti
  model intent dimuat).
- Swagger: http://localhost:8000/docs. Klik endpoint, lalu "Try it out", dan isi kolom `x-internal-key` dengan nilai
  `INTERNAL_API_KEY` di `.env`.

### Tes otomatis

```bash
python -m pytest
```

Ada 728 tes (19 Des 2026), selesai dalam sekitar 30 detik. Tes memakai LLM, embedding, dan back-end tiruan, jadi
**tidak pernah memanggil Gemini atau back-end asli** dan tidak memakai kuota.

### Skrip di `training/`

Skrip yang memanggil Gemini butuh `LLM_API_KEY` di `.env` dan memakai kuota harian serta kuota per menit.

| Perintah | Isi | Panggilan Gemini | Hasil |
|---|---|---|---|
| `python training/train_intent.py --tuning` | Melatih dan membandingkan 2 model intent (sekitar 1–3 menit; tanpa `--tuning` beberapa detik) | 0 | `model/intent_model.joblib`, `training/hasil_training.md` |
| `python training/evaluasi_entitas.py` | Ketepatan pengambil entitas pada 1.560 kalimat dataset | 0 | layar |
| `python training/evaluasi_pengaman.py` | Kalimat urusan toko yang ikut tertolak pengaman topik | 0 | layar |
| `python training/uji_luar_konteks.py` | 15 pertanyaan di luar urusan toko lewat alur chat (data contoh, LLM dimatikan skrip) | 0 | `training/hasil_luar_konteks.md` |
| `python training/uji_jalur.py` | Jalur chat 118 kalimat lewat `tentukan_jalur` | 0 | `training/hasil_jalur.md` |
| `RAG_ENABLED=true python training/uji_jalur.py --jawab --hanya 73 --jeda 4` | Jawaban sungguhan untuk kalimat bernomor yang sampai ke RAG (paling banyak 8) | per kalimat 1 embedding dan paling banyak 1 panggilan LLM | bagian "Jawaban sungguhan" di `training/hasil_jalur.md` |
| `python training/bangun_index_faq.py --jeda 4` | Membuat index FAQ; wajib setiap isi `knowledge/faq/*.md` berubah | 1 embedding per potongan FAQ (58) | `knowledge/faq_index.npz` |
| `python training/uji_rag.py --jeda 4` | Ketepatan pencarian FAQ, jalur chat, dan pilihan ambang pada 32 pertanyaan | 32 embedding | `training/hasil_rag.md` (ditimpa) |
| `python training/uji_rag.py --jawab --jeda 4` | Sama, ditambah jawaban Gemini dan waktu jawab | sampai 64 tambahan: 32 embedding dan sampai 32 panggilan LLM | `training/hasil_rag.md` (ditimpa) |
| `python training/uji_keandalan_llm.py` | Persen panggilan Gemini yang berhasil dan waktunya | n panggilan per model (bawaan 20); `--banding` 2n | ditambahkan ke `training/hasil_keandalan_llm.md` |

- `--jeda` adalah jeda antarpanggilan dalam detik. Bawaannya: `bangun_index_faq.py` 2, `uji_rag.py` 1,
  `uji_keandalan_llm.py` 1, dan `uji_jalur.py --jawab` 4. Tim memakai `--jeda 4` untuk skrip yang memanggil Gemini,
  karena pada pengukuran 18 Des batas per menit model utama sudah tersentuh pada sekitar 20 permintaan per menit.
- Satu panggilan LLM bisa menjadi dua permintaan Gemini bila `LLM_MODEL_CADANGAN` diisi (percobaan kedua atau
  hedging; lihat [LLM: percobaan kedua](#llm-percobaan-kedua)).
- `uji_rag.py` menimpa seluruh `training/hasil_rag.md`, termasuk penilaian jawaban yang ditulis tangan. Bila uji hanya
  untuk memeriksa, kembalikan file-nya dengan `git checkout -- training/hasil_rag.md`.
- Perintah `RAG_ENABLED=true ...` memakai sintaks Git Bash. Di PowerShell: `$env:RAG_ENABLED="true"`, lalu jalankan
  perintahnya.

Penjelasan model intent, hasil evaluasi, RAG, dan cara melatih ulang ada di [`training/README.md`](training/README.md).

## Variabel lingkungan

Semua variabel dibaca `app/config.py`; contoh dan komentarnya ada di `.env.example`. Kolom Produksi adalah pengaturan
di Render per 19 Des 2026. Nilai kunci tidak pernah ditulis di repo, dan `.env` tidak boleh di-commit.

| Variabel | Fungsi | Bawaan | Produksi |
|---|---|---|---|
| `INTERNAL_API_KEY` | Kunci rahasia antara back-end dan layanan AI (header `X-Internal-Key`; di back-end bernama `AI_INTERNAL_KEY`). Kosong atau masih teks contoh = layanan menolak menyala | wajib diisi | diisi (rahasia) |
| `STUB_SCENARIOS` | `true` = header `X-Stub-Scenario` aktif untuk menguji gangguan (lihat [Menguji gangguan](#menguji-gangguan-untuk-express)) | `false` | `false` |
| `LLM_API_KEY` | Kunci Gemini. Kosong = LLM nonaktif: teks memakai template dan RAG tidak bisa menyala | kosong | diisi (rahasia) |
| `LLM_MODEL` | Model Gemini untuk percobaan pertama | `gemini-3.5-flash-lite` | `gemini-3.5-flash-lite` |
| `LLM_THINKING` | Tingkat thinking; kosongkan bila model menolaknya | `minimal` | `minimal` |
| `LLM_TIMEOUT_SECONDS` | Batas total satu panggilan LLM dalam detik, termasuk percobaan kedua | `8` | `8` |
| `LLM_MODEL_CADANGAN` | Model percobaan kedua. Kosong atau sama dengan `LLM_MODEL` = percobaan kedua hanya untuk error server, ke `LLM_MODEL` lagi; 429 tidak diulang dan hedging mati | kosong | `gemini-3.1-flash-lite` |
| `LLM_HEDGE_SECONDS` | Detik sebelum percobaan kedua dikirim bersamaan (hedging), hanya bila `LLM_MODEL_CADANGAN` diisi dan berbeda dari `LLM_MODEL`. `0` = mati; selain 0 harus lebih kecil dari `LLM_TIMEOUT_SECONDS` | `3.5` | `3.5` |
| `INTENT_MODEL_PATH` | Lokasi file model intent, relatif ke folder `ai-service`. Kosong atau file tidak ada = aturan kata kunci | `model/intent_model.joblib` | `model/intent_model.joblib` |
| `INTENT_THRESHOLD` | Ambang keyakinan 0 sampai 1; di bawahnya bot bertanya balik, kecuali aturan cara, aturan penjualan sehari-hari, dan jaring pengaman RAG (lihat [Keputusan jalur chat](#keputusan-jalur-chat)) | `0.6` | `0.6` |
| `BACKEND_URL` | Alamat API back-end untuk `/export/*`, misalnya `http://localhost:3000/api/v1` | kosong | diisi (alamat API back-end produksi) |
| `SERVICE_API_KEY` | Header `X-Service-Key` ke back-end, sama dengan `SERVICE_API_KEY` di back-end. Kosong = sama dengan `BACKEND_URL` kosong | kosong | diisi (rahasia) |
| `USE_SAMPLE_DATA` | `true` = data contoh bila `BACKEND_URL` atau `SERVICE_API_KEY` kosong; `false` = jawaban "data belum bisa diambil". Hanya `true` di laptop tanpa back-end | `false` | `false` |
| `DATA_TIMEOUT_SECONDS` | Batas total ambil data dari back-end dalam satu permintaan, termasuk satu kali ulang | `5` | `5` |
| `FAQ_URL` | Tautan halaman FAQ yang dikirim bot saat RAG mati, skor rendah, atau gagal. Kosong = bot meminta owner menanyakan tautannya ke tim pengembang | kosong | diisi (tautan halaman FAQ) |
| `RAG_ENABLED` | `true` = `tanya_panduan` dijawab RAG FAQ. Butuh `LLM_API_KEY` dan `knowledge/faq_index.npz` yang cocok dengan isi FAQ | `false` | `true` |
| `EMBEDDING_MODEL` | Model embedding; harus sama dengan model saat index dibuat | `gemini-embedding-2` | `gemini-embedding-2` |
| `EMBEDDING_DIM` | Panjang vektor embedding; harus sama dengan index | `768` | `768` |
| `RAG_MIN_SCORE` | Skor kemiripan minimum 0 sampai 1; di bawahnya bot membalas tautan FAQ | `0.7` | `0.7` |
| `RAG_TEMPLATE_MIN_SCORE` | Bila Gemini gagal atau jawabannya ditolak penjaga, isi potongan FAQ teratas dikirim apa adanya (`fallback: true`) hanya bila skornya minimal nilai ini; di bawahnya bot membalas tautan FAQ. Nilai di bawah `RAG_MIN_SCORE` dianggap sama dengan `RAG_MIN_SCORE` | `0.75` | `0.75` |

## Keterbatasan

**Model intent dan jalur chat**
- Dataset dan challenge set **sintetis** (challenge set ditulis dengan bantuan AI). Performa pada owner sungguhan
  kemungkinan lebih rendah.
- Model hanya membaca pesan terakhir, tidak membaca riwayat percakapan. Pesan lanjutan seperti "kalau minggu lalu?" bisa
  salah ditebak.
- Pengaman topik adalah aturan kata, bukan pemahaman makna. "Berapa harga rumah di Bekasi sekarang?" ditebak
  `tanya_produk` (bot menjawab produknya belum ada).
- Aturan penjualan sehari-hari tidak bisa membedakan barang toko dari barang lain. "Penjualan tiket konser kemarin laku
  berapa?" dijawab dengan angka penjualan toko kemarin.
- Pengecualian saran bisnis di aturan cara adalah aturan kata. Pertanyaan cara memakai aplikasi yang kebetulan memuat
  biar, supaya, atau agar bersama kata hasil penjualan ("caranya agar transaksi di kasir tidak gagal") kembali
  mengikuti tebakan model.
- Pertanyaan panduan tanpa kata cara yang menyebut produk atau harga masih ditebak intent lain: "produk stoknya habis
  kok nggak bisa dijual" (`tanya_produk`) dan "harga yang salah tadi bisa dibalikin ke semula?" (`ubah_harga`).
  "kalau uang pembeli kurang gimana?" tidak memuat kata aplikasi, jadi tetap bertanya balik.
- Jaring pengaman RAG mengirim pesan yang membuat model ragu ke Gemini (embedding, lalu jawaban bila skornya minimal
  `RAG_MIN_SCORE`) bila pesan itu memuat kata aplikasi, walaupun model tidak menebak `tanya_panduan`. Pesan dengan kata
  hasil penjualan tidak ikut dikirim.

**Data penjualan**
- Penjualan per produk belum dijawab spesifik: "berapa gula terjual kemarin?" dijawab dengan ringkasan penjualan
  kemarin. Produk hanya disebut bila termasuk produk terlaris atau perubahan jumlah terjual terbesar.
- Prediksi belum ada. Yang diberikan adalah gambaran tren dari periode terakhir.
- Data diambil per item transaksi lewat export, jadi periode panjang dengan data yang banyak (misalnya `bulan_ini` di
  toko yang ramai) bisa melewati batas 5 detik dan dijawab "Ringkasan belum tersedia" atau "Data belum bisa diambil".

**RAG FAQ**
- Pertanyaan uji RAG ditulis sendiri setelah FAQ disusun, jadi hasilnya kemungkinan sedikit optimis.
- Jawaban Gemini dibatasi paling banyak 4 kalimat. Jawaban "lupa password akun gimana?" benar tetapi kurang lengkap
  (`training/hasil_jalur.md`).
- Waktu jawab bergantung pada Gemini. Bila melewati batas 8 detik, bot memakai isi potongan FAQ teratas bila skornya
  minimal `RAG_TEMPLATE_MIN_SCORE`, selain itu tautan FAQ.
- Satu pertanyaan memakai 1 kuota embedding dan 1 kuota LLM, yang dipakai bersama ringkasan dan jawaban penjualan.
- Kualitas jawaban bergantung pada isi FAQ. Fitur baru di aplikasi harus ditambahkan ke FAQ, lalu index dibuat ulang.
- FAQ disusun dari `origin/main` commit `8c6ee3b` (18 Des 2026). Perubahan sesudahnya belum masuk FAQ. Misalnya,
  sejak commit `f67d0ac` (19 Des 2026) impor CSV juga membaca kolom stok per cabang (`stock_alfiamart1` dan
  `stock_alfiamart2`, atau "stok alfiamart 1" dan "stok alfiamart 2"), jadi jawaban RAG tentang impor CSV tidak
  menyebut kolom stok.

---

## Rincian teknis (untuk pengembang)

Bagian di bawah ini menjelaskan cara kerja layanan untuk pengembang: [Struktur](#struktur), [Endpoint](#endpoint),
[Keputusan jalur chat](#keputusan-jalur-chat), [Jawaban chat per intent](#jawaban-chat-per-intent),
[Sumber data](#sumber-data), [Ringkasan dari data asli](#ringkasan-dari-data-asli),
[Chat penjualan dari data asli](#chat-penjualan-dari-data-asli), [LLM: percobaan kedua](#llm-percobaan-kedua),
[LLM: diagnosis dan pemanasan](#llm-diagnosis-dan-pemanasan), [Menguji gangguan](#menguji-gangguan-untuk-express),
[Aturan](#aturan), dan [Masih perlu disepakati](#masih-perlu-disepakati).

## Struktur

| File | Isi | Materi |
|---|---|---|
| `app/main.py` | Membuat aplikasi, mendaftarkan endpoint, `/health`, aturan global di Swagger | Sesi 1, 5 |
| `app/schemas.py` | **Kontrak dalam bentuk kode**: semua bentuk request dan response | Sesi 2a, 2b, 3 |
| `app/errors.py` | Format error amplop, termasuk mengganti 422 bawaan FastAPI menjadi 400 | Sesi 2c |
| `app/security.py` | Pemeriksaan `X-Internal-Key` | Sesi 5 |
| `app/periods.py` | Nama periode (`kemarin`, `minggu_lalu`, ...) menjadi rentang waktu WIB, dan periode pembanding | Sesi 3 |
| `app/chat_flow.py` | Alur `/v1/chat`: `tentukan_jalur` (sapaan, aturan cara, aturan penjualan, jaring pengaman RAG, intent model), ambil data, susun jawaban per intent (lihat [Keputusan jalur chat](#keputusan-jalur-chat)) | AE-1 |
| `app/data_client.py` | Data produk, riwayat harga, dan item transaksi dari Express (`/export/*`), data contoh, atau "data tidak tersedia" (lihat [Sumber data](#sumber-data)) | – |
| `app/fakta.py` | Mesin fakta: angka ringkasan penjualan dan perubahan harga dihitung dari data asli (lihat [Ringkasan dari data asli](#ringkasan-dari-data-asli)), juga perbandingan dua periode untuk chat | – |
| `app/jawab_penjualan.py` | Jawaban chat `cek_penjualan` dan `analisis_bisnis` dari data asli (lihat [Chat penjualan dari data asli](#chat-penjualan-dari-data-asli)) | – |
| `app/request_context.py` | Jejak log (`trace`) dan anggaran waktu ambil data untuk satu permintaan | – |
| `app/product_match.py` | Mencocokkan tulisan owner ("gula") dengan nama produk ("Gula pasir 1 kg") | AE-1 |
| `app/stub.py` | `classify` (model intent, atau aturan kata kunci bila file model tidak ada), jawaban contoh penjualan dan angka ringkasan contoh untuk data contoh, dan skenario uji gangguan | – |
| `app/routers/chat.py` | `POST /v1/chat` | Sesi 2 |
| `app/routers/summaries.py` | `GET /v1/summaries` | Sesi 3 |
| `app/config.py` | Membaca `.env`. Layanan menolak jalan kalau `INTERNAL_API_KEY` kosong atau masih teks contoh; `STUB_SCENARIOS` mati bila tidak diisi | Sesi 5 |
| `app/llm_client.py` | **Satu-satunya pintu ke Gemini.** Batas 8 detik dengan `asyncio.wait_for` untuk semua percobaan bersama-sama, paling banyak dua percobaan (lihat [LLM: percobaan kedua](#llm-percobaan-kedua)), tidak pernah melempar error | Eksperimen Gemini |
| `app/guard.py` | Penjaga output LLM: buang markdown, potong panjang, cek angka asing dan angka wajib | Eksperimen Gemini |
| `app/ringkasan.py` | Fakta dari kode menjadi teks LLM; template bila LLM gagal atau ditolak penjaga | Sesi 3 |
| `app/intent_model.py` | Memuat model intent dari `model/intent_model.joblib`; tanpa file, aturan kata kunci di `stub.py` dipakai | AE-1 |
| `app/entities.py` | Pengambil entitas: harga, periode, cabang (dipakai di `chat_flow.py`), dan `ada_nominal_harga` untuk aturan cara | AE-1 |
| `app/rag.py` | RAG FAQ untuk `tanya_panduan`: cari potongan `knowledge/faq/*.md` yang paling mirip, lalu LLM menulis jawaban lewat penjaga. Nonaktif bawaan (`RAG_ENABLED=false`), menyala di produksi | AE-4 |
| `app/domain_guard.py` | Pengaman topik sesudah model intent: pesan tanpa kata khas intentnya ditolak sebagai di luar konteks. Juga daftar kata untuk keputusan jalur (sapaan, penanda cara, kata hasil penjualan, perbandingan, cara, harga) | AE-5 |
| `docs/` | [`kontrak-api-layanan-ai.md`](docs/kontrak-api-layanan-ai.md): kontrak API antara back-end Express dan layanan AI, disepakati 24–30 Nov 2026 | AE-3 |
| `knowledge/` | `faq/*.md` (58 tanya-jawab FAQ, halaman untuk owner di `faq/README.md`) dan `faq_index.npz` (index embedding, dibuat `training/bangun_index_faq.py`) | AE-4 |
| `model/` | `intent_model.joblib`, model intent yang dimuat saat layanan menyala | AE-1 |
| `training/` | Skrip training dan uji, laporan hasil (`hasil_*.md`), dan README model intent (lihat [Skrip di `training/`](#skrip-di-training)) | AE-1, AE-4, AE-5 |
| `tests/` | Tes kontrak, periode, pengaturan, klien LLM, ringkasan, jawaban chat penjualan, model intent, entitas, pencocokan produk, pengaman topik, RAG, keputusan jalur, dan alur chat | Semua |
| `eksperimen/` | Latihan Gemini langkah 1-3; memanggil Gemini langsung dan bukan bagian layanan | – |

## Endpoint

| Endpoint | Kunci | Keterangan |
|---|---|---|
| `GET /health` | Tidak | `status`, `model_intent` (`loaded` atau `stub`), dan `llm` (`aktif` atau `nonaktif`). Untuk Render dan pengecekan sebelum demo |
| `POST /v1/chat` | `X-Internal-Key` | Satu pintu untuk semua pesan owner |
| `GET /v1/summaries?type=sales\|price_changes&period=kemarin` | `X-Internal-Key` | Kartu ringkasan di dasbor |

Intent ditebak model intent (`model/intent_model.joblib`). Aturan kata kunci di `app/stub.py` hanya dipakai bila file
model tidak ada, dan di tes kontrak. Contoh hasil dengan model 13 Des (dihitung `tentukan_jalur` di laptop):

| Contoh pesan | Intent | Yang muncul |
|---|---|---|
| "harga beras berapa?" | `tanya_produk` | `sources` produk |
| "naikin harga gula jadi 18rb" | `ubah_harga` | `action: price_proposal` |
| "batalin perubahan harga telur" | `ubah_harga` | `action: price_revert` |
| "omzet kemarin berapa?" | `cek_penjualan` | – |
| "kenapa omzet minggu ini turun?" | `analisis_bisnis` | – |
| "cara impor CSV gimana?" | `tanya_panduan` | `sources` panduan (potongan FAQ bila RAG aktif) |
| "bikinin pantun" | `di_luar_konteks` | Penolakan sopan |

## Keputusan jalur chat

Semua keputusan jalur ada di satu fungsi, `tentukan_jalur` (`app/chat_flow.py`), tanpa memanggil API. Fungsi yang sama
dipakai `training/uji_jalur.py` dan `training/uji_rag.py`, jadi angka uji selalu sama dengan perilaku layanan. Urutannya:

| Urutan | Syarat | Jalur | `intent`, `confidence` di respons |
|---|---|---|---|
| a | Pesan paling banyak 4 kata yang HANYA berisi sapaan ("halo", "pagi kak", "permisi", "tes") atau terima kasih ("makasih", "terima kasih ya"), boleh ditambah panggilan seperti bot, kak, min, pak, bu | Balasan tetap, tanpa model dan tanpa API | `tanya_panduan`, 0,9 |
| cara | Pesan memuat penanda cara sebagai kata utuh (cara, caranya, langkah; "secara" tidak), lolos pengaman topik untuk `tanya_panduan`, TIDAK memuat nominal harga (termasuk nominal yang tidak dikenali seperti "Rp18,500"), dan bukan permintaan saran bisnis (biar, supaya, atau agar bersama kata hasil penjualan, misalnya "Gimana caranya biar omzet cabang satu naik?"); DAN tebakan model `cek_penjualan`, `analisis_bisnis`, `tanya_produk`, atau `ubah_harga` (yakin atau ragu), `tanya_panduan` yang ragu, atau `di_luar_konteks` bila pesan memuat kata harga | `tanya_panduan` (RAG FAQ, atau tautan FAQ bila RAG mati, skor rendah, atau gagal) | `tanya_panduan`, 0,9 |
| b | Model ragu, pengaman topik menolak, atau tebakan `di_luar_konteks`/`tanya_produk`; DAN ada kata hasil penjualan (omzet, omset, penjualan, jualan, laku, laris, terlaris, rame, ramai, sepi, pendapatan, pemasukan, transaksi, untung, dapet; "dapat" tidak) serta periode yang dikenali (`extract_entities`); TANPA kata harga, perintah ubah harga, atau kata cara (cara, langkah, tombol, menu, fitur, batal, hapus, edit, cetak, ekspor, download) | `analisis_bisnis` bila ada kata perbandingan (naik, turun, dibanding, lebih, kenapa), selain itu `cek_penjualan` | intent aturan, 0,9 |
| d | Model ragu (di bawah `INTENT_THRESHOLD`), pesan lolos pengaman topik untuk `tanya_panduan`, dan TIDAK memuat kata hasil penjualan | Jaring pengaman RAG dengan ambang biasa (`RAG_MIN_SCORE`). Status `rag` atau `template`: jawaban FAQ. Selain itu (`rendah`, `tidak_ada`, `llm_gagal`, `embedding_gagal`, RAG mati): bertanya balik | `tanya_panduan` bila dijawab, selain itu tebakan model; confidence model |
| – | Model ragu, selain di atas | Bertanya balik | tebakan dan confidence model |
| – | Model yakin, pengaman topik menolak | Penolakan sopan | `di_luar_konteks`, confidence model |
| – | Selain itu | Jawaban per intent (tabel di bawah) | tebakan dan confidence model |

- Tebakan yakin `ubah_harga`, `tanya_panduan`, `cek_penjualan`, dan `analisis_bisnis` tidak diubah aturan b.
- Aturan cara tidak bertabrakan dengan aturan b, karena aturan b tidak berlaku untuk pesan dengan kata cara. Tebakan
  `di_luar_konteks` hanya diubah bila ada kata harga ("cara naikin harga telor"): pola "cara ..." dengan kata aplikasi
  umum (akun, password, aplikasi, rekening) juga dipakai pertanyaan di luar konteks, misalnya 20 kalimat
  `di_luar_konteks` di dataset seperti "Cara ganti password wifi rumah".
- Confidence 0,9 untuk jalur aturan (a, cara, dan b) sama dengan aturan kata kunci tanpa model (`app/stub.py`). Jawaban
  FAQ dengan confidence di bawah ambang berarti jawaban jaring pengaman RAG.
- Privasi (R4): pesan dengan kata hasil penjualan tidak pernah dikirim ke Gemini lewat jaring pengaman. Yang dikirim
  hanya pesan yang mirip pertanyaan panduan (lolos pengaman topik `tanya_panduan`). Pesan yang diarahkan aturan cara
  menjadi `tanya_panduan`, jadi ikut dikirim ke Gemini walaupun memuat kata penjualan ("cara lihat transaksi hari ini
  di riwayat"): isinya pertanyaan cara memakai aplikasi, bukan data penjualan.
- Log tanpa isi pesan: `sapaan dibalas tanpa model: sapaan`, `aturan penjualan: tebakan model di_luar_konteks 0.45
  diganti cek_penjualan`, `aturan cara: tebakan model cek_penjualan 0.72 diganti tanya_panduan`, `jaring pengaman
  RAG: tebakan model tanya_panduan 0.44, status rag, dijawab tanya_panduan`.

**Hasil uji 18 Des** (`python training/uji_jalur.py`; hasil di `training/hasil_jalur.md`). Tahap 1 (sapaan, aturan b,
jaring pengaman RAG) diukur pada 112 kalimat. Tahap 2 (aturan cara dan "dapet") diukur pada 118 kalimat: 6 kalimat
baru, yaitu 3 pertanyaan cara, 1 kalimat dengan "secara", dan 2 pertanyaan cara yang menyebut nominal harga. Hasil awal
tahap 2 ada di `training/hasil_jalur_awal.json`.

| Kelompok | Sebelum tahap 1 | Sesudah tahap 1 | Sebelum tahap 2 | Sesudah tahap 2 |
|---|---:|---:|---:|---:|
| Sapaan | 0/15 | 15/15 | 15/15 | 15/15 |
| Penjualan sehari-hari ke `cek_penjualan`/`analisis_bisnis` | 16/20 | 19/20 | 20/21 | 21/21 |
| Panduan yang sampai ke RAG | 27/43 | 38/43 | 38/46 | 43/46 |
| Di luar konteks yang dijawab sebagai urusan toko | 1/21 | 2/21 | 2/21 | 2/21 |
| Produk dan ubah harga yang jalurnya berubah | – | 0/13 | – | 0/15 |

Dengan embedding asli (`training/uji_rag.py`), 24 dari 26 pertanyaan FAQ sampai ke RAG (sebelum tahap 1: 18), 5 di
antaranya lewat jaring pengaman. Tahap 2 tidak mengubah angka ini. Buktinya ada di
[`training/hasil_rag_jalur.md`](training/hasil_rag_jalur.md) (uji ulang 19 Des tanpa `--jawab`). Pada 1.620 kalimat
dataset dan challenge set (`data-science/intent`), jalur sesudah tahap 2 sama persis dengan sebelumnya. Versi pertama
aturan cara sempat mengubah 3 kalimat `analisis_bisnis` seperti "Gimana caranya biar omzet cabang satu naik?" menjadi
panduan; karena itu permintaan saran bisnis (biar, supaya, atau agar bersama kata hasil penjualan) dikecualikan.

Keterbatasan jalur chat ada di [Keterbatasan](#keterbatasan).

## Jawaban chat per intent

| Intent | Data | Jawaban |
|---|---|---|
| `tanya_produk` | `/export/products` | Harga dan stok per cabang. Bila beberapa produk cocok ("gula"), semuanya ditampilkan |
| `ubah_harga` | `/export/products` | `price_proposal` (harga lama dari database, harga baru dari pesan). Bertanya balik bila produk tidak ketemu, lebih dari satu produk cocok, atau harga tidak disebut atau tidak dikenali (koma tanpa rb/ribu/k/jt/juta, misalnya "18,500" atau "Rp18,500"). Bila harga tujuan setelah "jadi" atau "menjadi" tidak dikenali ("dari 17.000 jadi 18,500"), harga lama tidak dipakai. Peringatan bila perubahan lebih dari 50% |
| `ubah_harga` dengan "batal"/"kembalikan" | `/export/price-history` | `price_revert` untuk perubahan **terakhir yang belum dibatalkan**, sama dengan aturan `POST /price-history/{id}/revert` |
| `tanya_panduan` | `knowledge/faq/*.md` | Bila `RAG_ENABLED=true`: jawaban dari potongan FAQ yang paling mirip (RAG, `app/rag.py`). `sources` hanya potongan yang skornya paling banyak 0,03 di bawah skor teratas (maksimal 3); LLM tetap menerima semua potongan di atas `RAG_MIN_SCORE`. Tidak ketemu, nonaktif, atau gagal: tautan `FAQ_URL`. Sapaan dan terima kasih juga ber-intent `tanya_panduan` dengan balasan tetap. Pertanyaan cara yang ditebak intent lain diarahkan ke sini oleh aturan cara |
| `di_luar_konteks` | – | Penolakan sopan |
| `cek_penjualan`, `analisis_bisnis` | `/export/transactions` | Omzet, transaksi, perubahan, per cabang, dan produk terlaris dari data asli; analisis dan prediksi ditambah pembanding dan saran (lihat [Chat penjualan dari data asli](#chat-penjualan-dari-data-asli)). Dengan data contoh: jawaban contoh |

AI tidak pernah mengubah harga: owner menyimpan usulan lewat pratinjau di dasbor.

Bila `tanya_panduan` dijawab RAG tetapi LLM gagal atau ditolak penjaga, isi potongan FAQ teratas dikirim apa adanya
(`fallback: true`), hanya bila skornya minimal `RAG_TEMPLATE_MIN_SCORE`. Bila RAG nonaktif, embedding gagal, tidak ada
potongan yang cukup mirip, atau LLM gagal dengan skor di bawah `RAG_TEMPLATE_MIN_SCORE`, bot membalas penunjuk ke
halaman FAQ (`FAQ_URL`).

## Sumber data

Variabelnya (`BACKEND_URL`, `SERVICE_API_KEY`, `USE_SAMPLE_DATA`, `DATA_TIMEOUT_SECONDS`) ada di
[Variabel lingkungan](#variabel-lingkungan). Sumber data dipilih sekali, saat data pertama kali dibutuhkan, dan dicatat
di log:

| Kondisi | Sumber | Akibat untuk owner |
|---|---|---|
| `BACKEND_URL` dan `SERVICE_API_KEY` terisi | **Backend** (`BackendData`) | Harga, stok, usulan harga, dan angka ringkasan dari data toko. Bila data gagal diambil, ringkasan `facts: null`, `fallback: true` |
| Salah satu kosong, `USE_SAMPLE_DATA=true` | **Data contoh** (`SampleData`) | Harga, stok, penjualan, dan ringkasan memakai angka contoh. Log memberi peringatan |
| Salah satu kosong, `USE_SAMPLE_DATA=false` (bawaan) | **Data tidak tersedia** (`UnavailableData`) | `tanya_produk`, `ubah_harga`, `cek_penjualan`, dan `analisis_bisnis` dijawab "Data belum bisa diambil" (`fallback: true`, tanpa angka); ringkasan `facts: null`, `fallback: true`. Log memberi peringatan |

Aturan pengambilan data dari Express:

- Semua pengambilan data dalam satu permintaan berbagi batas `DATA_TIMEOUT_SECONDS` (5 detik), termasuk percobaan ulang.
- Timeout, status 5xx, atau 429 diulang **satu kali** bila sisa waktu masih minimal 1 detik. Status 4xx lain dan
  balasan yang formatnya salah tidak diulang.
- Daftar produk disimpan sementara selama 10 detik untuk pertanyaan harga dan stok. Usulan ubah harga selalu mengambil
  data segar, jadi harga lama di usulan selalu harga terbaru.
- `/export/transactions` dan `/export/price-history` untuk ringkasan diambil berhalaman (`limit=5000`, halaman 1, 2,
  dan seterusnya) sampai semua baris periode terkumpul. Lebih dari 20 halaman dianggap data tidak tersedia, karena
  fakta tidak boleh dihitung dari data sebagian. Batas `from` dan `to` dikirim dalam WIB dengan milidetik
  (`2026-12-08T23:59:59.999+07:00`) dan inklusif di kedua ujung.

## Ringkasan dari data asli

Berlaku bila sumber datanya backend (`BACKEND_URL` dan `SERVICE_API_KEY` terisi). Angka dihitung kode di
`app/fakta.py`; LLM hanya menulis kalimatnya dan tetap lewat penjaga angka. Bila LLM nonaktif, gagal, atau ditolak
penjaga, teks disusun template dari fakta yang sama (`fallback: true`). Dengan data contoh, ringkasan tetap memakai
angka contoh dari `build_summary()`.

| Kondisi | `facts` | `text` | `fallback` |
|---|---|---|---|
| Data ada, LLM berhasil dan lolos penjaga | angka dari data asli | tulisan LLM | `false` |
| Data ada, LLM nonaktif, gagal, atau ditolak penjaga | angka dari data asli | template, mis. "Kemarin (8 Desember 2026) ada 3 transaksi dengan 19 item terjual, omzet Rp120.000, naik 20,0% dibanding periode sebelumnya. ..." | `true` |
| Tidak ada transaksi atau perubahan harga di periode itu | angka 0 / daftar kosong | "Belum ada transaksi untuk kemarin, 8 Desember 2026." (tanpa LLM) | `false` |
| Data gagal diambil (backend mati, lambat, kunci salah, isi tidak sesuai) | `null` | "Ringkasan belum tersedia karena data belum bisa diambil. ..." (tanpa LLM) | `true` |

**Definisi metrik penjualan** (perlu dikonfirmasi dengan Fadhillah):

- Omzet (`revenue`) = jumlah `subtotal` item dari transaksi yang **tidak dibatalkan**.
- Transaksi (`transactions`) = jumlah `transaction_id` unik. Item terjual (`total_items`) = jumlah `qty`.
- Per cabang (`by_branch`) selalu berisi `alfiamart1` dan `alfiamart2`, bernilai 0 bila cabang itu tidak punya penjualan.
- Produk terlaris (`top_products`): 5 produk teratas menurut `qty`; bila seri, omzet lebih besar dulu, lalu nama. Nama
  diambil dari transaksi terbaru produk itu.
- Persen perubahan omzet (`revenue_change_pct`) dibanding **periode pembanding**, dibulatkan 1 desimal, dan `null` bila
  omzet pembanding 0 atau data pembanding gagal diambil:

| Periode | Pembanding |
|---|---|
| `kemarin` | hari sebelumnya |
| `minggu_lalu`, `bulan_lalu` | minggu atau bulan sebelumnya, utuh |
| `hari_ini` | kemarin sampai jam yang sama |
| `minggu_ini`, `7_hari_terakhir` | rentang yang sama, mundur 7 hari |
| `bulan_ini` | bulan lalu dari tanggal 1 sampai tanggal dan jam yang sama, paling jauh akhir bulan lalu (31 Maret 10.00 dibanding 1 sampai 28/29 Februari) |

**Aturan perubahan harga** (perlu dikonfirmasi dengan Iqbal untuk kartu dasbor): yang dihitung adalah perubahan
**bersih per produk** dalam periode.

- Baris pembuatan produk lewat impor (`old_price` null, `source` `import`) diabaikan, karena seed dan impor CSV membuat
  satu baris seperti itu per produk. Produk yang dibuat manual tetap dihitung sebagai produk baru (`old_price: null`).
- Per produk, harga lama diambil dari perubahan pertama dan harga baru dari perubahan terakhir di periode itu. Produk
  yang harganya kembali sama (misalnya diubah lalu dibatalkan di hari yang sama) tidak dicantumkan.
- `items` urut dari perubahan terbaru, paling banyak 20; `changes_count` = jumlah semua produk yang berubah. Waktu
  ditulis dalam WIB.

Uji produksi 19 Des membandingkan angka kartu dan chat dengan kunci jawaban dari data demo
([`training/hasil_uji_produksi.md`](training/hasil_uji_produksi.md)).

## Chat penjualan dari data asli

Berlaku untuk `cek_penjualan` dan `analisis_bisnis` bila sumber datanya backend. Angka dihitung kode dengan mesin fakta
yang sama dengan kartu ringkasan (`app/fakta.py`); LLM hanya menulis kalimatnya dan tetap lewat penjaga angka
(`app/jawab_penjualan.py`). Dengan data contoh, jawabannya tetap jawaban contoh (`sample_reply_penjualan()`).

**Membaca pesan dilakukan kode, bukan LLM.** Periode dan cabang diambil `extract_entities` (kamus + regex di
`app/entities.py`). Mode ditentukan berurutan:

| Mode | Kapan | Isi jawaban |
|---|---|---|
| prediksi | Periode `besok`, `minggu_depan`, `bulan_depan`, atau pesan memuat kata prediksi, perkiraan, ramalan, proyeksi, estimasi, besok, atau lusa | Kalimat pertama selalu "Prediksi penjualan belum tersedia." (dari kode). Lanjutannya isi analisis untuk periode pengganti, diawali "Sebagai gambaran, ..." |
| analisis | Intent `analisis_bisnis` | Isi biasa, ditambah omzet periode pembanding, perubahan omzet per cabang, sampai 2 produk yang jumlah terjualnya paling naik dan 2 yang paling turun, dan satu saran yang dipilih kode |
| biasa | Intent `cek_penjualan` | Jumlah transaksi, item terjual, omzet, perubahan omzet, omzet per cabang, dan sampai 3 produk terlaris |

- **Periode bawaan** bila pesan tidak menyebut periode: `hari_ini` untuk `cek_penjualan`, `7_hari_terakhir` untuk
  `analisis_bisnis`. Jawaban selalu menyebut periode dan tanggalnya.
- **Prediksi** memakai periode pengganti: `minggu_depan` dan `besok` menjadi `7_hari_terakhir`, `bulan_depan` menjadi
  `bulan_ini`, kata prediksi tanpa periode menjadi `7_hari_terakhir`, dan kata prediksi dengan periode yang sudah ada
  ("perkiraan omzet bulan ini") tetap memakai periode itu.
- **Fokus cabang** ("cabang 2", "toko 1", "alfiamart 2"): baris transaksi di kedua periode disaring ke cabang itu
  sebelum dihitung, jadi omzet, persen perubahan, dan produk hanya untuk cabang itu.
- **Sama dengan kartu:** tanpa fokus cabang, angkanya sama persis dengan `GET /v1/summaries?type=sales` untuk periode
  yang sama, dan template `cek_penjualan` sama dengan teks template kartu ringkasan.
- **Saran** (analisis dan prediksi) dipilih kode dari data: bila ada cabang yang omzetnya turun, saran meminta
  memperhatikan cabang dengan penurunan terbesar; bila tidak, menjaga stok produk terlaris. Saran tidak memuat angka
  baru, dan LLM hanya boleh memakai saran ini.

**Privasi.** Untuk chat penjualan (`cek_penjualan` dan `analisis_bisnis`), pesan owner tidak dikirim ke Gemini
(keputusan tim: yang dikirim hanya angka agregat). Gemini hanya menerima DATA (fakta agregat yang sudah ditulis kode)
dan tugas yang dipilih kode. Pengecualian di layanan ini: bila RAG aktif, pesan `tanya_panduan` dikirim ke Gemini (untuk
embedding dan penulisan jawaban), sesuai keputusan tim 9 Des (lihat [`training/README.md`](training/README.md)), dengan
perluasan jaring pengaman RAG dan aturan cara (lihat [Keputusan jalur chat](#keputusan-jalur-chat)). Log chat
penjualan mencatat satu baris per jawaban: intent, mode, periode, cabang, jumlah baris, status LLM, dan `fallback`,
tanpa pesan owner, angka bisnis, atau nama produk.

| Kondisi | `reply` | `fallback` |
|---|---|---|
| LLM berhasil dan lolos penjaga | tulisan LLM | `false` |
| LLM nonaktif, gagal, atau ditolak penjaga | template dari fakta yang sama, mis. "Kemarin (8 Desember 2026) ada 3 transaksi dengan 19 item terjual, omzet Rp120.000, naik 20,0% dibanding periode sebelumnya. ..." | `true` |
| Tidak ada transaksi di periode itu | "Belum ada transaksi untuk hari ini, 9 Desember 2026." (tanpa LLM; dengan fokus cabang "Belum ada transaksi di Alfiamart 2 untuk ...") | `false` |
| Data periode utama gagal diambil | "Data belum bisa diambil saat ini. ..." (tanpa LLM) | `true` |
| Hanya data periode pembanding gagal diambil | jawaban tetap ada, tanpa persen perubahan; analisis menyebut data periode sebelumnya belum tersedia | sesuai LLM |
| Periode pembanding berhasil diambil tetapi tanpa transaksi (di cabang fokus, bila ada) | jawaban tetap ada, tanpa persen perubahan; analisis dan prediksi menulis "Periode sebelumnya (...) belum ada transaksi, jadi belum bisa dibandingkan." tanpa omzet pembanding, perubahan per cabang, dan produk paling naik atau turun; saran menjaga stok produk terlaris | sesuai LLM |

Template tidak diberi catatan "(Asisten AI sedang terbatas, ...)", karena UI chat sudah menampilkan label "Jawaban
cadangan" bila `fallback: true`. Catatan itu hanya untuk skenario uji `X-Stub-Scenario: fallback`.

**Contoh kalimat** yang lolos pengaman topik saat ini. Pesan penjualan harus memuat kata dagang seperti omzet,
penjualan, transaksi, atau cabang; tanpa itu, pesan ditolak sebagai di luar konteks (`app/domain_guard.py`). Kalimat
sehari-hari dengan kata hasil penjualan dan periode ("kemarin rame nggak?", "minggu ini lebih sepi dari minggu lalu
ya?") yang membuat model ragu juga diarahkan ke sini oleh aturan penjualan (lihat
[Keputusan jalur chat](#keputusan-jalur-chat)).

| Pesan | Intent (model) | Mode, periode, cabang |
|---|---|---|
| "omzet hari ini berapa?" | `cek_penjualan` | biasa, `hari_ini` |
| "omzet cabang 2 kemarin berapa?" | `cek_penjualan` | biasa, `kemarin`, Alfiamart 2 |
| "berapa transaksi minggu ini?" | `cek_penjualan` | biasa, `minggu_ini` |
| "penjualan toko 1 bulan lalu berapa?" | `cek_penjualan` | biasa, `bulan_lalu`, Alfiamart 1 |
| "kenapa omzet kemarin naik?" | `analisis_bisnis` | analisis, `kemarin` |
| "kenapa omzet turun?" | `analisis_bisnis` | analisis, `7_hari_terakhir` (bawaan) |
| "prediksi omzet minggu depan?" | `analisis_bisnis` | prediksi, `7_hari_terakhir` |
| "perkiraan omzet bulan depan?" | `analisis_bisnis` | prediksi, `bulan_ini` |

Batasan chat penjualan (per produk, prediksi, periode panjang) ada di [Keterbatasan](#keterbatasan).

## LLM: percobaan kedua

Variabelnya (`LLM_API_KEY`, `LLM_MODEL`, `LLM_THINKING`, `LLM_TIMEOUT_SECONDS`, `LLM_MODEL_CADANGAN`,
`LLM_HEDGE_SECONDS`) ada di [Variabel lingkungan](#variabel-lingkungan). Di produksi, model cadangannya
`gemini-3.1-flash-lite` dan hedging aktif setelah 3,5 detik.

Setiap panggilan LLM (`LLMClient.write`) memakai paling banyak dua percobaan, dan keduanya berbagi batas
`LLM_TIMEOUT_SECONDS`, jadi Express tetap mendapat jawaban sebelum batas 15 detiknya. Percobaan kedua memakai
`LLM_MODEL_CADANGAN` bila diisi. "Ada cadangan" di bawah berarti `LLM_MODEL_CADANGAN` diisi **dan** berbeda dari
`LLM_MODEL`. Kuota Gemini dihitung per model, jadi model cadangan punya jatah per menit dan per hari sendiri
(pengukuran 18 Des 03.00: batas per menit model utama sudah tersentuh pada sekitar 20 permintaan per menit). Percobaan
kedua dimulai karena salah satu alasan berikut:

- **Error server.** Percobaan pertama gagal dengan error server Gemini (5xx, biasanya 503) dan sisa waktu masih minimal
  2,5 detik. Setelah jeda 0,3 detik, percobaan kedua berjalan dengan sisa waktu itu. Berlaku dengan atau tanpa
  cadangan (tanpa cadangan, percobaan kedua ke `LLM_MODEL` lagi).
- **Kuota (429), hanya bila ada cadangan.** Aturan sisa waktu dan jedanya sama dengan error server, dan percobaan kedua
  dikirim ke model cadangan. Tanpa cadangan, 429 tidak diulang karena model yang sama tidak pulih dalam hitungan detik.
- **Lambat (hedging), hanya bila ada cadangan.** Percobaan pertama belum selesai setelah `LLM_HEDGE_SECONDS`.
  Percobaan pertama **tidak** dibatalkan: keduanya berjalan bersamaan, jawaban berhasil yang datang lebih dulu
  dipakai, dan yang lain dibatalkan. Bila satu gagal, yang lain ditunggu sampai batas total. Pengukuran 17 Des malam:
  sekitar 30% panggilan kena batas 8 detik, padahal kebanyakan jawaban selesai dalam 1,5 sampai 2,5 detik. Tanpa
  cadangan, hedging mati walaupun `LLM_HEDGE_SECONDS` lebih dari 0, supaya permintaan tambahan tidak memakai jatah per
  menit model utama sendiri.

Kesalahan konfigurasi, jaringan, dan jawaban kosong tidak memicu percobaan kedua. Saat batas total tercapai, semua
percobaan yang masih berjalan dihentikan dan owner mendapat template (`fallback: true`). Panggilan yang kena hedging
memakai dua permintaan Gemini, satu dari jatah tiap model. Saat menyala, log mencatat satu baris
`LLM percobaan kedua: ...` berisi model percobaan kedua, apakah hedging aktif (dan sebabnya bila mati), dan kategori
yang diulang, misalnya `LLM percobaan kedua: model=gemini-3.1-flash-lite, hedging aktif setelah 3.5 detik, diulang
untuk error server dan kuota`. Setiap panggilan mencatat setiap percobaan (nomor, model, kategori, detik), baris
`llm percobaan kedua dimulai alasan=server|kuota|lambat`, baris `llm tidak diulang ... kategori=...` bila sisa waktu
kurang dari 2,5 detik, dan baris `llm dibatalkan` untuk percobaan yang kalah, tanpa isi prompt atau jawaban. Hasil
pengukuran ada di [`training/hasil_keandalan_llm.md`](training/hasil_keandalan_llm.md) (dibuat
`training/uji_keandalan_llm.py`; skrip itu belum menghitung alasan `kuota` secara terpisah).

## LLM: diagnosis dan pemanasan

- **Pesan error konfigurasi.** Bila Gemini menolak karena kunci, model, atau parameter salah (kode 400, 401, 403, 404),
  baris log `llm gagal kategori=konfigurasi ...` ikut memuat pesan dari Google (maksimal 200 karakter), misalnya
  `pesan=API key not valid. Please pass a valid API key.` Pesan itu tidak memuat isi prompt. Kategori lain (kuota,
  server, lambat, jaringan) tetap tanpa pesan.
- **Identitas kunci saat menyala.** Baris log `LLM aktif, ...` memuat panjang `LLM_API_KEY` dan 3 karakter pertamanya,
  misalnya `kunci 53 karakter, awalan AQ.`, supaya kunci yang terpotong saat ditempel di Render langsung terlihat.
  Bagian kunci lainnya tidak pernah dicatat.
- **Pemanasan.** Setiap kali instance menyala dan LLM aktif, layanan mengirim satu panggilan Gemini kecil di latar
  belakang (batas 20 detik, terpisah dari batas 8 detik untuk owner), supaya panggilan pertama owner tidak kena koneksi
  yang masih dingin. Startup dan `/health` tidak menunggunya. Hasilnya satu baris: `llm pemanasan ok detik=...` atau
  `llm pemanasan gagal kategori=... detik=...`. Pemanasan selalu memakai **satu percobaan saja**: tanpa hedging dan
  tanpa ulang untuk error server atau kuota, karena permintaan kedua tidak membuat koneksi lebih hangat. Satu
  permintaan ini ikut terhitung di kuota Gemini harian.

## Menguji gangguan (untuk Express)

Kirim header `X-Stub-Scenario`. Header ini hanya aktif bila `STUB_SCENARIOS=true`, jadi tidak berlaku di produksi:

| Nilai | Yang terjadi | Yang seharusnya dilakukan Express |
|---|---|---|
| `fallback` | 200, `fallback: true` (simulasi LLM gagal) | Tampilkan `reply` seperti biasa |
| `no_data` | 200, `fallback: true`, tanpa angka; ringkasan `facts: null` | Tampilkan `reply`/`text`; sembunyikan kotak angka |
| `slow` | Baru menjawab setelah 20 detik | Berhenti menunggu di detik 15, tampilkan jawaban cadangan sendiri |
| `unavailable` | 503 `MODEL_UNAVAILABLE` | Tampilkan "Asisten sedang bersiap, coba lagi" |
| `crash` | 500 `INTERNAL_ERROR` | Tampilkan jawaban cadangan, catat di log |

## Aturan

- `.env` tidak boleh di-commit (sudah ada di `.gitignore`). Bagikan `INTERNAL_API_KEY` ke Ammar lewat chat pribadi.
- Di server publik, isi `STUB_SCENARIOS=false` dan `USE_SAMPLE_DATA=false`.
- Setiap baris log membawa `trace=`: `session_id` untuk chat, `ringkasan-<type>-<period>` untuk ringkasan. Isi pesan
  owner, prompt, jawaban LLM, kunci, dan isi pesan exception tidak dicatat.
- Mengubah `app/schemas.py` berarti mengubah kontrak. Menambah field opsional aman; mengganti nama atau menghapus field harus disepakati dulu dengan Ammar.
- CORS sengaja tidak diaktifkan: layanan ini hanya dipanggil Express, tidak pernah dari browser.

## Masih perlu disepakati

- Asumsi periode dengan Fadhillah: minggu dimulai Senin, "7 hari terakhir" termasuk hari ini.
- Definisi metrik dan periode pembanding ringkasan dengan Fadhillah, dan aturan perubahan harga untuk kartu dasbor
  dengan Iqbal (lihat [Ringkasan dari data asli](#ringkasan-dari-data-asli)).
- Periode bawaan chat penjualan, kata penanda prediksi, dan aturan saran dengan Fadhillah (lihat
  [Chat penjualan dari data asli](#chat-penjualan-dari-data-asli)).
- Nama cabang yang tampil ke owner dengan FS. Sementara layanan AI menulis "Alfiamart 1" dan "Alfiamart 2"
  (`nama_cabang` di `app/ringkasan.py`).

Sudah terpenuhi di back-end: batas tunggu 15 detik untuk layanan AI (`backend/src/services/aiClient.js`), stok per
cabang di `/export/products`, cabang per transaksi di `/export/transactions`, dan endpoint `/export/price-history`
(`backend/src/routes/exports.js`).
