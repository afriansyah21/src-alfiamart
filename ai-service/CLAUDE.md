# CLAUDE.md: Layanan AI SRC Alfiamart

Panduan tetap untuk agen Claude Code dan anggota tim yang bekerja di folder `ai-service/` (root repo ada satu tingkat di
atasnya). Pemilik layanan: Septian (AE-2, AE-3). Penjelasan untuk manusia ada di `README.md` dan `training/README.md`.

## 1. Tentang layanan ini

Layanan AI FastAPI untuk SRC Alfiamart, UMKM ritel dengan 2 cabang (id: `alfiamart1` dan `alfiamart2`). Layanan ini hanya
dipanggil server Express (back-end tim), tidak pernah oleh browser. Endpoint: `GET /health`, `POST /v1/chat` (chatbot
khusus owner), dan `GET /v1/summaries` (ringkasan `sales` dan `price_changes`). Layanan tidak menyimpan state bisnis dan
tidak tersambung ke database (lihat aturan 2): data diambil dari endpoint `/export/*` milik Express, dan kalimat ditulis
LLM Gemini lewat `app/llm_client.py`. Ada 6 label intent final (`tanya_produk`, `ubah_harga`, `cek_penjualan`,
`analisis_bisnis`, `tanya_panduan`, `di_luar_konteks`), dan label model intent harus sama persis dengan kontrak. Kanal
hanya web karena integrasi Telegram dihapus (keputusan tim 5 Desember 2026); nilai `"telegram"` di field `channel` tetap
diterima demi kontrak dan diperlakukan sama dengan web, jadi jangan menambah logika khusus Telegram.

## 2. Peta modul

| File / folder | Tanggung jawab |
|---|---|
| `app/main.py` | Membuat aplikasi, `GET /health`, router `/v1` dengan pemeriksaan kunci, membuang 422 dari Swagger. Lifespan: memuat model intent dan LLM, mencatat panjang dan 3 karakter pertama `LLM_API_KEY`, status percobaan kedua (model cadangan, hedging aktif atau mati), serta sumber data, menjalankan `pemanasan` Gemini di latar belakang (`asyncio.create_task`, tidak menahan startup), dan membatalkannya sebelum klien LLM ditutup |
| `app/schemas.py` | **Kontrak API dalam bentuk kode**: semua request, response, error, dan label `Intent` |
| `app/routers/chat.py` | `POST /v1/chat`: skenario uji `X-Stub-Scenario`, memanggil `build_chat_data`, log berisi `session_id` |
| `app/routers/summaries.py` | `GET /v1/summaries` menurut sumber data: skenario uji dan `SampleData` memakai angka contoh `build_summary`; `BackendData` memakai fakta dari `app/fakta.py` dengan teks `teks_template` sebagai cadangan; teks LLM lewat `tulis_ringkasan`; `UnavailableData` atau `DataUnavailable` menjadi `facts: null`, `fallback: true`, tanpa LLM. Log tanpa angka bisnis |
| `app/chat_flow.py` | Alur chat. Semua keputusan jalur di SATU fungsi tanpa API, `tentukan_jalur` (dipakai juga `training/uji_jalur.py` dan `training/uji_rag.py`), urutannya: (a) sapaan atau terima kasih saja, maks. 4 kata: balasan tetap tanpa model (`tanya_panduan`, confidence `KEYAKINAN_ATURAN` 0,9); `classify`; aturan cara `pertanyaan_cara` (penanda cara sebagai kata utuh: cara, caranya, langkah; lolos pengaman topik `tanya_panduan`; tanpa nominal harga `ada_nominal_harga`; bukan permintaan saran bisnis, yaitu `KATA_TUJUAN` biar/supaya/agar bersama kata hasil penjualan; tebakan `cek_penjualan`/`analisis_bisnis`/`tanya_produk`/`ubah_harga`, `tanya_panduan` yang ragu, atau `di_luar_konteks` dengan kata harga) menjadi `tanya_panduan`, confidence 0,9; (b) aturan penjualan sehari-hari `intent_penjualan` (hanya untuk pesan yang bertanya balik, ditolak pengaman topik, atau ditebak `di_luar_konteks`/`tanya_produk`; kata hasil penjualan + periode, tanpa kata harga, ubah harga, atau cara; confidence 0,9); model ragu: (d) jaring pengaman RAG bila lolos pengaman topik `tanya_panduan` dan tanpa kata hasil penjualan (`_jaring_rag`: status `rag`/`template` = jawaban `tanya_panduan`, selain itu bertanya balik dengan tebakan model), selain itu bertanya balik; pengaman topik; intent model. Lalu jawaban per intent (`_jawab_intent`), `DataUnavailable` menjadi `fallback: true`. Log keputusan tanpa isi pesan. `cek_penjualan` dan `analisis_bisnis`: `sample_reply_penjualan` untuk `SampleData`, selain itu `jawab_penjualan`; `fallback` = skenario uji `fallback` atau fallback dari jawaban |
| `app/data_client.py` | `get_data_source` memilih satu dari tiga sumber: `BackendData` (GET `/export/products`, `/export/price-history`, dan `/export/transactions`, header `X-Service-Key`) bila `BACKEND_URL` dan `SERVICE_API_KEY` terisi; `SampleData` (data contoh) bila salah satunya kosong dan `USE_SAMPLE_DATA=true`; `UnavailableData` (setiap pengambilan melempar `DataUnavailable`, owner mendapat "data belum bisa diambil") bila salah satunya kosong dan `USE_SAMPLE_DATA=false`. Untuk chat: `products` (cache 10 detik), `price_history`, dan `transactions` (jawaban penjualan). Untuk ringkasan: `transactions` (`SaleItem`) dan `price_changes` (`PriceChangeRow`), diambil berhalaman (limit 5000, paling banyak 20 halaman, satu anggaran waktu); `SampleData` dan `UnavailableData` melempar `DataUnavailable` untuk keduanya |
| `app/llm_client.py` | Satu-satunya pintu ke Gemini (`LLMClient.write`, `LLMClient.embed` untuk RAG FAQ, `get_llm`, `pemanasan`). Tidak pernah melempar error; gagal = `text` None. Kategori konfigurasi mencatat pesan error Google (maksimal 200 karakter). `timeout_s` opsional dan `satu_percobaan` hanya untuk `pemanasan` (batas 20 detik, satu percobaan tanpa hedging) |
| `app/guard.py` | Penjaga output LLM: `rapikan` (buang markdown, potong 1000 karakter), `angka_asing`, `angka_hilang` |
| `app/ringkasan.py` | Fakta dari kode menjadi teks: `teks_template` (tanpa LLM) dan `tulis_ringkasan` (teks LLM yang lolos penjaga; gagal atau ditolak = teks yang ada, `fallback: true`); pembantu `rupiah`, `persen`, `nama_cabang`, `label_periode`, `tanggal_periode`, `judul_periode`, `kapital`, `gabung`, `kalimat_penjualan` (dipakai juga oleh `app/jawab_penjualan.py`) |
| `app/fakta.py` | Mesin fakta dari data asli: `fakta_penjualan`, `fakta_perubahan_harga`, `perubahan_qty`, `perubahan_omzet_cabang`, dan pengambilnya `ambil_fakta_penjualan` (ringkasan) dan `ambil_perbandingan_penjualan` (chat: kedua periode disaring ke cabang bila ada), yang memakai satu jalur ambil data bersama (periode utama dan pembanding bersamaan), serta `ambil_fakta_perubahan_harga`. Tidak bergantung pada router, karena dipakai juga oleh chat `cek_penjualan` dan `analisis_bisnis` |
| `app/jawab_penjualan.py` | Jawaban chat `cek_penjualan` dan `analisis_bisnis` dari data asli: `baca_pesan` (periode, cabang, dan mode biasa/analisis/prediksi dibaca kode), fakta dan template per mode (tanpa fokus cabang memakai ulang `siapkan_fakta` dan `teks_template`), `pilih_saran`, lalu LLM lewat penjaga; gagal atau ditolak = template, `fallback: true`. Pesan owner tidak pernah dikirim ke LLM atau dicatat di log; `DataUnavailable` dibiarkan naik ke `chat_flow` |
| `app/request_context.py` | Konteks satu permintaan (ContextVar): `trace` di setiap baris log (`pasang_jejak_log`) dan anggaran waktu ambil data `data_deadline` (`mulai_permintaan`) |
| `app/stub.py` | `classify` (model atau aturan kata kunci `stub_classify`), jawaban contoh, `build_summary` (angka contoh), skenario gangguan |
| `app/periods.py` | Nama periode menjadi rentang waktu WIB (`resolve_period`, `now_wib`) dan periode pembanding untuk persen perubahan omzet (`periode_pembanding`) |
| `app/errors.py` | Amplop error, `ApiError`, mengganti 422 bawaan FastAPI menjadi 400 `VALIDATION_ERROR` |
| `app/security.py` | `require_internal_key`: cek header `X-Internal-Key` dengan `secrets.compare_digest` |
| `app/config.py` | Membaca `.env` menjadi `settings`; menolak menyala bila `INTERNAL_API_KEY` kosong atau masih teks contoh |
| `app/intent_model.py` ¹ | Memuat `model/intent_model.joblib`, menebak intent + confidence; gagal menyala bila label beda dengan kontrak |
| `app/entities.py` ¹ | Pengambil entitas (produk, harga, periode, cabang) dengan kamus + regex. Harga yang bentuknya tidak dikenali (setelah "Rp", atau tepat setelah "jadi"/"menjadi") dicatat, sehingga harga lama tidak dipakai sebagai harga baru. `ada_nominal_harga` (tanpa daftar produk) untuk aturan cara |
| `app/product_match.py` ¹ | Mencocokkan tulisan owner ("gula") dengan nama produk ("Gula pasir 1 kg") |
| `app/rag.py` ¹ | RAG FAQ untuk `tanya_panduan`: `baca_potongan` (potong `knowledge/faq/*.md` per `## `), `muat_rag` (cek model, dimensi, dan sidik index), `PencariVektor` (FAISS, atau numpy bila FAISS tidak terpasang), `FaqRag.jawab` (embedding pertanyaan, cari, LLM lewat penjaga; gagal = isi potongan teratas bila skornya minimal `RAG_TEMPLATE_MIN_SCORE`, selain itu tautan FAQ, keduanya `fallback: true`). `sources` hanya potongan yang skornya paling banyak `SELISIH_SUMBER` (0,03) di bawah skor teratas, maks. 3; potongan untuk LLM tetap semua yang di atas `RAG_MIN_SCORE` |
| `knowledge/` ¹ | `faq/*.md` (isi FAQ, diperiksa tim FS) dan `faq_index.npz` (dibuat `training/bangun_index_faq.py`) |
| `app/domain_guard.py` ¹ | Pengaman topik sesudah model intent (`lolos_topik`, `ada_kata_dagang`): pesan tanpa kata khas intentnya ditolak sebagai `di_luar_konteks`. Juga daftar kata untuk `tentukan_jalur`: `jenis_sapaan`, `PENANDA_CARA` (`ada_penanda_cara`), `KATA_HASIL_PENJUALAN` (`ada_kata_hasil_penjualan`, termasuk "dapet"), `KATA_PERBANDINGAN`, `KATA_CARA`, `KATA_HARGA`, `KATA_UBAH_HARGA`, `kata_pesan` |
| `app/__init__.py`, `app/routers/__init__.py` | Penanda paket Python (kosong) |
| `model/` ¹ | `intent_model.joblib`, model hasil training yang dimuat saat layanan menyala |
| `training/` ¹ | `train_intent.py`, `evaluasi_entitas.py`, `hasil_training.md` (dibuat otomatis), `README.md` |
| `eksperimen/` | Latihan Gemini langkah 1-3. Memanggil Gemini asli secara langsung; bukan bagian layanan |
| `tests/` | Tes pytest: kontrak, alur chat dan klien data, klien transaksi berhalaman, mesin fakta, ringkasan (data contoh dan backend), jawaban chat penjualan, klien LLM dan pemanasan, periode, config, sumber data, log, model intent, entitas, pencocokan produk, pengaman topik, RAG FAQ (`tests/test_rag.py`: embedding dan LLM tiruan), keputusan jalur chat (`tests/test_jalur.py`: sapaan, aturan cara, aturan penjualan, jaring pengaman RAG, dengan tebakan model tiruan `tebak` dan RAG tiruan dari test_rag.py). Data uji bersama (data uji 2, 3, dan 4, handler `MockTransport` per tanggal `handler_ekspor` dan per rentang `handler_rentang`) di `tests/data_uji.py`; potret skema OpenAPI di `tests/snapshot_openapi_ringkasan.json` (`/v1/summaries`) dan `tests/snapshot_openapi_chat.json` (`/v1/chat`) |

¹ Modul AE-1: dibuat Rafiq; perubahan dikoordinasikan dengannya.

## 3. Aturan yang tidak boleh dilanggar

1. Express adalah satu-satunya pemanggil. Jangan menambah CORS atau endpoint untuk browser.
2. Layanan tidak menyimpan state bisnis atau riwayat percakapan, dan hasil ringkasan hanya di-cache oleh Express. Yang
   boleh: cache baca-saja berumur pendek untuk data referensi seperti daftar produk, dengan masa simpan tertulis di kode.
   Perintah yang mengubah data (`ubah_harga`) selalu memakai data segar. Cache baru hanya boleh ditambah dengan
   persetujuan Septian. Data hanya diambil dari `/export/*` lewat `app/data_client.py`.
3. Angka dihitung kode, LLM hanya menulis kalimat. Setiap teks dari LLM wajib lewat penjaga (`app/guard.py`): angka yang
   tidak ada di data ditolak, dan angka wajib harus muncul. Bila LLM gagal atau ditolak penjaga, pakai template dari fakta
   yang sama dan isi `fallback: true`.
4. Error HTTP hanya dipakai saat permintaan tidak bisa dilayani. Kode dari aplikasi: 400 (request tidak sesuai kontrak),
   401 (kunci salah atau tidak ada), 503 (layanan belum siap), 500 (bug tak terduga). Kode dari framework (404 endpoint
   tidak ada, 405 metode salah, dan kode HTTP lain) tetap dibungkus amplop error yang sama. Masalah LLM atau data selalu
   dijawab 200 dengan `fallback: true`.
5. Batas waktu berlapis: Express menunggu 15 detik; pengambilan data 5 detik; LLM 8 detik; cadangan 2 detik.
   - Seluruh pengambilan data dalam satu permintaan, termasuk beberapa endpoint dan percobaan ulang, maksimal 5 detik total.
     Pengambilan `/export/*` boleh diulang SATU kali hanya untuk timeout, 5xx, atau 429, dan hanya bila sisa anggaran masih cukup.
   - Batas LLM ditegakkan dengan `asyncio.wait_for`, BUKAN parameter timeout di SDK, karena server Gemini menolak batas
     di bawah 10 detik. Batas 8 detik itu berlaku untuk SEMUA percobaan LLM bersama-sama. `LLMClient.write` memakai
     paling banyak dua percobaan: percobaan 2 (model `LLM_MODEL_CADANGAN`, atau `LLM_MODEL` bila kosong) dimulai bila
     percobaan 1 gagal dengan error server (5xx) dan sisa waktu minimal 2,5 detik. "Ada cadangan" berarti
     `LLM_MODEL_CADANGAN` diisi DAN berbeda dari `LLM_MODEL` (kuota Gemini dihitung per model); HANYA bila ada cadangan,
     percobaan 2 juga dimulai untuk kuota (429, aturan sisa waktu dan jeda sama dengan error server) dan untuk hedging
     (percobaan 1 belum selesai setelah `LLM_HEDGE_SECONDS`; percobaan 1 tidak dibatalkan, jawaban berhasil yang lebih
     dulu dipakai). Tanpa cadangan, 429 tidak diulang dan hedging mati walaupun `LLM_HEDGE_SECONDS` > 0. Kategori lain
     (konfigurasi, jaringan, kosong) tidak pernah diulang, `embed()` tidak pernah diulang, dan `pemanasan` selalu satu
     percobaan (`write(..., satu_percobaan=True)`).
   - Cadangan 2 detik tidak punya timer sendiri: itu ruang untuk menyusun template, menjalankan penjaga, membentuk JSON,
     dan perjalanan jaringan ke Express, supaya layanan selalu menjawab sebelum batas 15 detik Express.
6. AI tidak pernah mengubah harga. Intent `ubah_harga` hanya menghasilkan action `price_proposal` atau `price_revert`.
   Owner yang menyimpan lewat pratinjau di dasbor.
7. `tanya_panduan` dijawab RAG FAQ (`app/rag.py`, AE-4, Rafiq) bila `RAG_ENABLED=true`; bila nonaktif, skor rendah, atau
   gagal, membalas link FAQ (env `FAQ_URL`). Isi FAQ hanya dari `knowledge/faq/*.md`; setelah isinya berubah, index
   `knowledge/faq_index.npz` wajib dibuat ulang (`training/bangun_index_faq.py`), karena sidik yang tidak cocok membuat RAG
   nonaktif. Pengecualian privasi yang disepakati tim (9 Des): HANYA pesan `tanya_panduan` boleh dikirim ke Gemini
   (embedding dan jawaban). Pesan intent lain tetap tidak pernah dikirim ke Gemini, dengan satu perluasan: jaring
   pengaman RAG (`app/chat_flow.py`) boleh mengirim pesan yang membuat model ragu bila pesan itu lolos pengaman topik
   `tanya_panduan` DAN tidak memuat kata hasil penjualan (`KATA_HASIL_PENJUALAN`, privasi R4). Pesan yang diarahkan
   aturan cara menjadi `tanya_panduan`, jadi ikut dikirim walaupun memuat kata penjualan ("cara lihat transaksi hari ini
   di riwayat"; diminta Septian 18 Des).
8. Perubahan `app/schemas.py` harus disetujui Septian sebagai pemilik layanan. Perubahan yang memengaruhi Express
   (perubahan merusak, atau field baru yang harus dibaca Express) juga harus disepakati dengan Ammar (back-end). Menambah
   field opsional itu aman; mengganti nama, menghapus, mengubah tipe atau arti field, atau membuat field opsional menjadi
   wajib adalah perubahan yang merusak.
9. Jawaban untuk owner: bahasa Indonesia, teks biasa tanpa markdown (tanpa huruf tebal, miring, atau bullet), maksimal
   1000 karakter.
10. Keamanan: jangan membaca, menampilkan, menyalin, atau commit `.env` dan kunci apa pun. Log tidak boleh memuat isi pesan
    owner, prompt, jawaban LLM, atau kunci; satu-satunya pengecualian adalah panjang `LLM_API_KEY` dan 3 karakter
    pertamanya di log startup (`app/main.py`), untuk mengenali kunci yang terpotong. Log error tidak boleh memuat isi pesan exception yang bisa berisi data (misalnya
    `ValidationError` pydantic); cukup jenis error dan lokasinya. Pembandingan kunci memakai `secrets.compare_digest`.
11. Variabel lingkungan baru wajib ditambahkan ke `app/config.py` dan `.env.example`, dengan nilai contoh yang aman dan
    komentar penjelasan. Ikuti pola yang ada:
    - Pengaturan yang berbahaya bila salah dibuat mati secara bawaan (contoh: `STUB_SCENARIOS` bawaan `false`).
    - Pengaturan wajib membuat layanan menolak menyala bila kosong (contoh: `INTERNAL_API_KEY`).
    - Pengaturan opsional punya jalan aman bila kosong (contoh: `LLM_API_KEY` kosong berarti teks memakai template).

## 4. Variabel lingkungan

Sumber: `app/config.py` dan `.env.example`. Jangan pernah menulis nilai asli kunci di file mana pun.

| Variabel | Arti | Bawaan |
|---|---|---|
| `INTERNAL_API_KEY` | Kunci header `X-Internal-Key` dari Express. Kosong atau teks contoh = layanan menolak menyala | wajib diisi |
| `STUB_SCENARIOS` | `true` = header `X-Stub-Scenario` aktif untuk menguji gangguan. Jangan `true` di server publik | `false` |
| `LLM_API_KEY` | Kunci Gemini. Kosong = LLM nonaktif, teks memakai template | kosong |
| `LLM_MODEL` | ID model Gemini dari AI Studio | `gemini-3.5-flash-lite` |
| `LLM_THINKING` | Tingkat thinking. Kosongkan bila model menolak pengaturan thinking | `minimal` |
| `LLM_TIMEOUT_SECONDS` | Batas LLM dalam detik untuk semua percobaan bersama-sama, ditegakkan dengan `asyncio.wait_for` | `8` |
| `LLM_MODEL_CADANGAN` | Model percobaan kedua (setelah error server; bila diisi dan berbeda dari `LLM_MODEL`, juga setelah kuota 429 dan untuk hedging). Kosong atau sama = `LLM_MODEL` lagi, hanya untuk error server | kosong |
| `LLM_HEDGE_SECONDS` | Hedging: percobaan kedua dikirim bersamaan bila percobaan pertama belum selesai setelah sekian detik. Hanya aktif bila `LLM_MODEL_CADANGAN` diisi dan berbeda dari `LLM_MODEL`. `0` = mati; selain 0 harus lebih kecil dari `LLM_TIMEOUT_SECONDS` | `3.5` |
| `INTENT_MODEL_PATH` | Lokasi model intent, relatif ke `ai-service/`. Kosong atau file tidak ada = aturan kata kunci | `model/intent_model.joblib` |
| `INTENT_THRESHOLD` | Ambang confidence 0 sampai 1; di bawahnya bot bertanya balik, kecuali aturan cara, aturan penjualan sehari-hari, dan jaring pengaman RAG (`tentukan_jalur`) | `0.6` |
| `BACKEND_URL` | Alamat API Express untuk `/export/*`. Kosong = `SampleData` atau `UnavailableData`, tergantung `USE_SAMPLE_DATA` | kosong |
| `SERVICE_API_KEY` | Header `X-Service-Key` ke Express, sama dengan `.env` backend. Kosong = sama dengan `BACKEND_URL` kosong | kosong |
| `USE_SAMPLE_DATA` | `true` = data contoh (`SampleData`) bila `BACKEND_URL`/`SERVICE_API_KEY` kosong; `false` = `UnavailableData` (jawaban "data belum bisa diambil", ringkasan `facts: null`). Hanya `true` di laptop, jangan di server | `false` |
| `DATA_TIMEOUT_SECONDS` | Batas total ambil data dari Express dalam satu permintaan, termasuk satu kali ulang | `5` |
| `FAQ_URL` | Tautan dokumen FAQ untuk `tanya_panduan` (cadangan RAG) | kosong |
| `RAG_ENABLED` | `true` = `tanya_panduan` dijawab RAG FAQ. Bawaan mati | `false` |
| `EMBEDDING_MODEL` | ID model embedding Gemini; harus sama dengan index | `gemini-embedding-2` |
| `EMBEDDING_DIM` | Panjang vektor embedding; harus sama dengan index | `768` |
| `RAG_MIN_SCORE` | Skor kemiripan minimum 0 sampai 1 untuk menjawab dari FAQ | `0.7` |
| `RAG_TEMPLATE_MIN_SCORE` | Skor minimum 0 sampai 1 untuk mengirim isi potongan teratas apa adanya saat LLM gagal atau ditolak penjaga; di bawahnya tautan FAQ (`fallback: true`). Nilai yang dipakai tidak pernah di bawah `RAG_MIN_SCORE` | `0.75` |

## 5. Perintah

Jalankan dari folder `ai-service/` (`pytest.ini` memakai `pythonpath = .`). Untuk Septian di PowerShell:

```powershell
.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m pytest
python -m uvicorn app.main:app --reload --port 8000   # Swagger: http://localhost:8000/docs
```

- Selalu lewat `python -m`, karena Smart App Control di Windows memblokir `pip.exe`, `pytest.exe`, dan `uvicorn.exe`.
- Untuk agen: panggil Python milik venv secara langsung, jangan Python global. Git Bash: `.venv/Scripts/python -m pytest -q`.
  PowerShell: `.venv\Scripts\python -m pytest -q`.
- `uvicorn --reload` tidak membaca ulang `.env`. Restart server setelah `.env` berubah.
- Melatih ulang model intent menimpa `model/intent_model.joblib`: ikuti `training/README.md` dan koordinasikan dengan Rafiq.

## 6. Tes

- Semua tes wajib lulus sebelum sebuah tugas dianggap selesai.
- Tes tidak boleh memanggil Gemini atau backend asli. Pakai alat yang sudah ada:
  - LLM tiruan di `tests/conftest.py`: `EchoLLM` (dipasang untuk semua tes lewat `app.dependency_overrides[get_llm]`,
    menyalin DATA sehingga selalu lolos penjaga) dan `FixedLLM` (hasil tetap, untuk jalur gagal atau ditolak penjaga),
    dipasang per tes dengan fixture `pasang_llm`. Di file yang sama ada fixture `client` dan konstanta `KEY`.
    Jawaban chat penjualan memanggil `get_llm()` langsung (bukan lewat `Depends`), jadi `dependency_overrides` tidak
    berlaku di sana: LLM tiruan dipasang dengan monkeypatch `app.jawab_penjualan.get_llm` (fixture `pasang` dan
    `RekamLLM` di `tests/test_jawab_penjualan.py`). Tanpa itu, LLM-nya nonaktif dan jawabannya template.
  - Klien data: `BackendData(..., transport=httpx.MockTransport(handler))` lewat helper `backend()` di `tests/test_chat_flow.py`.
  - Data contoh: `SampleData` (`PRODUK_CONTOH`, `RIWAYAT_CONTOH`) di `app/data_client.py`, serta `DataTiruan` dan fixture
    `pasang` (intent dan data tiruan) di `tests/test_chat_flow.py`.
  - Lainnya: `_FakeGenai` (client SDK tiruan) di `tests/test_llm_client.py`, `ModelTiruan` dan fixture `pasang_model` di
    `tests/test_intent_model.py`.
- `tests/conftest.py` mengisi SEMUA variabel lingkungan yang dibaca `app/config.py` secara eksplisit sebelum `app`
  di-import (`load_dotenv()` tidak menimpa nilai yang sudah ada), jadi isi `.env` lokal tidak pernah ikut terbaca. Nilai
  pentingnya: `INTERNAL_API_KEY=kunci-tes`, `STUB_SCENARIOS=true`, `LLM_API_KEY` kosong (Gemini tidak pernah dipanggil),
  `INTENT_MODEL_PATH` kosong (tes memakai aturan kata kunci; model asli diuji di `tests/test_intent_model.py`), serta
  `BACKEND_URL` dan `SERVICE_API_KEY` kosong dengan `USE_SAMPLE_DATA=true` (memakai `SampleData`). Variabel baru di
  `app/config.py` wajib ditambahkan juga di sana.
- Setiap perilaku baru diberi tes, termasuk jalur gagal: timeout, data kosong, dan teks LLM yang ditolak penjaga.

## 7. Git dan batas kerja agen

- Agen tidak pernah menjalankan `git push`, dan tidak `git commit` kecuali Septian memintanya secara eksplisit di prompt.
- Jangan pindah branch, stash, reset, atau rebase.
- Hanya mengubah file di dalam `ai-service/`. Folder `backend/`, `frontend/`, `data-science/`, `db/`, dan `docs/` boleh
  dibaca sebagai referensi, tidak boleh diubah.
- Jangan menghapus file, mengubah `model/intent_model.joblib`, atau menambah dependensi tanpa menyebutkannya di laporan
  akhir beserta alasannya.
- Kerjakan hanya yang diminta prompt. Temuan di luar cakupan tugas dilaporkan di laporan akhir, tidak diperbaiki.
- File milik Rafiq (modul AE-1, `app/chat_flow.py`, dan tes-tesnya: `tests/test_intent_model.py`, `tests/test_entities.py`,
  `tests/test_product_match.py`, `tests/test_chat_flow.py`) hanya diubah bila prompt menyebutnya secara eksplisit.

## 8. Laporan akhir setiap tugas

Setiap selesai mengerjakan tugas, agen memberi laporan dalam bahasa Indonesia berisi:

1. Ringkasan perubahan: file yang dibuat, diubah, atau dihapus, ditambah satu kalimat alasan untuk tiap file.
2. Hasil tes: perintah yang dijalankan dan hasilnya (jumlah lulus dan gagal).
3. Cara memeriksa secara manual (langkah singkat, misalnya lewat Swagger).
4. Risiko, asumsi, dan pertanyaan terbuka.
5. Usulan pesan commit dalam format `type(scope): ringkasan`, berbahasa Indonesia.
