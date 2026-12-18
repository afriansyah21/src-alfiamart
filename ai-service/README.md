# Layanan AI SRC Alfiamart

**Status.** Bentuk request dan response sesuai kontrak (`app/schemas.py`).

- Bila `BACKEND_URL` dan `SERVICE_API_KEY` terisi, `tanya_produk` dan `ubah_harga` memakai data produk asli dari Express
  (pembatalan harga juga memakai riwayat harga; lihat [Jawaban chat per intent](#jawaban-chat-per-intent)). Angka
  ringkasan (`/v1/summaries`) dihitung dari transaksi dan riwayat harga asli, jawaban `cek_penjualan` serta
  `analisis_bisnis` dari transaksi asli (lihat [Ringkasan dari data asli](#ringkasan-dari-data-asli) dan
  [Chat penjualan dari data asli](#chat-penjualan-dari-data-asli)).
- Teks ringkasan dan jawaban penjualan ditulis LLM (Gemini) bila `LLM_API_KEY` diisi; bila kunci kosong, LLM gagal, atau
  jawabannya ditolak penjaga, template dipakai (`fallback: true`).
- `tanya_panduan` dijawab RAG FAQ bila `RAG_ENABLED=true` (butuh juga `LLM_API_KEY` dan index FAQ yang cocok); bila LLM
  gagal atau ditolak penjaga, isi potongan FAQ teratas yang dikirim (`fallback: true`), tetapi hanya bila skornya
  minimal `RAG_TEMPLATE_MIN_SCORE` (bawaan 0,75). Bila RAG nonaktif, embedding gagal, tidak ada potongan yang cukup
  mirip, atau LLM gagal dengan skor di bawah `RAG_TEMPLATE_MIN_SCORE`, bot membalas penunjuk ke dokumen FAQ (`FAQ_URL`).
- `di_luar_konteks` dan pesan yang ditolak pengaman topik (`app/domain_guard.py`) dijawab penolakan sopan.
- Sapaan dan terima kasih dibalas tanpa model; pertanyaan penjualan sehari-hari ("kemarin rame nggak?") diarahkan ke
  jawaban penjualan; pertanyaan cara ("cara ekspor riwayat transaksi bulan lalu ke csv") diarahkan ke panduan walaupun
  model menebak intent lain; pertanyaan panduan yang membuat model ragu dicoba ke RAG dulu sebelum bertanya balik (lihat
  [Keputusan jalur chat](#keputusan-jalur-chat)).
- Tanpa backend, layanan memakai data contoh (`USE_SAMPLE_DATA=true`) atau menjawab `fallback: true` tanpa angka (lihat
  [Sumber data](#sumber-data)).

Intent pesan ditebak **model intent** (TF-IDF + Logistic Regression, model 13 Des: akurasi test 86,2%, macro-F1 0,859)
bila `model/intent_model.joblib` ada.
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
| `app/chat_flow.py` | Alur `/v1/chat`: `tentukan_jalur` (sapaan, aturan cara, aturan penjualan, jaring pengaman RAG, intent model), ambil data, susun jawaban per intent (lihat [Keputusan jalur chat](#keputusan-jalur-chat)) | AE-1 |
| `app/data_client.py` | Data produk, riwayat harga, dan item transaksi dari Express (`/export/*`), data contoh, atau "data tidak tersedia" (lihat [Sumber data](#sumber-data)) | – |
| `app/fakta.py` | Mesin fakta: angka ringkasan penjualan dan perubahan harga dihitung dari data asli (lihat [Ringkasan dari data asli](#ringkasan-dari-data-asli)), juga perbandingan dua periode untuk chat | – |
| `app/jawab_penjualan.py` | Jawaban chat `cek_penjualan` dan `analisis_bisnis` dari data asli (lihat [Chat penjualan dari data asli](#chat-penjualan-dari-data-asli)) | – |
| `app/request_context.py` | Jejak log (`trace`) dan anggaran waktu ambil data untuk satu permintaan | – |
| `app/product_match.py` | Mencocokkan tulisan owner ("gula") dengan nama produk ("Gula pasir 1 kg") | AE-1 |
| `app/stub.py` | Aturan kata kunci, jawaban contoh penjualan (khusus data contoh), dan simulasi gangguan. **Bagian yang nanti diganti** | – |
| `app/routers/chat.py` | `POST /v1/chat` | Sesi 2 |
| `app/routers/summaries.py` | `GET /v1/summaries` | Sesi 3 |
| `app/config.py` | Membaca `.env`. Layanan menolak jalan kalau `INTERNAL_API_KEY` kosong atau masih teks contoh; `STUB_SCENARIOS` mati bila tidak diisi | Sesi 5 |
| `app/llm_client.py` | **Satu-satunya pintu ke Gemini.** Batas 8 detik dengan `asyncio.wait_for` untuk semua percobaan bersama-sama, paling banyak dua percobaan (lihat [LLM: percobaan kedua](#llm-percobaan-kedua)), tidak pernah melempar error | Eksperimen Gemini |
| `app/guard.py` | Penjaga output LLM: buang markdown, potong panjang, cek angka asing dan angka wajib | Eksperimen Gemini |
| `app/ringkasan.py` | Fakta dari kode menjadi teks LLM; template bila LLM gagal atau ditolak penjaga | Sesi 3 |
| `app/intent_model.py` | Memuat model intent dari `model/intent_model.joblib`; tanpa file, aturan kata kunci di `stub.py` dipakai | AE-1 |
| `app/entities.py` | Pengambil entitas: harga, periode, cabang (dipakai di `chat_flow.py`), dan `ada_nominal_harga` untuk aturan cara | AE-1 |
| `app/rag.py` | RAG FAQ untuk `tanya_panduan`: cari potongan `knowledge/faq/*.md` yang paling mirip, lalu LLM menulis jawaban lewat penjaga. Nonaktif bawaan (`RAG_ENABLED=false`) | AE-4 |
| `app/domain_guard.py` | Pengaman topik sesudah model intent: pesan tanpa kata khas intentnya ditolak sebagai di luar konteks. Juga daftar kata untuk keputusan jalur (sapaan, penanda cara, kata hasil penjualan, perbandingan, cara, harga) | AE-5 |
| `training/` | Skrip training, evaluasi entitas, laporan hasil, README model intent, dan uji jalur chat (`uji_jalur.py`) | AE-1 |
| `tests/` | Tes kontrak, periode, pengaturan, klien LLM, ringkasan, jawaban chat penjualan, model intent, entitas, pencocokan produk, dan alur chat | Semua |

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
| `build_chat_data()` | **Sudah:** pindah ke `app/chat_flow.py`. `tanya_produk`, `ubah_harga`, `tanya_panduan`, `di_luar_konteks` memakai data asli (Rafiq). `cek_penjualan` dan `analisis_bisnis` memakai data transaksi asli + LLM lewat `app/jawab_penjualan.py` (Septian); `sample_reply_penjualan()` tinggal untuk data contoh |
| `build_summary()` | **Sudah** untuk data asli: `app/fakta.py` + LLM (tanpa pandas). `build_summary()` tetap dipakai untuk data contoh dan skenario uji. Cache ringkasan ada di Express |
| `/health` → `model_intent: "stub"` | **Sudah:** `"loaded"` setelah model dimuat |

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
antaranya lewat jaring pengaman. Tahap 2 tidak mengubah angka ini. Pada 1.620 kalimat dataset dan challenge set
(`data-science/intent`), jalur sesudah tahap 2 sama persis dengan sebelumnya. Versi pertama aturan cara sempat
mengubah 3 kalimat `analisis_bisnis` seperti "Gimana caranya biar omzet cabang satu naik?" menjadi panduan; karena
itu permintaan saran bisnis (biar, supaya, atau agar bersama kata hasil penjualan) dikecualikan.

**Keterbatasan:**
- Aturan penjualan sehari-hari tidak bisa membedakan barang toko dari barang lain. "Penjualan tiket konser kemarin laku
  berapa?" dijawab dengan angka penjualan toko kemarin.
- Jaring pengaman RAG mengirim pesan yang membuat model ragu ke Gemini (embedding, lalu jawaban bila skornya minimal
  `RAG_MIN_SCORE`) bila pesan itu memuat kata aplikasi, walaupun model tidak menebak `tanya_panduan`. Pesan dengan kata
  hasil penjualan tidak ikut dikirim.
- Pengecualian saran bisnis di aturan cara adalah aturan kata. Pertanyaan cara memakai aplikasi yang kebetulan memuat
  biar, supaya, atau agar bersama kata hasil penjualan ("caranya agar transaksi di kasir tidak gagal") kembali
  mengikuti tebakan model, seperti sebelum aturan cara.
- Pertanyaan panduan tanpa kata cara yang menyebut produk atau harga masih ditebak intent lain: "produk stoknya habis
  kok nggak bisa dijual" (`tanya_produk`) dan "harga yang salah tadi bisa dibalikin ke semula?" (`ubah_harga`).
  "kalau uang pembeli kurang gimana?" tidak memuat kata aplikasi, jadi tetap bertanya balik.
- "Berapa harga rumah di Bekasi sekarang?" ditebak `tanya_produk`, sudah sejak sebelum `tentukan_jalur`.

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

## Sumber data

Variabel `.env` untuk data asli:

| Variabel | Contoh | Keterangan |
|---|---|---|
| `BACKEND_URL` | `http://localhost:3000/api/v1` | Alamat API Express untuk `/export/*` |
| `SERVICE_API_KEY` | – | Sama dengan `SERVICE_API_KEY` di `.env` backend. Jangan di-commit |
| `USE_SAMPLE_DATA` | `false` | `true` = pakai **data contoh** bila `BACKEND_URL`/`SERVICE_API_KEY` kosong. Hanya untuk laptop tanpa backend; **jangan `true` di server**. Bawaan `false` |
| `DATA_TIMEOUT_SECONDS` | `5` | Batas **total** ambil data dalam satu permintaan, termasuk satu kali ulang. Gagal atau lambat = jawaban `fallback: true` tanpa angka |
| `FAQ_URL` | – | Tautan dokumen FAQ untuk `tanya_panduan` (cadangan RAG) |
| `RAG_ENABLED` | `false` | `true` = `tanya_panduan` dijawab RAG FAQ. Butuh `LLM_API_KEY` dan `knowledge/faq_index.npz` |
| `EMBEDDING_MODEL` | `gemini-embedding-2` | Model embedding. Harus sama dengan model saat index dibuat |
| `EMBEDDING_DIM` | `768` | Panjang vektor embedding. Harus sama dengan index |
| `RAG_MIN_SCORE` | `0.7` | Skor kemiripan minimum; di bawahnya bot membalas tautan FAQ |
| `RAG_TEMPLATE_MIN_SCORE` | `0.75` | Bila LLM gagal atau jawabannya ditolak penjaga, isi potongan FAQ teratas dikirim apa adanya (`fallback: true`) hanya bila skornya minimal nilai ini; di bawahnya bot membalas tautan FAQ (`fallback: true`). Nilai di bawah `RAG_MIN_SCORE` dianggap sama dengan `RAG_MIN_SCORE` |

Sumber data dipilih sekali, saat data pertama kali dibutuhkan, dan dicatat di log:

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

**Batasan:** data diambil per item transaksi lewat export, jadi periode panjang dengan data yang banyak (misalnya
`bulan_ini` di toko yang ramai) bisa melewati batas 5 detik dan dijawab "Ringkasan belum tersedia".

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
embedding dan penulisan jawaban), sesuai keputusan tim 9 Des (lihat [`training/README.md`](training/README.md)). Pesan
intent lain tidak pernah dikirim ke Gemini. Log chat penjualan mencatat satu baris per jawaban:
intent, mode, periode, cabang, jumlah baris, status LLM, dan `fallback`, tanpa pesan owner, angka bisnis, atau nama
produk.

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

**Batasan.**

- Penjualan per produk belum dijawab spesifik: "berapa gula terjual kemarin?" dijawab dengan ringkasan penjualan
  kemarin. Produk hanya disebut bila muncul sebagai produk terlaris atau sebagai perubahan jumlah terjual terbesar.
- Prediksi belum ada. Yang diberikan adalah gambaran tren dari periode terakhir.
- Sama dengan ringkasan, periode panjang dengan data banyak bisa melewati batas 5 detik dan dijawab "Data belum bisa
  diambil".

## LLM: percobaan kedua

Variabel `.env` untuk LLM:

| Variabel | Bawaan | Keterangan |
|---|---|---|
| `LLM_API_KEY` | kosong | Kunci Gemini. Kosong = LLM nonaktif, teks memakai template. Jangan di-commit |
| `LLM_MODEL` | `gemini-3.5-flash-lite` | Model percobaan pertama |
| `LLM_THINKING` | `minimal` | Tingkat thinking; kosongkan bila model menolaknya |
| `LLM_TIMEOUT_SECONDS` | `8` | Batas **total** satu panggilan LLM, termasuk percobaan kedua |
| `LLM_MODEL_CADANGAN` | kosong | Model percobaan kedua. Kosong atau sama dengan `LLM_MODEL` = percobaan kedua hanya untuk error server, ke `LLM_MODEL` lagi; 429 tidak diulang dan hedging mati |
| `LLM_HEDGE_SECONDS` | `3.5` | Detik sebelum percobaan kedua dikirim bersamaan (hedging), hanya bila `LLM_MODEL_CADANGAN` diisi dan berbeda dari `LLM_MODEL`. `0` = mati; selain 0 harus lebih kecil dari `LLM_TIMEOUT_SECONDS` |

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
- Batas tunggu Express 15 detik dengan Ammar.
- Permintaan ke FS: stok per cabang di `/export/products`, cabang per transaksi di `/export/transactions`, endpoint baru `/export/price-history`, dan nama cabang yang tampil ke owner.
