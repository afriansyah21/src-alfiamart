# SRC Alfiamart — Sistem POS, Katalog, Analitik & Asisten AI (Tim A26-CS165)

Aplikasi web **Point of Sale (POS)**, manajemen inventaris multi-cabang (*Alfiamart 1* & *Alfiamart 2*), katalog publik, dasbor analitik bisnis, dan asisten AI untuk UMKM **SRC Alfiamart** (Kec. Adipala, Kab. Cilacap).

Dibangun oleh **Tim Capstone A26-CS165** sebagai solusi terintegrasi satu sumber data (*single source of truth*) yang menggabungkan **Full-Stack Web (PWA Offline-First)**, **Generative AI**, dan **Data Science**.

---

## Fitur Utama

### 1. Katalog Publik (Tanpa Login)
- Daftar produk, harga terbaru, dan ketersediaan stok per cabang (*Alfiamart 1* & *Alfiamart 2*).
- Carousel banner promo yang dikelola langsung oleh Owner dan tersimpan di database.
- Pencarian produk, filter kategori, detail produk, serta lokasi toko terintegrasi Google Maps.

### 2. Kasir POS (PWA & Offline-First)
- **Scan barcode** otomatis masuk ke keranjang tanpa klik input.
- **Metode pembayaran lengkap**:
  - **Tunai**: input nominal uang diterima, hitung kembalian otomatis, dan validasi nominal minimal.
  - **QRIS**: menampilkan QRIS toko dari database (dapat diperbesar ke tengah layar saat diklik).
  - **Transfer**: memilih rekening bank tujuan (lengkap dengan logo bank, nama pemilik, dan nomor rekening).
- **Mode Offline**: transaksi tetap tersimpan di `IndexedDB` saat internet terputus dan tersinkronisasi otomatis saat koneksi kembali.
- **Cetak Struk 58mm**: struk otomatis tercetak saat transaksi disimpan, dan bisa dicetak ulang dari Riwayat Transaksi.

### 3. Portal Owner
- **Kelola Katalog**: tambah, edit, hapus produk, kelola SKU/barcode, impor massal CSV, dan kelola banner promo.
- **Kelola Transaksi**: unggah foto QRIS serta tambah/edit/hapus rekening bank beserta logonya.
- **Riwayat Transaksi & Harga**: audit transaksi per cabang/metode bayar, edit/batalkan transaksi, riwayat perubahan harga, serta ekspor **CSV & PDF**.
- **Kelola Akun**: ubah username/password akun Owner dan Kasir cabang.
- **Asisten AI & Ringkasan Bisnis**: tanya jawab penjualan, stok, dan ringkasan performa toko berbasis **RAG + Intent Classification**.
- **Dasbor Analitik**: visualisasi tren penjualan dan indikator bisnis dari tim Data Science.

---

## Arsitektur & Struktur Repository

```text
.
├── frontend/          # React 19 + Vite + Tailwind CSS + Axios (PWA)
├── backend/           # Express.js + PostgreSQL (pg) + Joi + JWT
├── ai-service/        # FastAPI + Intent Model + RAG + LLM Client
├── data-science/      # Analisis data, wrangling, dan dasbor Streamlit
├── db/                # Skema PostgreSQL (schema.sql)
└── docs/              # Kontrak API (openapi.yaml) & dokumentasi desain
```

---

## Tech Stack

| Bagian | Teknologi |
|---|---|
| **Frontend** | React 19, Vite, Tailwind CSS, React Router, Axios, Lucide Icons, jsPDF, PapaParse |
| **Backend** | Node.js, Express.js, PostgreSQL (`pg`), Joi, JSON Web Token (JWT), bcryptjs |
| **Database** | PostgreSQL (Neon Cloud) |
| **AI Service** | Python, FastAPI, scikit-learn (Intent Classification), RAG |
| **Data Science** | Python, Pandas, Streamlit |
| **Deployment** | Vercel (Frontend & Backend), Neon (Database), Render/Streamlit Cloud |

---

## Menjalankan di Lokal

### 1. Database & Backend
```bash
cd backend
cp .env.example .env        # Sesuaikan DATABASE_URL, JWT_SECRET, CORS_ORIGIN, dll.
npm install
npm run db:init             # Membuat tabel di PostgreSQL
npm run db:seed             # Mengisi data contoh & akun awal
npm run dev                 # Berjalan di http://localhost:3000/api/v1
```
Jalankan kembali `npm run db:init` setelah memperbarui skema pada database yang sudah ada; migrasi skema dirancang aman untuk dijalankan ulang.

### 2. Frontend
```bash
cd frontend
cp .env.example .env        # Kosongkan VITE_API_URL saat dev lokal
npm install
npm run dev                 # Berjalan di http://localhost:5173
```

---

## Tim Pengembang (A26-CS165)

| Nama | Peran |
|---|---|
| **Afriansyah Maulana Rizki** | AI Full-Stack Developer |
| **Muhammad Iqbal Ramadhan** | AI Full-Stack Developer |
| **Ammar Ghofururochim** | AI Full-Stack Developer |
| **Rafiq Napriyanto** | Next-Gen AI Engineer |
| **Septian Eko Nugroho** | Next-Gen AI Engineer |
| **Muhammad Fadhillah** | Data Science Specialist |
