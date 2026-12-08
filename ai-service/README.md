# Layanan AI SRC Alfiamart

**Status: sebagian stub.** Bentuk request dan response sudah sesuai kontrak. Chat untuk `tanya_produk`, `ubah_harga`,
`tanya_panduan`, dan `di_luar_konteks` sudah memakai data produk asli dari Express bila `BACKEND_URL` diisi (lihat
[Jawaban chat per intent](#jawaban-chat-per-intent)). Jawaban `cek_penjualan`, `analisis_bisnis`, dan angka ringkasan
belum memakai data asli: angka contoh hanya muncul di mode data contoh (`USE_SAMPLE_DATA=true`, lihat
[Sumber data](#sumber-data)). Teks ringkasan ditulis LLM (Gemini) bila `LLM_API_KEY` diisi; kalau LLM gagal, template
dipakai (`fallback: true`).
Intent pesan sudah ditebak **model intent** (TF-IDF + Logistic Regression, akurasi test 82,8%) bila `model/intent_model.joblib` ada.
Penjelasan model, hasil evaluasi, dan cara melatih ulang ada di [`training/README.md`](training/README.md).

## Menjalankan di lokal

Butuh Python 3.11 atau lebih baru.

```bash
cd ai-service
python -m venv .venv
.venv\Scripts\activate          # Windows (PowerShell)
# source .venv/bin/activate     # Mac/Linux
python -m pip install -r requirements-dev.txt
copy .env.example .env          # Windows; Mac/Linux: cp .env.example .env
python -m uvicorn app.main:app --reload --port 8000
```

Di Windows 11, selalu jalankan lewat `python -m` (Smart App Control bisa memblokir `pip.exe`, `pytest.exe`, dan `uvicorn.exe`).

Bila backend Express tidak ikut dijalankan di laptop, isi `USE_SAMPLE_DATA=true` di `.env` supaya chatbot memakai data
contoh. Tanpa itu, pertanyaan yang butuh data dijawab "Data belum bisa diambil" (lihat [Sumber data](#sumber-data)).

- Cek hidup: http://localhost:8000/health (`llm: aktif` berarti kunci Gemini terpasang)
- Dokumentasi dan uji coba (Swagger): http://localhost:8000/docs. Klik endpoint, lalu "Try it out", isi kolom `x-internal-key` dengan nilai `INTERNAL_API_KEY` di `.env`.
- Tes otomatis: `python -m pytest`. Tes memakai LLM tiruan dan **tidak pernah memanggil Gemini asli**, supaya kuota harian tidak habis.

## Struktur

| File | Isi | Materi |
|---|---|---|
| `app/main.py` | Membuat aplikasi, mendaftarkan endpoint, `/health`, aturan global di Swagger | Sesi 1, 5 |
| `app/schemas.py` | **Kontrak dalam bentuk kode**: semua bentuk request dan response | Sesi 2a, 2b, 3 |
| `app/errors.py` | Format error amplop, termasuk mengganti 422 bawaan FastAPI menjadi 400 | Sesi 2c |
| `app/security.py` | Pemeriksaan `X-Internal-Key` | Sesi 5 |
| `app/periods.py` | Nama periode (`kemarin`, `minggu_lalu`, ...) menjadi rentang waktu WIB | Sesi 3 |
| `app/chat_flow.py` | Alur `/v1/chat`: tebak intent, ambil data, susun jawaban per intent | AE-1 |
| `app/data_client.py` | Data produk dan riwayat harga dari Express (`/export/*`), data contoh, atau "data tidak tersedia" (lihat [Sumber data](#sumber-data)) | – |
| `app/request_context.py` | Jejak log (`trace`) dan anggaran waktu ambil data untuk satu permintaan | – |
| `app/product_match.py` | Mencocokkan tulisan owner ("gula") dengan nama produk ("Gula pasir 1 kg") | AE-1 |
| `app/stub.py` | Aturan kata kunci, jawaban contoh penjualan, dan simulasi gangguan. **Bagian yang nanti diganti** | – |
| `app/routers/chat.py` | `POST /v1/chat` | Sesi 2 |
| `app/routers/summaries.py` | `GET /v1/summaries` | Sesi 3 |
| `app/config.py` | Membaca `.env`. Layanan menolak jalan kalau `INTERNAL_API_KEY` kosong atau masih teks contoh; `STUB_SCENARIOS` mati bila tidak diisi | Sesi 5 |
| `app/llm_client.py` | **Satu-satunya pintu ke Gemini.** Batas 8 detik dengan `asyncio.wait_for`, tanpa retry, tidak pernah melempar error | Eksperimen Gemini |
| `app/guard.py` | Penjaga output LLM: buang markdown, potong panjang, cek angka asing dan angka wajib | Eksperimen Gemini |
| `app/ringkasan.py` | Fakta dari kode menjadi teks LLM; template bila LLM gagal atau ditolak penjaga | Sesi 3 |
| `app/intent_model.py` | Memuat model intent dari `model/intent_model.joblib`; tanpa file, aturan kata kunci di `stub.py` dipakai | AE-1 |
| `app/entities.py` | Pengambil entitas: harga, periode, cabang (dipakai di `chat_flow.py`) | AE-1 |
| `training/` | Skrip training, evaluasi entitas, laporan hasil, dan README model intent | AE-1 |
| `tests/` | Tes kontrak, periode, pengaturan, klien LLM, ringkasan, model intent, entitas, pencocokan produk, dan alur chat | Semua |

## Endpoint

| Endpoint | Kunci | Keterangan |
|---|---|---|
| `GET /health` | Tidak | Untuk Render dan pengecekan sebelum demo |
| `POST /v1/chat` | `X-Internal-Key` | Satu pintu untuk semua pesan owner |
| `GET /v1/summaries?type=sales\|price_changes&period=kemarin` | `X-Internal-Key` | Kartu ringkasan di dasbor |

Stub memilih intent dengan aturan kata kunci sementara, misalnya:

| Contoh pesan | Intent | Yang muncul |
|---|---|---|
| "harga beras berapa?" | `tanya_produk` | `sources` produk |
| "naikin harga gula jadi 18rb" | `ubah_harga` | `action: price_proposal` |
| "batalin perubahan harga telur" | `ubah_harga` | `action: price_revert` |
| "omzet kemarin berapa?" | `cek_penjualan` | – |
| "kenapa omzet turun?" | `analisis_bisnis` | – |
| "cara impor CSV gimana?" | `tanya_panduan` | `sources` panduan |
| "bikinin pantun" | `di_luar_konteks` | Penolakan sopan |

## Menguji gangguan (untuk Express)

Kirim header `X-Stub-Scenario` (aktif bila `STUB_SCENARIOS=true`):

| Nilai | Yang terjadi | Yang seharusnya dilakukan Express |
|---|---|---|
| `fallback` | 200, `fallback: true` (simulasi LLM gagal) | Tampilkan `reply` seperti biasa |
| `no_data` | 200, `fallback: true`, tanpa angka; ringkasan `facts: null` | Tampilkan `reply`/`text`; sembunyikan kotak angka |
| `slow` | Baru menjawab setelah 20 detik | Berhenti menunggu di detik 15, tampilkan jawaban cadangan sendiri |
| `unavailable` | 503 `MODEL_UNAVAILABLE` | Tampilkan "Asisten sedang bersiap, coba lagi" |
| `crash` | 500 `INTERNAL_ERROR` | Tampilkan jawaban cadangan, catat di log |

## Yang nanti diganti (kontrak tetap sama)

| Sekarang (stub) | Nanti |
|---|---|
| `stub_classify()` | **Sudah:** `classify()` memakai model intent bila `model/intent_model.joblib` ada (Rafiq, lihat `training/README.md`) |
| `build_chat_data()` | **Sebagian:** pindah ke `app/chat_flow.py`. `tanya_produk`, `ubah_harga`, `tanya_panduan`, `di_luar_konteks` sudah memakai data asli (Rafiq). `cek_penjualan` dan `analisis_bisnis` menunggu data transaksi + LLM (Septian) |
| `build_summary()` | Klien data, pandas, LLM, cache (Septian) |
| `/health` → `model_intent: "stub"` | **Sudah:** `"loaded"` setelah model dimuat |

## Jawaban chat per intent

| Intent | Data | Jawaban |
|---|---|---|
| `tanya_produk` | `/export/products` | Harga dan stok per cabang. Bila beberapa produk cocok ("gula"), semuanya ditampilkan |
| `ubah_harga` | `/export/products` | `price_proposal` (harga lama dari database, harga baru dari pesan). Bertanya balik bila produk tidak ketemu, lebih dari satu produk cocok, atau harga tidak disebut. Peringatan bila perubahan lebih dari 50% |
| `ubah_harga` dengan "batal"/"kembalikan" | `/export/price-history` | `price_revert` untuk perubahan **terakhir yang belum dibatalkan**, sama dengan aturan `POST /price-history/{id}/revert` |
| `tanya_panduan` | – | Tautan `FAQ_URL` (tanpa RAG/LLM) |
| `di_luar_konteks` | – | Penolakan sopan |
| `cek_penjualan`, `analisis_bisnis` | **Menyusul** (Septian) | Dengan data asli: pesan "sedang disiapkan", tanpa angka contoh. Dengan data contoh: jawaban contoh |

AI tidak pernah mengubah harga: owner menyimpan usulan lewat pratinjau di dasbor.

## Sumber data

Variabel `.env` untuk data asli:

| Variabel | Contoh | Keterangan |
|---|---|---|
| `BACKEND_URL` | `http://localhost:3000/api/v1` | Alamat API Express untuk `/export/*` |
| `SERVICE_API_KEY` | – | Sama dengan `SERVICE_API_KEY` di `.env` backend. Jangan di-commit |
| `USE_SAMPLE_DATA` | `false` | `true` = pakai **data contoh** bila `BACKEND_URL`/`SERVICE_API_KEY` kosong. Hanya untuk laptop tanpa backend; **jangan `true` di server**. Bawaan `false` |
| `DATA_TIMEOUT_SECONDS` | `5` | Batas **total** ambil data dalam satu permintaan, termasuk satu kali ulang. Gagal atau lambat = jawaban `fallback: true` tanpa angka |
| `FAQ_URL` | – | Tautan dokumen FAQ untuk `tanya_panduan` |

Sumber data dipilih sekali, saat data pertama kali dibutuhkan, dan dicatat di log:

| Kondisi | Sumber | Akibat untuk owner |
|---|---|---|
| `BACKEND_URL` dan `SERVICE_API_KEY` terisi | **Backend** (`BackendData`) | Harga, stok, dan usulan harga dari data toko. Ringkasan sementara `facts: null` sampai ringkasan dari data asli selesai |
| Salah satu kosong, `USE_SAMPLE_DATA=true` | **Data contoh** (`SampleData`) | Harga, stok, penjualan, dan ringkasan memakai angka contoh. Log memberi peringatan |
| Salah satu kosong, `USE_SAMPLE_DATA=false` (bawaan) | **Data tidak tersedia** (`UnavailableData`) | `tanya_produk` dan `ubah_harga` dijawab "Data belum bisa diambil" (`fallback: true`, tanpa angka); `cek_penjualan` dan `analisis_bisnis` dijawab "sedang disiapkan"; ringkasan `facts: null`, `fallback: true`. Log memberi peringatan |

Aturan pengambilan data dari Express:

- Semua pengambilan data dalam satu permintaan berbagi batas `DATA_TIMEOUT_SECONDS` (5 detik), termasuk percobaan ulang.
- Timeout, status 5xx, atau 429 diulang **satu kali** bila sisa waktu masih minimal 1 detik. Status 4xx lain dan
  balasan yang formatnya salah tidak diulang.
- Daftar produk disimpan sementara selama 10 detik untuk pertanyaan harga dan stok. Usulan ubah harga selalu mengambil
  data segar, jadi harga lama di usulan selalu harga terbaru.

Klien data baru berisi produk dan riwayat harga; data transaksi ditambahkan di `app/data_client.py`.

## Aturan

- `.env` tidak boleh di-commit (sudah ada di `.gitignore`). Bagikan `INTERNAL_API_KEY` ke Ammar lewat chat pribadi.
- Di server publik, isi `STUB_SCENARIOS=false` dan `USE_SAMPLE_DATA=false`.
- Setiap baris log membawa `trace=`: `session_id` untuk chat, `ringkasan-<type>-<period>` untuk ringkasan. Isi pesan
  owner, prompt, jawaban LLM, kunci, dan isi pesan exception tidak dicatat.
- Mengubah `app/schemas.py` berarti mengubah kontrak. Menambah field opsional aman; mengganti nama atau menghapus field harus disepakati dulu dengan Ammar.
- CORS sengaja tidak diaktifkan: layanan ini hanya dipanggil Express, tidak pernah dari browser.

## Masih perlu disepakati

- Asumsi periode dengan Fadhillah: minggu dimulai Senin, "7 hari terakhir" termasuk hari ini.
- Batas tunggu Express 15 detik dengan Ammar.
- Permintaan ke FS: stok per cabang di `/export/products`, cabang per transaksi di `/export/transactions`, endpoint baru `/export/price-history`, dan nama cabang yang tampil ke owner.
