# Basis pengetahuan FAQ aplikasi (untuk RAG chatbot)

> **STATUS: sudah dibaca tim FS; semua bagian yang menunggu pemeriksaan sudah dipastikan dari kode yang ter-deploy
> (`origin/main` commit `677b8b3`, 17 Des 2026), ditambah tanya-jawab pembayaran, struk, scan barcode, dan SKU.
> Index RAG belum dibuat ulang untuk isi ini.** Isi disusun dari kode dan README di repo (`frontend/src`, `backend/src`, `README.md`). Chatbot akan
> menjawab persis sesuai isi file ini, jadi setiap bagian perlu dicek oleh pemilik fiturnya sebelum RAG dinyalakan
> (`RAG_ENABLED=true`).

File di folder ini dibaca oleh layanan AI untuk menjawab intent `tanya_panduan` ("gimana cara impor CSV?",
"status gagal di kasir artinya apa?").

## Format

- Satu file per kelompok fitur.
- Setiap pertanyaan ditulis sebagai judul `## ...`. Isi di bawahnya sampai judul berikutnya adalah satu potongan
  yang dicari dan dibaca chatbot. Tulis jawabannya lengkap dan singkat (2–6 kalimat), karena potongan dibaca
  sendiri-sendiri, tanpa konteks potongan lain.
- Baris yang diawali `Sumber:` hanya untuk pemeriksa (lokasi kode atau README asal informasinya).
  Baris itu tidak dikirim ke model.
- Hal yang belum pasti dari kode tidak ditulis sebagai jawaban. Catat sebagai pertanyaan untuk pemilik fiturnya, lalu
  tulis di sini setelah dipastikan.
- Setelah isi diubah, buat ulang index RAG dengan `python training/bangun_index_faq.py` (dari folder `ai-service`), lalu
  commit file `.md` dan `knowledge/faq_index.npz` bersamaan. Tanpa itu, RAG otomatis nonaktif karena isinya tidak cocok.

## Pemeriksaan

| File | Isi | Pemeriksa | Status |
|---|---|---|---|
| `01-akun-dan-login.md` | Login, sesi, kelola akun, dashboard analitik | Ammar | Diperiksa; menu dashboard dipastikan dari kode (17 Des) |
| `02-produk-dan-harga.md` | Tambah, ubah, hapus, nonaktifkan produk, aturan harga, SKU / barcode | Afriansyah | Diperiksa; status nonaktif dan Hapus diperbarui dari kode (17 Des); tambahan SKU belum diperiksa |
| `03-riwayat-harga.md` | Riwayat dan pembatalan perubahan harga | Afriansyah | Diperiksa |
| `04-impor-csv.md` | Impor produk dari CSV | Afriansyah | Diperiksa |
| `05-kasir.md` | Mencatat transaksi di Kasir POS, pembayaran, struk, scan barcode | Ammar | Diperiksa; jawaban lama disesuaikan dengan `677b8b3`; tambahan pembayaran, struk, dan scan barcode (17 Des) belum diperiksa |
| `06-mode-offline.md` | Kasir saat internet putus, status antrean | Ammar, Iqbal | Diperiksa |
| `07-riwayat-transaksi.md` | Melihat, mengubah, membatalkan transaksi, cetak ulang struk | Iqbal | Diperiksa; jawaban lama disesuaikan dengan `677b8b3`; tambahan cetak ulang struk (17 Des) belum diperiksa |
| `08-katalog-dan-stok.md` | Katalog pelanggan, Kelola Katalog, Ketersediaan Stok | Iqbal | Diperiksa; fungsi Kelola Katalog dipastikan dari kode (17 Des) |
| `09-asisten-ai.md` | Memakai chatbot dan usulan harga | Rafiq | Diperiksa; teks kartu usulan dipastikan dari kode (17 Des) |
| `10-cara-bertanya-ke-asisten.md` | Ketentuan menulis pertanyaan dan perintah di chatbot | Rafiq | Baru, sesuai permintaan FS |
