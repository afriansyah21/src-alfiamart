"""Satu-satunya pintu ke LLM (Gemini) di layanan AI.

Aturan modul ini (hasil eksperimen langkah 2 dan 3):
- Semua panggilan LLM lewat sini, termasuk embedding untuk RAG FAQ (embed()). File lain tidak boleh meng-import
  google.genai.
- Batas waktu ditegakkan di sini dengan asyncio.wait_for. JANGAN isi timeout di http_options:
  SDK mengubahnya menjadi header X-Server-Timeout, dan server Gemini menolak nilai di bawah 10 detik.
- Tidak pernah melempar error ke pemanggil. Gagal = text None + kategori, lalu pemanggil memakai template.
- write() mengulang SEKALI, hanya untuk kategori "server" (HTTP 5xx, kebanyakan 503 UNAVAILABLE): bila sisa waktu dari
  batas total (LLM_TIMEOUT_SECONDS) masih minimal ULANG_MIN_SISA_S (2,5 detik), tunggu ULANG_JEDA_S (0,3 detik), lalu
  coba lagi dengan sisa waktu itu sebagai batasnya. Percobaan kedua memakai LLM_MODEL_CADANGAN bila diisi (model lain
  biasanya dilayani kapasitas yang lain), atau model yang sama bila kosong.
  Alasannya: 503 berarti server Google sedang penuh, dan jawabannya sering cepat dan sementara (uji 17 Des: 16 dari 18
  error 503 datang dalam 5,5 detik pertama), jadi percobaan kedua masih muat di dalam batas yang sama. Batas total
  tidak berubah, jadi anggaran 15 detik Express tetap aman. Di bawah 2,5 detik, percobaan kedua hampir pasti terpotong
  (panggilan yang berhasil butuh median 1,3 sampai 1,8 detik) dan hanya menghabiskan kuota.
- Kategori lain tidak diulang: kuota (429) tidak pulih dalam hitungan detik, lambat berarti batas waktu sudah habis,
  konfigurasi pasti gagal lagi, sedangkan jaringan dan kosong tidak membaik dengan mengulang permintaan yang sama.
  embed() tidak pernah diulang.
- Isi prompt dan jawaban tidak dicatat di log (kontrak 3.6). Yang dicatat per percobaan: kategori, waktu, nomor
  percobaan, model, jumlah token, dan untuk kategori konfigurasi saja, pesan error dari Google (menjelaskan kunci,
  model, atau parameter yang salah).
- Pemanasan (pemanasan()): satu panggilan kecil di latar belakang saat layanan menyala, supaya panggilan pertama owner
  tidak kena batas 8 detik karena koneksi ke Gemini masih dingin (temuan Render 9 Des: 8,56 detik).
"""
from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass
from typing import Any

from google import genai
from google.genai import errors, types

from . import request_context
from .config import settings

logger = logging.getLogger("ai-service.llm")

MAKS_PESAN_ERROR = 200          # pesan error Google di log dipotong sampai 200 karakter
PEMANASAN_BATAS_S = 20.0        # batas pemanasan sendiri; bukan batas 8 detik untuk permintaan owner
PEMANASAN_MAKS_TOKEN = 64       # cukup longgar: pada model dengan thinking, token berpikir ikut dihitung di batas output
PEMANASAN_ATURAN = "Balas dengan satu kata: ok."
ULANG_MIN_SISA_S = 2.5          # sisa waktu minimal dari batas total supaya error server boleh diulang sekali
ULANG_JEDA_S = 0.3              # jeda sebelum percobaan kedua


@dataclass(frozen=True)
class LLMResult:
    text: str | None  # None berarti gagal; pemanggil memakai template
    category: str     # ok | kosong | nonaktif | kuota | konfigurasi | server | lambat | jaringan (percobaan terakhir)
    seconds: float    # total semua percobaan, termasuk jeda; tidak pernah melebihi batas waktu
    percobaan: int = 1  # 2 bila percobaan pertama gagal karena error server lalu diulang
    model: str = ""     # model yang dipakai percobaan terakhir ("" bila tidak ada panggilan, mis. LLM nonaktif)

    @property
    def ok(self) -> bool:
        return self.text is not None


@dataclass(frozen=True)
class EmbedResult:
    values: list[float] | None  # None berarti gagal; RAG memakai jalur cadangan
    category: str               # sama dengan LLMResult.category
    seconds: float

    @property
    def ok(self) -> bool:
        return self.values is not None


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


def pesan_konfigurasi(e: BaseException) -> str:
    """Pesan error dari Google untuk kategori konfigurasi, satu baris dan paling panjang 200 karakter.

    Contoh: "API key not valid. Please pass a valid API key." Pesan ini menjelaskan kunci, model, atau parameter yang
    salah, tidak memuat isi prompt. Yang diambil hanya atribut `message` APIError, bukan str(e) yang memuat seluruh
    balasan JSON. Kategori lain (kuota, server, lambat, jaringan) tidak memakai fungsi ini.
    """
    pesan = getattr(e, "message", None)
    if not isinstance(pesan, str) or not pesan.strip():
        return "-"
    return " ".join(pesan.split())[:MAKS_PESAN_ERROR]


def _jejak(trace: str) -> str:
    """' trace=...' untuk isi pesan log, HANYA bila konteks permintaan tidak punya jejak (mis. saat pemanasan).

    Di dalam permintaan, format log (app/main.py) sudah mencetak trace=<session_id atau ringkasan-...> di setiap baris,
    jadi menuliskannya lagi di isi pesan membuat trace tercatat dua kali.
    """
    return f" trace={trace}" if request_context.trace.get() == "-" else ""


class LLMClient:
    """Dibuat sekali saat layanan menyala, lalu dipakai bersama (tidak membuka koneksi baru tiap panggilan)."""

    def __init__(self, api_key: str, model: str, thinking: str = "", timeout_s: float = 8.0, client: Any = None,
                 model_cadangan: str = ""):
        self.model = model
        self.model_cadangan = model_cadangan.strip()   # percobaan kedua setelah error server; kosong = model yang sama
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
        self, system_instruction: str, content: str, *, max_output_tokens: int = 512, trace: str = "-",
        timeout_s: float | None = None,
    ) -> LLMResult:
        """Minta LLM menulis teks.

        `trace` dipakai untuk jejak di log bila konteks permintaan tidak punya jejak (lihat _jejak).
        `timeout_s` mengganti batas bawaan (LLM_TIMEOUT_SECONDS) untuk panggilan ini saja; hanya dipakai pemanasan.
        Batas itu berlaku untuk SEMUA percobaan bersama-sama. Error server diulang sekali bila sisa waktunya cukup
        (lihat docstring modul); kategori lain langsung dikembalikan.
        """
        if not self.enabled:
            return LLMResult(None, "nonaktif", 0.0)
        batas = self.timeout_s if timeout_s is None else timeout_s
        config = self._config(system_instruction, max_output_tokens)
        mulai = time.perf_counter()
        model, percobaan = self.model, 1
        text, category = await self._coba(percobaan, model, content, config, batas, trace)

        if category == "server":
            sisa = batas - (time.perf_counter() - mulai)
            if sisa >= ULANG_MIN_SISA_S:
                await asyncio.sleep(ULANG_JEDA_S)
                model, percobaan = self.model_cadangan or self.model, 2
                # Sisa dihitung ulang sesudah jeda, supaya total kedua percobaan tidak melebihi batas.
                sisa = batas - (time.perf_counter() - mulai)
                text, category = await self._coba(percobaan, model, content, config, sisa, trace)
            else:
                logger.info("llm tidak diulang%s sisa=%.2f minimal=%.1f", _jejak(trace), sisa, ULANG_MIN_SISA_S)
        return LLMResult(text, category, time.perf_counter() - mulai, percobaan, model)

    async def _coba(self, percobaan: int, model: str, content: str, config: types.GenerateContentConfig,
                    batas: float, trace: str) -> tuple[str | None, str]:
        """Satu percobaan generate_content dengan batas `batas` detik: (teks atau None, kategori). Dicatat satu baris log."""
        start = time.perf_counter()
        try:
            response = await asyncio.wait_for(
                self._client.aio.models.generate_content(model=model, contents=content, config=config),
                timeout=batas,
            )
        except Exception as e:  # noqa: BLE001 - sengaja semua: owner harus tetap dapat jawaban
            seconds = time.perf_counter() - start
            category = classify_error(e)
            # Pesan Google hanya untuk kategori konfigurasi: tanpa itu, "kode=400" saja tidak menjelaskan apa yang salah.
            pesan = f" pesan={pesan_konfigurasi(e)}" if category == "konfigurasi" else ""
            logger.warning("llm gagal%s kategori=%s jenis=%s kode=%s detik=%.2f percobaan=%d model=%s%s",
                           _jejak(trace), category, type(e).__name__, getattr(e, "code", None), seconds, percobaan,
                           model, pesan)
            return None, category

        seconds = time.perf_counter() - start
        text = (response.text or "").strip()
        if not text:
            logger.warning("llm kosong%s detik=%.2f percobaan=%d model=%s", _jejak(trace), seconds, percobaan, model)
            return None, "kosong"
        usage = response.usage_metadata
        logger.info("llm ok%s detik=%.2f token_masuk=%s token_keluar=%s percobaan=%d model=%s", _jejak(trace), seconds,
                    getattr(usage, "prompt_token_count", None), getattr(usage, "candidates_token_count", None),
                    percobaan, model)
        return text, "ok"

    async def embed(self, text: str, *, model: str, dimensi: int, timeout_s: float) -> EmbedResult:
        """Ubah satu teks menjadi vektor embedding (dipakai RAG FAQ, app/rag.py).

        Satu teks per panggilan, supaya hasilnya pasti satu vektor (model embedding multimodal bisa menggabungkan
        beberapa bagian menjadi satu vektor). Seperti write(): batas waktu lewat asyncio.wait_for, tidak pernah
        melempar error, dan isi teks tidak dicatat di log. Berbeda dengan write(): tanpa percobaan ulang sama sekali.
        """
        if not self.enabled:
            return EmbedResult(None, "nonaktif", 0.0)
        start = time.perf_counter()
        try:
            response = await asyncio.wait_for(
                self._client.aio.models.embed_content(
                    model=model, contents=text, config=types.EmbedContentConfig(output_dimensionality=dimensi)
                ),
                timeout=timeout_s,
            )
            embeddings = response.embeddings or []
            if len(embeddings) != 1 or not embeddings[0].values:
                raise ValueError(f"jumlah embedding {len(embeddings)}, seharusnya 1")
            values = [float(v) for v in embeddings[0].values]
        except Exception as e:  # noqa: BLE001 - sengaja semua: RAG punya jalur cadangan
            seconds = time.perf_counter() - start
            category = "konfigurasi" if isinstance(e, ValueError) else classify_error(e)
            pesan = f" pesan={pesan_konfigurasi(e)}" if category == "konfigurasi" else ""
            logger.warning("embedding gagal kategori=%s jenis=%s kode=%s detik=%.2f%s",
                           category, type(e).__name__, getattr(e, "code", None), seconds, pesan)
            return EmbedResult(None, category, seconds)
        seconds = time.perf_counter() - start
        logger.info("embedding ok detik=%.2f dimensi=%d", seconds, len(values))
        return EmbedResult(values, "ok", seconds)

    async def aclose(self) -> None:
        if self._client is not None:
            await self._client.aio.aclose()


async def pemanasan(llm: LLMClient) -> None:
    """Satu panggilan Gemini kecil saat layanan menyala (dijalankan di latar belakang oleh lifespan di app/main.py).

    Batasnya PEMANASAN_BATAS_S (20 detik), bukan batas 8 detik untuk owner, karena panggilan pertama setelah instance
    menyala memang lambat. Isi panggilan dan jawabannya tidak dicatat; hasilnya satu baris "llm pemanasan ...".
    Tujuannya koneksi dan inisialisasi, bukan isi jawaban: kategori "kosong" (Gemini menjawab sukses tanpa teks) dicatat
    sebagai ok dengan penanda jawaban=kosong. Kategori lain selain ok dicatat gagal.
    Tidak pernah melempar error (kecuali CancelledError saat layanan berhenti), jadi tidak memengaruhi layanan.
    """
    mulai = time.perf_counter()
    try:
        hasil = await llm.write(PEMANASAN_ATURAN, "ok", max_output_tokens=PEMANASAN_MAKS_TOKEN, trace="pemanasan",
                                timeout_s=PEMANASAN_BATAS_S)
    except Exception as e:  # noqa: BLE001 - LLMClient.write tidak melempar error, tetapi pemanasan tetap tidak boleh gagal
        logger.warning("llm pemanasan gagal kategori=%s detik=%.2f", classify_error(e), time.perf_counter() - mulai)
        return
    if hasil.ok:
        logger.info("llm pemanasan ok detik=%.2f", hasil.seconds)
    elif hasil.category == "kosong":
        logger.info("llm pemanasan ok detik=%.2f jawaban=kosong", hasil.seconds)
    else:
        logger.warning("llm pemanasan gagal kategori=%s detik=%.2f", hasil.category, hasil.seconds)


_llm: LLMClient | None = None


def get_llm() -> LLMClient:
    """Dependency FastAPI. Di tes, fungsi ini diganti dengan LLM tiruan lewat app.dependency_overrides."""
    global _llm
    if _llm is None:
        _llm = LLMClient(settings.llm_api_key, settings.llm_model, settings.llm_thinking, settings.llm_timeout_s,
                         model_cadangan=settings.llm_model_cadangan)
    return _llm
