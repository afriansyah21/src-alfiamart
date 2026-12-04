"""Langkah 3: sengaja membuat Gemini gagal, lalu menjawab dengan template.

Jalankan dari folder ai-service:
    python eksperimen/langkah3_gagal.py
"""
import asyncio
import json
import os
import time

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

from contoh_data import ATURAN, FAKTA, template

load_dotenv()

KONTEN = "DATA:\n" + json.dumps(FAKTA, ensure_ascii=False) + "\n\nTulis ringkasan penjualan dari DATA di atas."


def klasifikasi(e: BaseException) -> str:
    """Kelompokkan error supaya log-nya jelas. Bagi owner, semuanya berujung ke template."""
    if isinstance(e, errors.APIError):  # Gemini sempat menjawab, tapi dengan error
        if e.code == 429:
            return "kuota"          # RESOURCE_EXHAUSTED: kuota per menit/hari habis
        if e.code in (400, 401, 403, 404):
            return "konfigurasi"    # kunci/model/parameter salah: developer harus memperbaiki
        return "server"             # 5xx: masalah di sisi Google
    # Batas waktu kita (asyncio.wait_for) melempar TimeoutError.
    # Pustaka HTTP internal SDK (httpx2) juga punya kelas ...Timeout, jadi cukup kenali dari namanya.
    if "Timeout" in type(e).__name__:
        return "lambat"
    return "jaringan"


async def tulis_ringkasan(api_key: str, model: str, batas_detik: float) -> tuple[str, str]:
    """Kembalikan (teks, kategori). Tidak pernah melempar error ke pemanggil."""
    client = genai.Client(api_key=api_key)  # tanpa timeout SDK (server menolak < 10 detik)
    try:
        r = await asyncio.wait_for(
            client.aio.models.generate_content(
                model=model,
                contents=KONTEN,
                config=types.GenerateContentConfig(system_instruction=ATURAN, temperature=0.3,
                                                   max_output_tokens=512),
            ),
            timeout=batas_detik,
        )
        teks = (r.text or "").strip()
        return (teks, "ok") if teks else (template(FAKTA), "kosong")
    except Exception as e:  # noqa: BLE001 - sengaja ditangkap semua: owner harus tetap dapat jawaban
        kategori = klasifikasi(e)
        print(f"   [log] {kategori}: {type(e).__name__} {getattr(e, 'code', '') or ''} {getattr(e, 'status', '') or ''}")
        return template(FAKTA), kategori
    finally:
        await client.aio.aclose()


async def main() -> None:
    kunci = os.environ["LLM_API_KEY"]
    model = os.environ["LLM_MODEL"]
    skenario = [
        ("Normal", kunci, model, 8),
        ("Model salah", kunci, "model-yang-tidak-ada", 8),
        ("Kunci salah", "kunci-palsu-123", model, 8),
        ("Terlalu lambat (batas 0,05 detik)", kunci, model, 0.05),
    ]
    for nama, k, m, batas in skenario:
        print(f"\n== {nama}")
        mulai = time.perf_counter()
        teks, kategori = await tulis_ringkasan(k, m, batas)
        print(f"   kategori: {kategori} | {time.perf_counter() - mulai:.2f} detik | fallback: {kategori != 'ok'}")
        print(f"   owner melihat: {teks}")


asyncio.run(main())
