"""Satu-satunya pintu ke LLM (Gemini) di layanan AI.

Aturan modul ini (hasil eksperimen langkah 2 dan 3):
- Semua panggilan LLM lewat sini. File lain tidak boleh meng-import google.genai.
- Batas waktu ditegakkan di sini dengan asyncio.wait_for. JANGAN isi timeout di http_options:
  SDK mengubahnya menjadi header X-Server-Timeout, dan server Gemini menolak nilai di bawah 10 detik.
- Tidak pernah melempar error ke pemanggil. Gagal = text None + kategori, lalu pemanggil memakai template.
- Tidak mengulang permintaan. Kuota habis tidak pulih dengan dicoba ulang, dan batas 8 detik akan habis.
- Isi prompt dan jawaban tidak dicatat di log (kontrak 3.6). Yang dicatat: kategori, waktu, jumlah token.
"""
from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass
from typing import Any

from google import genai
from google.genai import errors, types

from .config import settings

logger = logging.getLogger("ai-service.llm")


@dataclass(frozen=True)
class LLMResult:
    text: str | None  # None berarti gagal; pemanggil memakai template
    category: str     # ok | kosong | nonaktif | kuota | konfigurasi | server | lambat | jaringan
    seconds: float

    @property
    def ok(self) -> bool:
        return self.text is not None


def classify_error(e: BaseException) -> str:
    """Kelompokkan error supaya log-nya jelas. Bagi owner, semuanya berujung ke template."""
    if isinstance(e, errors.APIError):  # Gemini sempat menjawab, tapi dengan error
        if e.code == 429:
            return "kuota"          # RESOURCE_EXHAUSTED: kuota per menit/hari habis
        if e.code in (400, 401, 403, 404):
            return "konfigurasi"    # kunci/model/parameter salah: developer harus memperbaiki
        return "server"             # 5xx: masalah di sisi Google
    # asyncio.wait_for melempar TimeoutError. Pustaka HTTP internal SDK (httpx2) juga punya kelas
    # ...Timeout, jadi cukup kenali dari namanya tanpa meng-import pustaka itu.
    if "Timeout" in type(e).__name__:
        return "lambat"
    return "jaringan"


class LLMClient:
    """Dibuat sekali saat layanan menyala, lalu dipakai bersama (tidak membuka koneksi baru tiap panggilan)."""

    def __init__(self, api_key: str, model: str, thinking: str = "", timeout_s: float = 8.0, client: Any = None):
        self.model = model
        self.thinking = thinking.strip().upper()
        self.timeout_s = timeout_s
        # `client` hanya diisi di tes (client tiruan). Tanpa kunci, LLM nonaktif dan layanan memakai template.
        self._client = client if client is not None else (genai.Client(api_key=api_key) if api_key else None)

    @property
    def enabled(self) -> bool:
        return self._client is not None

    def _config(self, system_instruction: str, max_output_tokens: int) -> types.GenerateContentConfig:
        config = types.GenerateContentConfig(
            system_instruction=system_instruction,  # aturan tetap
            temperature=0.3,                        # rendah: kalimat stabil, cocok untuk menyalin fakta
            max_output_tokens=max_output_tokens,    # rem panjang jawaban dan biaya
        )
        if self.thinking:  # menulis ulang fakta tidak butuh "berpikir" panjang
            config.thinking_config = types.ThinkingConfig(thinking_level=self.thinking)
        return config

    async def write(
        self, system_instruction: str, content: str, *, max_output_tokens: int = 512, trace: str = "-"
    ) -> LLMResult:
        """Minta LLM menulis teks. `trace` dipakai untuk jejak di log (misalnya jenis ringkasan atau session_id)."""
        if not self.enabled:
            return LLMResult(None, "nonaktif", 0.0)
        start = time.perf_counter()
        try:
            response = await asyncio.wait_for(
                self._client.aio.models.generate_content(
                    model=self.model, contents=content, config=self._config(system_instruction, max_output_tokens)
                ),
                timeout=self.timeout_s,
            )
        except Exception as e:  # noqa: BLE001 - sengaja semua: owner harus tetap dapat jawaban
            seconds = time.perf_counter() - start
            category = classify_error(e)
            logger.warning("llm gagal trace=%s kategori=%s jenis=%s kode=%s detik=%.2f",
                           trace, category, type(e).__name__, getattr(e, "code", None), seconds)
            return LLMResult(None, category, seconds)

        seconds = time.perf_counter() - start
        text = (response.text or "").strip()
        if not text:
            logger.warning("llm kosong trace=%s detik=%.2f", trace, seconds)
            return LLMResult(None, "kosong", seconds)
        usage = response.usage_metadata
        logger.info("llm ok trace=%s detik=%.2f token_masuk=%s token_keluar=%s", trace, seconds,
                    getattr(usage, "prompt_token_count", None), getattr(usage, "candidates_token_count", None))
        return LLMResult(text, "ok", seconds)

    async def aclose(self) -> None:
        if self._client is not None:
            await self._client.aio.aclose()


_llm: LLMClient | None = None


def get_llm() -> LLMClient:
    """Dependency FastAPI. Di tes, fungsi ini diganti dengan LLM tiruan lewat app.dependency_overrides."""
    global _llm
    if _llm is None:
        _llm = LLMClient(settings.llm_api_key, settings.llm_model, settings.llm_thinking, settings.llm_timeout_s)
    return _llm
