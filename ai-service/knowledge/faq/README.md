# Basis pengetahuan FAQ aplikasi (untuk RAG chatbot)

> **STATUS: sudah dibaca tim FS (catatan pertama diterapkan), tersisa beberapa bagian [cek FS].** Isi disusun dari kode dan README di repo (`frontend/src`, `backend/src`,
> `README.md`) per 9 Des 2026. Chatbot akan menjawab persis sesuai isi file ini, jadi setiap bagian perlu dicek oleh
> pemilik fiturnya sebelum RAG dinyalakan (`RAG_ENABLED=true`).

File di folder ini dibaca oleh layanan AI untuk menjawab intent `tanya_panduan` ("gimana cara impor CSV?",
"status gagal di kasir artinya apa?").

## Format

- Satu file per kelompok fitur.
- Setiap pertanyaan ditulis sebagai judul `## ...`. Isi di bawahnya sampai judul berikutnya adalah satu potongan
  yang dicari dan dibaca chatbot. Tulis jawabannya lengkap dan singkat (2–6 kalimat), karena potongan dibaca
  sendiri-sendiri, tanpa konteks potongan lain.
- Baris yang diawali `Sumber:` hanya untuk pemeriksa (lokasi kode atau README asal informasinya).
  Baris itu tidak dikirim ke model.
- Bagian yang ditandai **[cek FS]** berisi hal yang belum pasti dari kode. Mohon dipastikan atau dikoreksi.
- Setelah isi diubah, buat ulang index RAG dengan `python training/bangun_index_faq.py` (dari folder `ai-service`), lalu
  commit file `.md` dan `knowledge/faq_index.npz` bersamaan. Tanpa itu, RAG otomatis nonaktif karena isinya tidak cocok.

## Pemeriksaan

| File | Isi | Pemeriksa | Status |
|---|---|---|---|
| `01-akun-dan-login.md` | Login, sesi, kelola akun, dashboard analitik | Ammar | Diperiksa, tersisa nama menu dashboard |
| `02-produk-dan-harga.md` | Tambah, ubah, hapus, nonaktifkan produk, aturan harga | Afriansyah | Diperiksa, tersisa 1 kalimat |
| `03-riwayat-harga.md` | Riwayat dan pembatalan perubahan harga | Afriansyah | Diperiksa |
| `04-impor-csv.md` | Impor produk dari CSV | Afriansyah | Diperiksa |
| `05-kasir.md` | Mencatat transaksi di Kasir POS | Ammar | Diperiksa |
| `06-mode-offline.md` | Kasir saat internet putus, status antrean | Ammar, Iqbal | Diperiksa |
| `07-riwayat-transaksi.md` | Melihat, mengubah, membatalkan transaksi | Iqbal | Diperiksa |
| `08-katalog-dan-stok.md` | Katalog pelanggan, Kelola Katalog, Ketersediaan Stok | Iqbal | Tersisa fungsi Kelola Katalog |
| `09-asisten-ai.md` | Memakai chatbot dan usulan harga | Rafiq | Tersisa teks kartu usulan |
| `10-cara-bertanya-ke-asisten.md` | Ketentuan menulis pertanyaan dan perintah di chatbot | Rafiq | Baru, sesuai permintaan FS |
