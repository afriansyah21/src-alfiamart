# Hasil uji keandalan LLM

Dibuat oleh `training/uji_keandalan_llm.py`. Setiap kali skrip dijalankan, hasilnya ditambahkan di bawah.

## 17 Des 2026 23.42-23.48 WIB

- Model: gemini-3.5-flash-lite, gemini-3.1-flash-lite, gemini-3.5-flash; n = 20 per model, jeda 1 detik.
- Pengaturan: LLM_THINKING=minimal, LLM_TIMEOUT_SECONDS=8, temperature 0.3 (dari kode), max_output_tokens 512.
- Isi: prompt ringkasan penjualan 1261 karakter (fakta karangan).
- Ulang-sekali untuk error server: belum ada (LLMClient.write tanpa percobaan ulang).

| Model | Berhasil | server | lambat | kuota | konfigurasi | jaringan | kosong | Diulang (berhasil) | Median (s) | P90 (s) | Maks (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| gemini-3.5-flash-lite | 65% (13/20) | 1 | 6 | 0 | 0 | 0 | 0 | 0 (0) | 1,57 | 7,63 | 7,85 |
| gemini-3.1-flash-lite | 60% (12/20) | 2 | 6 | 0 | 0 | 0 | 0 | 0 (0) | 1,79 | 2,65 | 3,96 |
| gemini-3.5-flash | 0% (0/20) | 2 | 17 | 1 | 0 | 0 | 0 | 0 (0) | - | - | - |

Waktu dihitung dari panggilan yang berhasil saja, termasuk percobaan kedua bila ada.

## 17 Des 2026 23.52-23.54 WIB

- Model: gemini-3.5-flash-lite; n = 20 per model, jeda 1 detik.
- Pengaturan: LLM_THINKING=minimal, LLM_TIMEOUT_SECONDS=8, temperature 0.3 (dari kode), max_output_tokens 512.
- Isi: prompt ringkasan penjualan 1261 karakter (fakta karangan).
- Ulang-sekali untuk error server: aktif, model percobaan kedua (kosong: model yang sama).

| Model | Berhasil | server | lambat | kuota | konfigurasi | jaringan | kosong | Diulang (berhasil) | Median (s) | P90 (s) | Maks (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| gemini-3.5-flash-lite | 85% (17/20) | 0 | 3 | 0 | 0 | 0 | 0 | 0 (0) | 2,44 | 7,03 | 7,32 |

Waktu dihitung dari panggilan yang berhasil saja, termasuk percobaan kedua bila ada.

## 18 Des 2026 03.00-03.02 WIB

- Mode pembanding: gemini-3.5-flash-lite. Permintaan berselang-seling tanpa hedging (LLM_HEDGE_SECONDS=0) dan dengan hedging (3,5 detik), satu klien Gemini untuk kedua mode; n = 30 per mode, jeda 1 detik.
- Pengaturan: LLM_THINKING=minimal, LLM_TIMEOUT_SECONDS=8, temperature 0.3 (dari kode), max_output_tokens 512.
- Isi: prompt ringkasan penjualan 1261 karakter (fakta karangan).
- Percobaan kedua (P2) memakai model gemini-3.1-flash-lite. Dimulai karena error server (sisa waktu minimal 2,5 detik) atau, bila hedging aktif, karena percobaan pertama (P1) belum selesai setelah LLM_HEDGE_SECONDS.

| Model / mode | Berhasil | server | lambat | kuota | konfigurasi | jaringan | kosong | P2 karena server | P2 karena lambat | Menang P1 | Menang P2 | Median (s) | P90 (s) | Maks (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| gemini-3.5-flash-lite, tanpa hedging | 60% (18/30) | 0 | 0 | 12 | 0 | 0 | 0 | 0 | 0 | 18 | 0 | 1,44 | 3,00 | 5,08 |
| gemini-3.5-flash-lite, hedging 3,5 s | 60% (18/30) | 0 | 0 | 12 | 0 | 0 | 0 | 0 | 2 | 16 | 2 | 1,05 | 2,45 | 4,78 |

Kategori adalah hasil akhir per panggilan (setelah percobaan kedua bila ada). Waktu dihitung dari panggilan yang berhasil saja, dari awal panggilan sampai jawaban dipakai.

Catatan (ditulis tangan): 12 kuota per mode adalah batas permintaan per menit, bukan kuota harian. Dengan jeda 1 detik,
kedua mode bersama-sama mengirim sekitar 20 permintaan per menit; satu permintaan kecil pukul 03.03 sudah berhasil lagi.
Hanya 18 panggilan per mode yang benar-benar menguji server, jadi pengukuran diulang dengan jeda 4 detik di bawah.

## 18 Des 2026 03.04-03.09 WIB

- Mode pembanding: gemini-3.5-flash-lite. Permintaan berselang-seling tanpa hedging (LLM_HEDGE_SECONDS=0) dan dengan hedging (3,5 detik), satu klien Gemini untuk kedua mode; n = 30 per mode, jeda 4 detik.
- Pengaturan: LLM_THINKING=minimal, LLM_TIMEOUT_SECONDS=8, temperature 0.3 (dari kode), max_output_tokens 512.
- Isi: prompt ringkasan penjualan 1261 karakter (fakta karangan).
- Percobaan kedua (P2) memakai model gemini-3.1-flash-lite. Dimulai karena error server (sisa waktu minimal 2,5 detik) atau, bila hedging aktif, karena percobaan pertama (P1) belum selesai setelah LLM_HEDGE_SECONDS.

| Model / mode | Berhasil | server | lambat | kuota | konfigurasi | jaringan | kosong | P2 karena server | P2 karena lambat | Menang P1 | Menang P2 | Median (s) | P90 (s) | Maks (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| gemini-3.5-flash-lite, tanpa hedging | 100% (30/30) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 30 | 0 | 1,32 | 2,95 | 6,34 |
| gemini-3.5-flash-lite, hedging 3,5 s | 100% (30/30) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 5 | 27 | 3 | 1,71 | 4,09 | 4,78 |

Kategori adalah hasil akhir per panggilan (setelah percobaan kedua bila ada). Waktu dihitung dari panggilan yang berhasil saja, dari awal panggilan sampai jawaban dipakai.

Catatan (ditulis tangan): pukul 03.04-03.09 server sepi. Tidak ada error server atau batas waktu di kedua mode, jadi
pengukuran ini belum bisa menunjukkan apakah hedging menyelamatkan panggilan yang lambat seperti pada 17 Des malam
(sekitar 30% kena batas 8 detik). Hedging berjalan 5 kali (17% panggilan) dan menang 3 kali; panggilan terlama turun
dari 6,34 ke 4,78 detik. Selisih median dan P90 antara kedua mode belum bisa dibedakan dari variasi acak pada n = 30.
Perlu diukur ulang pada jam sibuk (malam WIB).

