"""Membuat index RAG FAQ: knowledge/faq/*.md -> knowledge/faq_index.npz.

Jalankan di laptop setiap isi FAQ berubah, lalu commit file .md dan faq_index.npz bersamaan. Server hanya memuat
file index, tidak memanggil API untuk membuatnya (hemat kuota, dan Render sering menyala ulang).

Butuh LLM_API_KEY di .env (kunci Google AI Studio). Satu potongan = satu panggilan embedding, dengan jeda antar
panggilan supaya tidak melewati batas per menit. Bila kena batas kuota (429), skrip menunggu lalu mencoba lagi.

Jalankan dari folder ai-service:
    python training/bangun_index_faq.py
    python training/bangun_index_faq.py --jeda 4      # jeda lebih lama bila sering kena batas per menit
"""
import argparse
import asyncio
import sys
import time
from pathlib import Path

AI_SERVICE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AI_SERVICE))

import numpy as np  # noqa: E402

from app.config import settings  # noqa: E402
from app.llm_client import LLMClient  # noqa: E402
from app.rag import FAQ_DIR, INDEX_PATH, baca_potongan, sidik, simpan_index  # noqa: E402

BATAS_PER_PANGGILAN_S = 20.0
TUNGGU_KUOTA_S = 65.0     # batas per menit dihitung ulang setiap menit
MAKS_ULANG_KUOTA = 3


async def buat_embedding(llm: LLMClient, teks: str) -> list[float]:
    for percobaan in range(MAKS_ULANG_KUOTA + 1):
        hasil = await llm.embed(teks, model=settings.embedding_model, dimensi=settings.embedding_dim,
                                timeout_s=BATAS_PER_PANGGILAN_S)
        if hasil.ok:
            return hasil.values
        if hasil.category == "kuota" and percobaan < MAKS_ULANG_KUOTA:
            print(f"   kena batas kuota, menunggu {TUNGGU_KUOTA_S:.0f} detik lalu mencoba lagi...")
            await asyncio.sleep(TUNGGU_KUOTA_S)
            continue
        raise SystemExit(f"Embedding gagal (kategori {hasil.category}). Bila kategori 'kuota' terus muncul, batas "
                         "harian kemungkinan habis; coba lagi setelah pukul 15.00 WIB. Bila 'konfigurasi', cek "
                         "LLM_API_KEY dan EMBEDDING_MODEL. Detail ada di log di atas.")
    raise AssertionError("tidak terjangkau")


async def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--jeda", type=float, default=2.0, help="detik antar panggilan embedding")
    args = ap.parse_args()

    if not settings.llm_api_key:
        raise SystemExit("LLM_API_KEY di .env masih kosong. Isi dengan kunci dari Google AI Studio.")
    potongan = baca_potongan(FAQ_DIR)
    if not potongan:
        raise SystemExit(f"Tidak ada pertanyaan '## ...' di {FAQ_DIR}")
    print(f"{len(potongan)} potongan FAQ, model {settings.embedding_model}, dimensi {settings.embedding_dim}")

    llm = LLMClient(settings.llm_api_key, settings.llm_model, settings.llm_thinking, settings.llm_timeout_s)
    vektor = []
    mulai = time.perf_counter()
    try:
        for n, p in enumerate(potongan, 1):
            print(f"{n:>3}/{len(potongan)}  {p.id}")
            vektor.append(await buat_embedding(llm, p.teks))
            if n < len(potongan):
                await asyncio.sleep(args.jeda)
    finally:
        await llm.aclose()

    simpan_index(INDEX_PATH, np.array(vektor, dtype=np.float32), model=settings.embedding_model,
                 dimensi=settings.embedding_dim, sidik_faq=sidik(potongan), ids=[p.id for p in potongan])
    print(f"\nIndex disimpan: {INDEX_PATH} ({INDEX_PATH.stat().st_size / 1000:.0f} KB, "
          f"{time.perf_counter() - mulai:.0f} detik). Commit file ini bersama knowledge/faq/*.md.")


if __name__ == "__main__":
    asyncio.run(main())
