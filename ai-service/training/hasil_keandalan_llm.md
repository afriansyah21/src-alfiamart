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

