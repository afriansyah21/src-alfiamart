# Eksperimen Gemini API

Latihan sebelum Gemini dipasang ke layanan AI. Tidak berisi kunci, jadi aman di-commit.

## Persiapan (sekali)

1. Taruh folder `eksperimen/` di dalam `ai-service/`.
2. Pasang SDK di venv `ai-service`:
   ```
   python -m pip install google-genai
   ```
3. Tambahkan ke `ai-service/.env` (file ini tidak boleh di-commit):
   ```
   LLM_API_KEY=<kunci dari Google AI Studio>
   LLM_MODEL=gemini-3.5-flash-lite
   LLM_THINKING=minimal
   ```

## Urutan latihan (jalankan dari folder `ai-service`)

| Langkah | Perintah | Yang dipelajari | Panggilan ke Gemini |
|---|---|---|---|
| 1 | `python eksperimen/langkah1_halo.py` | Panggilan pertama, waktu, dan token | 1 |
| 2 | `python eksperimen/langkah2_ringkasan.py` | Aturan (`system_instruction`), pengaturan, dan pemeriksaan otomatis | 3 |
| 3 | `python eksperimen/langkah3_gagal.py` | Jenis kegagalan dan jawaban template | ±2 yang sampai ke model |

## Kalau ada error

| Pesan | Artinya | Yang dilakukan |
|---|---|---|
| `KeyError: 'LLM_API_KEY'` | `.env` tidak terbaca | Jalankan dari folder `ai-service`, cek nama variabel |
| `404 NOT_FOUND` | ID model salah atau sudah dimatikan | Salin ID model terbaru dari AI Studio |
| `400` dengan kata "API key" | Kunci salah | Salin ulang kunci dari AI Studio |
| `400` dengan kata "think" | Model tidak menerima pengaturan thinking | Kosongkan `LLM_THINKING=` |
| `429 RESOURCE_EXHAUSTED` | Kuota per menit atau per hari habis | Tunggu (kuota harian reset ±14.00–15.00 WIB) |
