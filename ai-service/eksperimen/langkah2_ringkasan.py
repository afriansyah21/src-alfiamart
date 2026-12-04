"""Langkah 2: ringkasan penjualan dari FAKTA, dengan aturan dan pemeriksaan otomatis.

Jalankan dari folder ai-service:
    python eksperimen/langkah2_ringkasan.py
"""
import asyncio
import json
import os
import re
import time

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

from contoh_data import ATURAN, FAKTA

load_dotenv()

JUMLAH_PERCOBAAN = 3  # LLM bisa menjawab berbeda tiap kali, jadi uji lebih dari sekali
BATAS_DETIK = 8       # sesuai kontrak: batas LLM 8 detik

# PENTING: jangan isi http_options timeout di sini.
# SDK mengubahnya jadi header X-Server-Timeout, dan server Gemini menolak nilai < 10 detik.
# Batas 8 detik kita tegakkan sendiri dengan asyncio.wait_for (lihat panggil()).
client = genai.Client(api_key=os.environ["LLM_API_KEY"])
MODEL = os.environ["LLM_MODEL"]


def buat_config() -> types.GenerateContentConfig:
    config = types.GenerateContentConfig(
        system_instruction=ATURAN,  # aturan tetap
        temperature=0.3,            # rendah = kalimat lebih stabil, cocok untuk menyalin fakta
        max_output_tokens=512,      # rem: membatasi panjang jawaban dan biaya
    )
    level = os.getenv("LLM_THINKING", "minimal").strip()
    if level:  # tugas menulis ulang fakta tidak butuh "berpikir" panjang
        config.thinking_config = types.ThinkingConfig(thinking_level=level.upper())
    return config


async def panggil(konten: str) -> types.GenerateContentResponse:
    """Panggil Gemini (versi async: client.aio) dengan batas waktu milik kita sendiri."""
    return await asyncio.wait_for(
        client.aio.models.generate_content(model=MODEL, contents=konten, config=buat_config()),
        timeout=BATAS_DETIK,
    )


# --- Pemeriksaan otomatis: jangan percaya LLM begitu saja ---
POLA_ANGKA = re.compile(r"\d+(?:[.,]\d+)*")


def angka_di(teks: str) -> set[str]:
    return set(POLA_ANGKA.findall(teks))


ANGKA_FAKTA = angka_di(json.dumps(FAKTA, ensure_ascii=False))


def periksa(teks: str) -> list[str]:
    masalah = []
    asing = angka_di(teks) - ANGKA_FAKTA
    if asing:
        masalah.append(f"angka tidak ada di fakta: {sorted(asing)}")
    if re.search(r"[*_#]", teks):
        masalah.append("ada format markdown (*, _, #)")
    if len(teks) > 1000:
        masalah.append(f"terlalu panjang: {len(teks)} karakter")
    if not teks:
        masalah.append("jawaban kosong")
    return masalah


# DATA = bagian yang BERUBAH tiap panggilan -> dikirim sebagai contents
KONTEN = (
    "DATA:\n" + json.dumps(FAKTA, ensure_ascii=False, indent=2)
    + "\n\nTulis ringkasan penjualan dari DATA di atas."
)


async def main() -> None:
    for i in range(1, JUMLAH_PERCOBAAN + 1):
        print(f"\n===== Percobaan {i} =====")
        mulai = time.perf_counter()
        try:
            r = await panggil(KONTEN)
        except asyncio.TimeoutError:
            print(f"Gagal: lebih dari {BATAS_DETIK} detik (dipotong oleh kode kita)")
            continue
        except errors.ClientError as e:
            print(f"Gagal: {e.code} {e.status} - {e.message}")
            if e.code == 400 and "think" in str(e.message).lower():
                print("Petunjuk: model ini tidak menerima LLM_THINKING. Kosongkan LLM_THINKING= di .env lalu ulangi.")
            break
        durasi = time.perf_counter() - mulai

        teks = (r.text or "").strip()
        alasan = r.candidates[0].finish_reason if r.candidates else None
        u = r.usage_metadata
        print(teks)
        print(f"--- {durasi:.2f} detik | {len(teks)} karakter | token masuk {u.prompt_token_count}, "
              f"keluar {u.candidates_token_count}, berpikir {u.thoughts_token_count or 0} | selesai: {alasan}")

        masalah = periksa(teks)
        if alasan == types.FinishReason.MAX_TOKENS:
            masalah.append("terpotong karena max_output_tokens")
        print("Pemeriksaan:", "LULUS" if not masalah else "; ".join(masalah))

    await client.aio.aclose()


asyncio.run(main())
