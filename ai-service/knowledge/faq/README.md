# Panduan SRC Alfiamart

Halaman ini berisi tanya-jawab cara memakai aplikasi SRC Alfiamart; pilih topik di bawah untuk membaca jawabannya.

1. [Akun dan login](01-akun-dan-login.md)
2. [Produk dan harga](02-produk-dan-harga.md)
3. [Riwayat dan pembatalan perubahan harga](03-riwayat-harga.md)
4. [Impor produk dari CSV](04-impor-csv.md)
5. [Kasir POS](05-kasir.md)
6. [Mode offline kasir](06-mode-offline.md)
7. [Riwayat transaksi](07-riwayat-transaksi.md)
8. [Katalog pelanggan, Kelola Katalog, dan Ketersediaan Stok](08-katalog-dan-stok.md)
9. [Asisten AI](09-asisten-ai.md)
10. [Ketentuan menulis pertanyaan dan perintah di Asisten AI](10-cara-bertanya-ke-asisten.md)

---

## Catatan untuk pengembang

Folder ini adalah basis pengetahuan FAQ aplikasi untuk RAG chatbot.

> **STATUS: sudah dibaca tim FS; semua bagian yang menunggu pemeriksaan sudah dipastikan dari kode yang ter-deploy
> (`origin/main` commit `8c6ee3b`, 18 Des 2026; sebelumnya `677b8b3`), ditambah tanya-jawab pembayaran, struk, scan
> barcode, SKU, dan lupa kata sandi. Index RAG sudah dibuat ulang untuk isi ini.** Isi disusun dari kode dan README
> di repo (`frontend/src`, `backend/src`, `README.md`). Chatbot akan menjawab persis sesuai isi file ini, jadi setiap
> bagian perlu dicek oleh pemilik fiturnya sebelum RAG dinyalakan (`RAG_ENABLED=true`).

File di folder ini dibaca oleh layanan AI untuk menjawab intent `tanya_panduan` ("gimana cara impor CSV?",
"status gagal di kasir artinya apa?").

### Format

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
- `README.md` ini tidak ikut di-index (dilewati `baca_potongan` di `app/rag.py`), jadi judul di file ini tidak menjadi
  potongan. Halaman ini juga menjadi halaman FAQ untuk owner (`FAQ_URL` menunjuk ke folder ini di GitHub): bila
  menambah file FAQ, tambahkan tautannya ke daftar topik di atas.

### Pemeriksaan

| File | Isi | Pemeriksa | Status |
|---|---|---|---|
| `01-akun-dan-login.md` | Login, sesi, kelola akun, lupa kata sandi, dashboard analitik | Ammar | Diperiksa; menu dashboard dipastikan dari kode (17 Des); tambahan "Bagaimana kalau lupa kata sandi?" disusun dari kode (`Login.jsx`, `Akun.jsx`, `routes/auth.js`, `routes/users.js`; 18 Des) belum diperiksa |
| `02-produk-dan-harga.md` | Tambah, ubah, hapus, nonaktifkan produk, aturan harga, SKU / barcode | Afriansyah | Diperiksa; status nonaktif dan Hapus diperbarui dari kode (17 Des); tambahan SKU belum diperiksa |
| `03-riwayat-harga.md` | Riwayat dan pembatalan perubahan harga | Afriansyah | Diperiksa |
| `04-impor-csv.md` | Impor produk dari CSV | Afriansyah | Diperiksa |
| `05-kasir.md` | Mencatat transaksi di Kasir POS, pembayaran, struk, scan barcode | Ammar | Diperiksa; jawaban lama disesuaikan dengan `677b8b3`; tambahan pembayaran, struk, dan scan barcode (17 Des) belum diperiksa; tombol Simpan di Kelola Transaksi dan perbesar gambar QRIS disesuaikan dengan `8c6ee3b` (18 Des) belum diperiksa |
| `06-mode-offline.md` | Kasir saat internet putus, status antrean | Ammar, Iqbal | Diperiksa |
| `07-riwayat-transaksi.md` | Melihat, mengubah, membatalkan transaksi, cetak ulang struk | Iqbal | Diperiksa; jawaban lama disesuaikan dengan `677b8b3`; tambahan cetak ulang struk (17 Des) belum diperiksa |
| `08-katalog-dan-stok.md` | Katalog pelanggan, Kelola Katalog, Ketersediaan Stok | Iqbal | Diperiksa; fungsi Kelola Katalog dipastikan dari kode (17 Des) |
| `09-asisten-ai.md` | Memakai chatbot dan usulan harga | Rafiq | Diperiksa; teks kartu usulan dipastikan dari kode (17 Des) |
| `10-cara-bertanya-ke-asisten.md` | Ketentuan menulis pertanyaan dan perintah di chatbot | Rafiq | Baru, sesuai permintaan FS |
