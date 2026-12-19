# Kontrak API Layanan AI

SRC Alfiamart · Tim A26-CS165 · Asah 2026

Kontrak antara back-end Express dan layanan AI (FastAPI). Disusun oleh Septian Eko Nugroho (AI Engineer), dibahas
bersama Ammar Ghorurochim (back-end) pada 21–24 November 2026, lalu disepakati lewat PR #4 (27 November 2026). Bagian 1
sampai 5 diambil dari dokumen tim *Rangkuman Kontrak API Layanan AI* v0.3 (30 November 2026), disunting ringan. Bagian 6
dan tabel Perubahan sesudah v0.3 dicocokkan dengan kode pada 19 Desember 2026, saat dokumen ini dipublikasikan di repo
sebagai bukti kesepakatan. Angka dan nama produk pada contoh hanya ilustrasi.

> **Kontrak di kode.** Bentuk request dan response di bagian 4 dikunci di [`app/schemas.py`](../app/schemas.py),
> diuji oleh [`tests/test_contract.py`](../tests/test_contract.py) dan potret skema OpenAPI
> (`tests/snapshot_openapi_chat.json`, `tests/snapshot_openapi_ringkasan.json`), dan bisa dilihat di `/docs`.
> Yang berubah sesudah v0.3 dicatat di [Perubahan sesudah v0.3](#perubahan-sesudah-v03). Bentuk kontraknya hanya
> bertambah; tidak ada field yang diganti atau dihapus.

## Riwayat versi

| Versi | Tanggal | Isi |
|---|---|---|
| v0.1 | 24 Nov 2026 | Draf awal kontrak, bersamaan dengan kerangka layanan AI (stub) yang bentuk request dan response-nya sudah sesuai kontrak (PR #2) |
| v0.2 | 24 Nov 2026 | Usulan batas waktu dan jawaban cadangan di Express, serta aturan pemakaian `history` |
| v0.3 | 30 Nov 2026 | Hasil review sisi Express (PR #4, di-merge 27 Nov): batas waktu, jawaban cadangan, dan cache ringkasan sudah diterapkan. Kontrak bagian 4 serta batas waktu dan jawaban cadangan disepakati lewat PR #4 |

## Perubahan sesudah v0.3

| Bagian | Isi v0.3 | Keadaan 19 Des 2026 |
|---|---|---|
| Kanal (1, 2, 4.2) | Pesan masuk dari dasbor web dan Telegram; webhook Telegram di Express | Integrasi Telegram dihapus (keputusan tim 5 Des 2026). Nilai `telegram` di field `channel` tetap diterima demi kontrak. Jawabannya sama dengan `web`, kecuali kalimat penutup saat ada `action`: owner diminta membuka dasbor, karena Telegram tidak bisa menampilkan kartu pratinjau ([`app/chat_flow.py`](../app/chat_flow.py)) |
| Menemukan produk (2, 4.2) | RAG untuk menemukan produk | Nama produk dicocokkan kode dengan data `/export/products` ([`app/product_match.py`](../app/product_match.py)). Harga dan stok tetap selalu dibaca dari data terbaru |
| `tanya_panduan` (4.2) | RAG atas dokumen panduan/FAQ | Tetap: RAG FAQ ([`app/rag.py`](../app/rag.py)). Bila embedding atau LLM gagal, bot mengirim isi FAQ teratas atau tautan FAQ dengan `fallback: true`; bila tidak ada FAQ yang cukup mirip, bot mengirim tautan FAQ |
| `cek_penjualan`, `analisis_bisnis` (4.2) | Dihitung dengan pandas; analisis memakai hasil DS | Angka dihitung kode tanpa pandas ([`app/fakta.py`](../app/fakta.py), [`app/jawab_penjualan.py`](../app/jawab_penjualan.py)), termasuk perbandingan periode; LLM hanya menulis kalimat |
| `GET /health` (4.1) | `status`, `model_intent` | Ditambah field `llm` (`aktif` atau `nonaktif`) |
| Kode error (4.4) | 400, 401, 500, 503 | Tetap. Ditambah `NOT_FOUND` (404) dan `METHOD_NOT_ALLOWED` (405) untuk path atau metode yang tidak ada, serta `HTTP_ERROR` untuk galat HTTP lain dari kerangka |
| Ringkasan `price_changes` (4.3) | Contoh `old_price` selalu berisi angka | `old_price` bernilai `null` untuk produk yang baru ditambahkan. Aturan ini sudah ada di kode sejak 24 Nov, tetapi belum tertulis di v0.3 |
| `/export/transactions` (6) | Tanpa parameter pembatalan | Parameter `include_cancelled` (bawaan `false`): transaksi yang dibatalkan tidak ikut, kecuali diminta |
| Model intent belum siap (4.4) | 503 `MODEL_UNAVAILABLE` | Kode ini tetap ada di kontrak, tetapi layanan tidak mengirimnya di luar skenario uji `unavailable`. Bila file model tidak ada, layanan memakai aturan kata kunci (`model_intent: stub`); bila label model tidak cocok dengan kontrak, layanan menolak menyala |
| Harga tidak masuk akal (4.4) | 200, `reply` meminta klarifikasi | Harga yang tidak dikenali (misalnya Rp18,500) dijawab dengan pertanyaan klarifikasi. Perubahan lebih dari 50% tetap menghasilkan `price_proposal`, ditambah peringatan agar owner memeriksa angkanya |

## 1. Gambaran arsitektur

Semua pesan owner, baik dari dasbor web maupun Telegram, masuk lewat Express. Express meneruskannya ke layanan AI.
Layanan AI mengambil data dari endpoint `/export/*` milik Express, menghitung angkanya dengan kode, lalu meminta LLM
merangkai kalimat. Dasbor tidak pernah memanggil layanan AI secara langsung.

| Komponen | Pemilik | Tugas |
|---|---|---|
| Dasbor (React) | Iqbal | Menampilkan chat dan kartu ringkasan. Hanya memanggil Express |
| Express (`/api/v1`) | Ammar | Login owner, riwayat chat, meneruskan ke layanan AI, jawaban cadangan, cache ringkasan |
| Layanan AI (FastAPI) | Septian | Kontrak, pemeriksaan kunci, klien data, klien LLM, ringkasan, perakitan response |
| Model intent, entitas, RAG, pengarahan intent | Rafiq | AE-1 dan AE-4, dipasang di dalam layanan AI |
| Express `/export/*` | Afriansyah, Ammar | Sumber data produk, transaksi, dan riwayat harga |
| LLM eksternal | Penyedia luar | Merangkai kalimat dari fakta yang sudah disiapkan |

### Perjalanan satu pesan chat

1. Owner mengetik di dasbor. Dasbor memanggil `POST /api/v1/chat` di Express.
2. Express memeriksa login owner, mengambil 6 pesan terakhir sesi itu, menyimpan pesan baru ke riwayat, lalu memanggil
   `POST /v1/chat` di layanan AI dengan header `X-Internal-Key`.
3. Model intent menebak maksud pesan. Pengambil entitas membaca detail seperti produk, harga, periode, dan cabang.
4. Jalur per intent mengambil data dari `/export/*` (dan RAG untuk mencari produk atau panduan), lalu kode menghitung
   faktanya.
5. LLM merangkai fakta menjadi kalimat. Kalau LLM gagal, template menyusun kalimat dari fakta yang sama dan menandai
   `fallback: true`.
6. Layanan AI membungkus hasil dengan amplop `{ success, data }` dan mengirimnya ke Express.
7. Express menyimpan jawaban ke riwayat. Dasbor menampilkannya: `reply` menjadi gelembung chat, `action` menjadi kartu
   pratinjau, `sources` menjadi baris sumber.

Ringkasan dasbor memakai alur yang sama tanpa langkah 3: dasbor memanggil `GET /api/v1/summaries`. Express memeriksa
cache dulu; kalau tidak ada, permintaan diteruskan ke `GET /v1/summaries`.

## 2. Keputusan desain dan alasannya

| Keputusan | Alasan |
|---|---|
| Semua kanal masuk lewat Express | Kunci tetap aman di server, login dan riwayat diurus di satu tempat, dan Express bisa memberi jawaban cadangan saat layanan AI bermasalah (syarat FS-5) |
| Chat cukup satu endpoint | Memahami maksud pesan adalah tugas model intent di layanan AI, bukan tugas Express |
| Layanan AI tidak menyimpan state | Riwayat chat milik Express (satu data, satu pemilik). Layanan AI jadi mudah diuji dan diganti |
| Cache ringkasan cukup di Express | Express sudah menyimpannya (PR #4). Cache kedua di layanan AI hanya menambah tempat data bisa basi, dan bertentangan dengan prinsip layanan AI tanpa state |
| AI tidak pernah mengubah harga | Harga tersimpan setelah owner mengonfirmasi di pratinjau (FS-4), sehingga riwayat dan pembatalan harga tetap berjalan, dan permintaan yang terkirim dua kali tidak merusak data |
| Angka dihitung kode, LLM hanya menulis | Angka bisa dicek, dan template cadangan memakai fakta yang sama saat LLM gagal |
| RAG hanya untuk menemukan produk | Harga dan stok selalu diambil dari data terbaru supaya tidak basi |
| Masalah LLM atau data dijawab dengan `fallback`, bukan error | Owner tetap mendapat jawaban yang berguna |
| Chatbot hanya untuk owner | Sesuai dataset intent. Request tidak perlu field `role` |
| Cabang disebut berarti disaring; tidak disebut berarti digabung plus rincian per cabang | Default yang paling berguna untuk dua cabang, tanpa perlu bertanya balik |
| Webhook Telegram ada di Express | Satu jalur dengan chat web: riwayat, kunci, dan jawaban cadangan tidak ditulis dua kali |
| Sengaja tidak dimasukkan: `language`, `owner_name`, `role`, parameter `branch` dan `from`/`to` di ringkasan | Belum ada kebutuhan nyata (prinsip YAGNI). Field opsional bisa ditambah nanti tanpa merusak kontrak |

## 3. Aturan global

### 3.1 Kunci akses

| Kunci | Dikirim oleh | Diperiksa oleh | Dibuat oleh |
|---|---|---|---|
| `X-Internal-Key` | Express, saat memanggil layanan AI | Layanan AI | Septian |
| `X-Service-Key` | Layanan AI, saat memanggil `/export/*` | Express | Ammar |

- Kunci disimpan di environment variable, tidak pernah di repo maupun front-end, dan dibagikan lewat chat pribadi.
  Kalau bocor, langsung diganti.
- `/health` sengaja terbuka tanpa kunci (dipakai Render), jadi isinya tidak boleh rahasia.
- CORS tidak diaktifkan di layanan AI, karena layanan ini hanya dipanggil server Express.

### 3.2 Format data

| Hal | Aturan |
|---|---|
| Respons sukses | `{ "success": true, "data": { ... } }` |
| Respons gagal | `{ "success": false, "error": { "code", "message", "details"? } }` |
| Nama field | snake_case |
| Harga | Bilangan bulat rupiah |
| Waktu | ISO 8601 dengan zona waktu. Periode dihitung dalam WIB (+07:00) |
| Versi | Di URL: `/v1` |

### 3.3 Batas waktu

| Panggilan | Batas |
|---|---|
| Express menunggu layanan AI | 15 detik |
| Layanan AI mengambil data dari `/export/*` | 5 detik |
| Layanan AI menunggu LLM | 8 detik |
| Cadangan untuk menyusun dan mengirim jawaban | 2 detik |

Rumusnya: **batas LLM = batas Express − ambil data − cadangan = 15 − 5 − 2 = 8 detik**. Batas di dalam harus selalu
lebih pendek dari batas di luarnya. Kalau tidak, Express sudah menyerah sementara layanan AI masih menunggu LLM: owner
hanya mendapat pesan umum, padahal kuota LLM tetap terpakai. Kalau batas Express diubah, batas LLM dihitung ulang
dengan rumus yang sama.

Batas 15 detik berlaku untuk chat dan ringkasan, dan sudah diterapkan di `aiClient.js` (`timeoutMs = 15_000`). Apa
yang dilakukan Express saat batas ini terlewati ada di 5.1.

> Render versi gratis "tidur" saat lama tidak dipakai, dan permintaan pertama bisa butuh hampir satu menit. Panggil
> `/health` beberapa menit sebelum demo.

### 3.4 Coba ulang (retry)

| Hasil panggilan | Coba ulang? |
|---|---|
| Timeout, error 5xx, atau 429 | Ya, maksimal 1 kali dengan jeda singkat |
| Error 4xx lainnya (400, 401) | Tidak. Request yang salah akan tetap salah |

- Layanan AI mengulang panggilan `/export/*` sekali. Aman, karena GET hanya membaca.
- Express tidak mengulang `/v1/chat`, supaya kuota LLM tidak terbuang. Owner bisa mengirim ulang sendiri. Sudah
  diterapkan: `aiClient.js` hanya memanggil satu kali.

### 3.5 Perubahan kontrak

| Perubahan | Contoh | Status |
|---|---|---|
| Menambah field atau parameter opsional | Menambah `by_branch` | Aman |
| Menambah nilai baru ke daftar | Intent baru | Hampir aman; cek dulu kode pembacanya |
| Mengganti nama atau menghapus field | `reply` menjadi `answer` | Merusak |
| Mengubah tipe atau arti | Harga dalam ribuan | Merusak |
| Field opsional menjadi wajib | `history` wajib diisi | Merusak |

Perubahan yang merusak harus disepakati bersama dan, sesuai aturan di repo, lewat versi baru (`/v2`).

### 3.6 Jejak dan log

- Setiap baris log layanan AI mencatat jejak permintaan: `session_id` untuk chat dan `ringkasan-<type>-<period>` untuk
  ringkasan, sehingga laporan error dari Express bisa ditelusuri.
- API key dan kunci tidak pernah dicatat. Isi pesan owner juga tidak dicatat di log layanan AI.

## 4. Endpoint layanan AI

### 4.1 GET /health

```
{ "success": true, "data": { "status": "ok", "model_intent": "loaded", "llm": "aktif" } }
```

`model_intent` bernilai `loaded` bila model intent sudah dimuat, dan `stub` bila file model tidak ada (layanan memakai
aturan kata kunci). Field `llm` ditambahkan sesudah v0.3: `aktif` bila kunci LLM terpasang.

### 4.2 POST /v1/chat

#### Request

| Field | Aturan | Keterangan |
|---|---|---|
| `message` | Teks, wajib, 1–500 karakter | Pesan owner. Pesan berisi spasi saja dianggap kosong |
| `session_id` | UUID, wajib | Dibuat Express, satu per percakapan. Dipakai sebagai jejak di log |
| `channel` | `web` atau `telegram`; default `web` | Menentukan format jawaban, karena Telegram tidak bisa menampilkan kartu |
| `history` | Daftar `{ role, content }`; maksimal 6 | Urut terlama ke terbaru, **tidak** termasuk pesan saat ini. `role` bernilai `user` atau `assistant`; `content` 1–2000 karakter |

```
{
  "message": "yang paling laris apa?",
  "session_id": "3f6c2a10-8b1e-4c7a-9e52-0d4f1a7b9c11",
  "channel": "web",
  "history": [
    { "role": "user", "content": "berapa penjualan kemarin?" },
    { "role": "assistant", "content": "Kemarin terjual 142 item senilai Rp3.100.000." }
  ]
}
```

#### Response

| Field | Aturan | Dipakai oleh dan untuk |
|---|---|---|
| `intent` | Salah satu dari 6 label | Disimpan di riwayat; bahan evaluasi model intent |
| `confidence` | Angka 0–1 | Bahan evaluasi model |
| `reply` | Teks biasa tanpa format tebal/miring, maksimal 1000 karakter, boleh baris baru | Gelembung chat di dasbor dan Telegram; disimpan di riwayat |
| `action` | `null`, `price_proposal`, atau `price_revert` | Kartu "Buka pratinjau" di dasbor |
| `sources` | Daftar `{ type, id, title }`; `[]` bila kosong | Baris "Sumber" di dasbor (syarat AE-4) |
| `fallback` | `true` atau `false` | `true` berarti jawaban dari template karena LLM atau data bermasalah. Dicatat Express untuk pemantauan |

Semua field selalu ada. Yang kosong bernilai `null` atau `[]`, supaya kode pembaca cukup mengecek isinya.
`sources.type` bernilai `product` (id berisi SKU) atau `guide` (id berisi ID dokumen panduan).

#### Daftar intent

| Label | Arti | Diarahkan ke |
|---|---|---|
| `tanya_produk` | Harga, stok, atau info produk saat ini | RAG untuk menemukan produk, lalu data produk terbaru |
| `ubah_harga` | Perintah mengubah atau membatalkan harga produk | Usulan `price_proposal` atau `price_revert` |
| `cek_penjualan` | Angka penjualan dan riwayat | Data transaksi atau riwayat harga, dihitung dengan pandas |
| `analisis_bisnis` | Penjelasan, saran, atau prediksi | LLM dan hasil analisis DS |
| `tanya_panduan` | Cara memakai aplikasi | RAG atas dokumen panduan/FAQ |
| `di_luar_konteks` | Di luar urusan toko | Ditolak dengan sopan |

Label mengikuti dataset intent buatan tim Data Science dan harus sama persis dengan model intent. Kolom "Diarahkan ke"
yang berubah sesudah v0.3 tercatat di [Perubahan sesudah v0.3](#perubahan-sesudah-v03).

#### Isi action

| Jenis | Field | Kegunaan |
|---|---|---|
| `price_proposal` | `product_id`, `sku`, `name`, `old_price`, `new_price` | Mengisi pratinjau ubah harga. `old_price` dipakai untuk memberi peringatan bila harga sudah berubah sejak usulan dibuat |
| `price_revert` | `history_id`, `product_id`, `sku`, `name`, `current_price`, `revert_to_price` | Mengisi pratinjau pembatalan lewat `POST /api/v1/price-history/{history_id}/revert` |

> AI tidak pernah mengubah harga. Harga baru tersimpan hanya setelah owner menekan simpan di pratinjau (FS-4).

```
{
  "success": true,
  "data": {
    "intent": "ubah_harga",
    "confidence": 0.9,
    "reply": "Saya siapkan perubahan harga Gula pasir 1 kg jadi Rp18.000.",
    "action": {
      "type": "price_proposal",
      "product_id": "9b1e4c7a-2f3d-4e5a-8b6c-1d2e3f4a5b6c",
      "sku": "GLA-1KG",
      "name": "Gula pasir 1 kg",
      "old_price": 17500,
      "new_price": 18000
    },
    "sources": [],
    "fallback": false
  }
}
```

### 4.3 GET /v1/summaries

| Parameter | Aturan | Keterangan |
|---|---|---|
| `type` | `sales` atau `price_changes`; wajib | Dua kartu terpisah di dasbor, sehingga bisa gagal sendiri-sendiri |
| `period` | Nama periode; default `kemarin` | Hanya periode yang sudah lewat. Periode ke depan termasuk `analisis_bisnis` |

#### Nilai periode

| Nilai | Rentang waktu (WIB) |
|---|---|
| `hari_ini` | Pukul 00.00 hari ini sampai sekarang |
| `kemarin` | Pukul 00.00 sampai 23.59.59,999 kemarin |
| `7_hari_terakhir` | 6 hari lalu pukul 00.00 sampai sekarang (termasuk hari ini) |
| `minggu_ini` | Senin pukul 00.00 sampai sekarang |
| `minggu_lalu` | Senin sampai Minggu pekan lalu |
| `bulan_ini` | Tanggal 1 sampai sekarang |
| `bulan_lalu` | Tanggal 1 sampai akhir bulan lalu |

Nilai ini sama dengan kolom `periode` di dataset intent, sehingga satu fungsi dipakai bersama oleh ringkasan dan chat
`cek_penjualan`. Server memakai UTC, jadi periode wajib dihitung dalam WIB. Awal dan akhir periode sama-sama inklusif.

#### Response

| Field | Isi | Dipakai untuk |
|---|---|---|
| `type`, `period` | Jenis ringkasan, serta `name`, `from`, `to` yang sudah dihitung | Judul kartu, misalnya "Ringkasan kemarin (23 Nov)" |
| `facts` | Angka terstruktur; `null` bila data belum bisa diambil | Kotak angka di dasbor; pencocokan angka oleh DS |
| `text` | Kalimat ringkasan | Isi kartu |
| `fallback` | `true` bila teks dari template | Pemantauan di Express |
| `generated_at` | Waktu ringkasan dibuat | Keterangan "diperbarui pukul ..." |

Bentuk `facts` untuk `sales`:

```
{
  "transactions": 87,
  "total_items": 142,
  "revenue": 3100000,
  "revenue_change_pct": 8.2,
  "top_products": [
    { "sku": "RKK-A", "name": "Rokok contoh A (12 batang)", "qty": 38 }
  ],
  "by_branch": {
    "alfiamart1": { "revenue": 1900000, "total_items": 85 },
    "alfiamart2": { "revenue": 1200000, "total_items": 57 }
  }
}
```

Bentuk `facts` untuk `price_changes`, tanpa rincian cabang karena harga sama di semua cabang:

```
{
  "changes_count": 2,
  "items": [
    { "sku": "GLA-1KG", "name": "Gula pasir 1 kg", "old_price": 17500,
      "new_price": 18000, "changed_at": "2026-11-23T09:15:00+07:00" },
    { "sku": "TLR-1KG", "name": "Telur ayam 1 kg", "old_price": 29000,
      "new_price": 30000, "changed_at": "2026-11-23T09:15:00+07:00" }
  ]
}
```

#### Cache ringkasan

Cache **hanya disimpan Express**, bukan layanan AI. Layanan AI selalu menghitung ulang setiap kali dipanggil. Aturan
yang sudah diterapkan di `summaryCache.js`:

| Periode | Lama disimpan | Alasan |
|---|---|---|
| `kemarin` | 1 jam | Transaksi kasir yang dibuat saat offline bisa baru masuk ke server keesokan harinya |
| `hari_ini` | 10 menit | Angka hari ini terus bertambah |
| Periode lain | Tidak disimpan | Jarang dibuka, jadi cache tidak banyak menghemat |

Hasil hanya disimpan bila normal: layanan AI menjawab, `fallback` bernilai `false`, dan `facts` tidak `null`. Jawaban
cadangan tidak pernah disimpan, supaya gangguan sesaat tidak "tertahan" sampai satu jam. Express menambahkan
`meta: { cached }` di balasan ke dasbor.

### 4.4 Error dan gangguan

Aturannya: error hanya dipakai saat layanan tidak bisa bekerja sama sekali. Masalah yang masih bisa disiasati dijawab
dengan 200 dan `fallback: true`.

| Situasi | Respons layanan AI | Yang dilakukan Express |
|---|---|---|
| Produk tidak ditemukan, atau harga tidak masuk akal | 200, `reply` meminta klarifikasi | Tampilkan `reply` |
| Pertanyaan di luar konteks | 200, `reply` menolak dengan sopan | Tampilkan `reply` |
| Model ragu (`confidence` rendah) | 200, `reply` meminta owner memperjelas | Tampilkan `reply` |
| LLM lambat atau kuota habis | 200, `fallback: true`, `reply` template berisi angka | Tampilkan `reply` |
| Data `/export/*` gagal diambil | 200, `fallback: true`, tanpa angka; ringkasan `facts: null` | Tampilkan teks; sembunyikan kotak angka |
| Request tidak sesuai kontrak | 400 `VALIDATION_ERROR` | Bug di Express: catat di log, tampilkan pesan "gangguan" |
| `X-Internal-Key` salah atau tidak ada | 401 `UNAUTHORIZED` | Salah konfigurasi: catat di log, tampilkan pesan "gangguan" |
| Model intent belum siap | 503 `MODEL_UNAVAILABLE` | Tampilkan pesan "belum siap" |
| Bug tak terduga | 500 `INTERNAL_ERROR` | Tampilkan pesan "gangguan", catat di log |
| Balasan bukan JSON atau tidak berbentuk amplop | – | Tampilkan pesan "gangguan", catat di log |
| Tidak menjawab dalam 15 detik | Tidak ada respons | Tampilkan pesan "lambat" |
| Layanan AI mati atau sedang tidur | Koneksi gagal | Tampilkan pesan "belum siap" |

`message` pada error ditujukan untuk developer (dibaca di log), bukan untuk owner, dan tidak berisi detail internal.
Teks yang dilihat owner ditentukan Express dan tercantum di 5.1.

## 5. Sisi Express

### 5.1 Batas waktu dan jawaban cadangan

Sudah diterapkan di PR #4 (di-merge ke `development` 27 November 2026).

1. Express menunggu layanan AI maksimal **15 detik**, untuk chat maupun ringkasan.
2. Express **tidak mengulang** permintaan. Satu kali gagal langsung dijawab dengan pesan cadangan; owner bisa mengirim
   ulang sendiri.
3. Dalam semua kondisi gagal, Express tetap membalas dasbor dengan `success: true`, `fallback: true`, dan pesan
   cadangan sebagai `reply` (chat) atau `text` (ringkasan), supaya tampilan dasbor tidak rusak.

| Kondisi | Kelompok | Pesan untuk owner (teks yang dipakai Express) |
|---|---|---|
| Lewat 15 detik | lambat (`AI_TIMEOUT`) | "Jawaban membutuhkan waktu lebih lama dari biasanya. Coba kirim ulang pesan Anda." |
| 503, atau koneksi gagal (layanan mati atau sedang tidur) | belum siap (`AI_UNAVAILABLE`) | "Layanan AI belum siap. Silakan coba lagi beberapa saat." |
| Status gagal selain 503 (antara lain 400, 401, 404, 405, 500), balasan bukan JSON, atau tidak berbentuk amplop | gangguan (`AI_ERROR`) | "Layanan AI sedang mengalami gangguan. Anda dapat melanjutkan penggunaan aplikasi." |

#### Lokasi kode

| File | Isi |
|---|---|
| [`backend/src/services/aiClient.js`](../../backend/src/services/aiClient.js) | `createAiClient()` beserta `askAiChat()` dan `getAiSummaries()`. Batas waktu memakai `AbortController`; header `X-Stub-Scenario` dikirim bila `AI_STUB_SCENARIO` terisi |
| `backend/src/config.js` | `AI_SERVICE_URL` dan `AI_INTERNAL_KEY` **wajib**: backend menolak menyala bila kosong. URL juga diperiksa formatnya |
| `backend/.env.example` | `AI_SERVICE_URL`, `AI_INTERNAL_KEY` (sama dengan `INTERNAL_API_KEY` di `ai-service/.env`), `AI_STUB_SCENARIO` (kosongkan kecuali saat pengujian) |

#### Pengujian bersama

Jalankan layanan AI dengan `STUB_SCENARIOS=true`, isi `AI_STUB_SCENARIO` di `.env` backend, lalu panggil endpoint
Express. `AI_STUB_SCENARIO` dibaca saat Express dinyalakan, jadi **restart Express setiap ganti skenario**.

| Nilai `AI_STUB_SCENARIO` | Chat (`POST /api/v1/chat`) | Ringkasan (`GET /api/v1/summaries`) |
|---|---|---|
| Kosong | Jawaban normal, `fallback: false` | Ringkasan normal. Untuk `kemarin` dan `hari_ini`, panggilan kedua bernilai `meta.cached: true` |
| `fallback` | Jawaban template, `fallback: true` | Teks template, `fallback: true`, tidak disimpan di cache |
| `no_data` | Pertanyaan yang butuh data dijawab tanpa angka, `fallback: true` | `facts: null`, tidak disimpan di cache |
| `slow` | Setelah 15 detik: pesan "lambat" | Setelah 15 detik: pesan "lambat" |
| `unavailable` | Pesan "belum siap" | Pesan "belum siap" |
| `crash` | Pesan "gangguan" | Pesan "gangguan" |
| Layanan AI dimatikan | Pesan "belum siap" | Pesan "belum siap" |

Skenario uji ini hanya aktif bila `STUB_SCENARIOS=true`. Di server publik nilainya `false`.

### 5.2 Endpoint dan tabel yang dibuat Express

| Bagian | Rincian |
|---|---|
| `POST /api/v1/chat` | Khusus owner. Body `{ message, session_id, channel }` dengan aturan yang sama seperti 4.2. Balasan: `{ success, data: { session_id, intent, confidence, reply, action, sources, fallback } }`, selalu 200 meskipun layanan AI gagal |
| `GET /api/v1/chat/sessions/{session_id}` | Semua pesan dalam satu sesi, urut terlama ke terbaru. Owner hanya bisa membuka sesinya sendiri |
| `GET /api/v1/summaries` | Parameter `type` dan `period` (default `kemarin`), divalidasi sama seperti 4.3. Balasan: `{ success, data, meta: { cached } }` |
| Pengiriman `history` | 6 pesan terakhir sesi itu, urut terlama ke terbaru, diambil **sebelum** pesan baru disimpan, jadi pesan saat ini tidak ikut. Sesuai 4.2 |
| Tabel `chat_sessions` | `id` (UUID), `owner_id`, `created_at`, `updated_at` |
| Tabel `chat_messages` | `id` (BIGSERIAL, urutan pesan), `session_id`, `role`, `content`, `intent` (boleh `NULL`), `confidence` (0–1 atau `NULL`), `action`, `sources`, `fallback`, `created_at` |

Definisi tabel ada di [`db/schema.sql`](../../db/schema.sql).

## 6. Data dari Express untuk layanan AI

Keadaan 19 Desember 2026, dicocokkan dengan
[`backend/src/routes/exports.js`](../../backend/src/routes/exports.js). Akses dengan header `X-Service-Key` (atau
login owner). `transactions` dan `price-history` membalas `{ success, data, meta: { page, limit, total } }`, sedangkan
`products` tanpa paginasi (`meta: { total }`).

| Endpoint | Parameter | Isi satu baris |
|---|---|---|
| `GET /export/products` | – | `id`, `sku`, `name`, `category`, `unit`, `price`, `stock`, `stock_alfiamart1`, `stock_alfiamart2`, `is_active`, `updated_at`. Layanan AI hanya memakai produk dengan `is_active` bernilai `true` |
| `GET /export/transactions` | `from`, `to` (ISO 8601), `page` (bawaan 1), `limit` (1–5000, bawaan 1000), `include_cancelled` (bawaan `false`) | Satu item transaksi: `transaction_id`, `occurred_at`, `payment_method`, `cashier_id`, `cashier_name`, `branch`, `cancelled_at`, `cancelled_by`, `product_id`, `sku`, `product_name`, `category`, `unit_price`, `qty`, `subtotal` |
| `GET /export/price-history` | `from`, `to`, `page`, `limit` | `id`, `product_id`, `sku`, `name`, `old_price`, `new_price`, `source`, `reverted`, `changed_by`, `changed_at` |

Cara layanan AI memakai data ini (batas waktu, percobaan ulang, dan pengambilan berhalaman) dijelaskan di
[README layanan AI](../README.md).