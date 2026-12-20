"""Satu-satunya pintu ke LLM (Gemini) di layanan AI.

Aturan modul ini (hasil eksperimen langkah 2 dan 3):
- Semua panggilan LLM lewat sini, termasuk embedding untuk RAG FAQ (embed()). File lain tidak boleh meng-import
  google.genai.
- Batas waktu ditegakkan di sini dengan asyncio.wait_for. JANGAN isi timeout di http_options:
  SDK mengubahnya menjadi header X-Server-Timeout, dan server Gemini menolak nilai di bawah 10 detik.
- Tidak pernah melempar error ke pemanggil. Gagal = text None + kategori, lalu pemanggil memakai template.
- write() memakai paling banyak DUA percobaan, dan batas total (LLM_TIMEOUT_SECONDS) berlaku untuk keduanya bersama-sama,
  jadi anggaran 15 detik Express tetap aman. Percobaan 1 memakai LLM_MODEL. Percobaan 2 memakai LLM_MODEL_CADANGAN bila
  diisi (model lain biasanya dilayani kapasitas yang lain), atau model yang sama bila kosong. "Ada cadangan" di bawah
  berarti LLM_MODEL_CADANGAN diisi DAN berbeda dari LLM_MODEL. Percobaan 2 dimulai karena salah satu alasan berikut:
  a. server: percobaan 1 gagal dengan kategori "server" (HTTP 5xx, kebanyakan 503 UNAVAILABLE) dan sisa waktu masih
     minimal ULANG_MIN_SISA_S (2,5 detik). Setelah jeda ULANG_JEDA_S (0,3 detik), percobaan 2 berjalan dengan sisa waktu
     itu. Berlaku dengan atau tanpa cadangan. Alasannya: 503 berarti server Google sedang penuh, dan jawabannya sering
     cepat dan sementara (uji 17 Des: 16 dari 18 error 503 datang dalam 5,5 detik pertama). Di bawah 2,5 detik,
     percobaan kedua hampir pasti terpotong (panggilan yang berhasil butuh median 1,3 sampai 1,8 detik) dan hanya
     menghabiskan kuota.
  b. kuota: percobaan 1 gagal dengan kategori "kuota" (HTTP 429), HANYA bila ada cadangan, dengan aturan sisa waktu dan
     jeda yang sama seperti a. Kuota Gemini dihitung per model, jadi model cadangan punya jatah per menit dan per hari
     sendiri (pengukuran 18 Des 03.00: batas per menit model utama tersentuh pada sekitar 20 permintaan per menit).
     Tanpa cadangan, 429 tidak diulang: model yang sama tidak pulih dalam hitungan detik.
  c. lambat (hedging): percobaan 1 belum selesai setelah LLM_HEDGE_SECONDS (bawaan 3,5 detik), HANYA bila ada
     cadangan. Percobaan 1 TIDAK dibatalkan: keduanya berjalan bersamaan, jawaban berhasil yang datang lebih dulu
     dipakai, dan yang lain dibatalkan. Bila satu gagal, yang lain ditunggu sampai batas total. Alasannya: pengukuran
     17 Des malam mencatat sekitar 30% panggilan kena batas 8 detik, padahal kebanyakan jawaban selesai dalam 1,5 sampai
     2,5 detik. Tanpa cadangan, hedging mati walaupun LLM_HEDGE_SECONDS > 0, supaya permintaan tambahan tidak memakai
     jatah per menit model utama sendiri. LLM_HEDGE_SECONDS=0 juga mematikan hedging; aturan a dan b tetap berlaku.
  Saat batas total tercapai, semua percobaan yang masih berjalan dipotong dan hasilnya berkategori "lambat".
  write(..., satu_percobaan=True) mematikan semua aturan di atas (dipakai pemanasan).
- Kategori lain di percobaan 1 tidak memicu percobaan 2: konfigurasi pasti gagal lagi, sedangkan jaringan dan kosong tidak
  membaik dengan mengulang permintaan yang sama. Batas waktu pustaka HTTP SDK yang datang lebih awal (kategori lambat)
  juga tidak. embed() tidak pernah diulang.
- Isi prompt dan jawaban tidak dicatat di log (kontrak 3.6). Yang dicatat per percobaan: kategori, waktu, nomor
  percobaan, model, jumlah token, dan untuk kategori konfigurasi saja, pesan error dari Google (menjelaskan kunci,
  model, atau parameter yang salah). Juga dicatat: alasan percobaan 2 dimulai, dan percobaan yang dibatalkan.
- Pemanasan (pemanasan()): satu panggilan kecil di latar belakang saat layanan menyala, supaya panggilan pertama owner
  tidak kena batas 8 detik karena koneksi ke Gemini masih dingin (temuan Render 9 Des: 8,56 detik). Satu percobaan saja,
  tanpa ulang dan tanpa hedging: tujuannya koneksi, dan permintaan kedua hanya memakai kuota.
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
    """Hasil write(). category dan model menjelaskan percobaan yang sama: percobaan yang menang bila berhasil; bila
    gagal, percobaan yang terakhir selesai (bila dua percobaan selesai bersamaan: percobaan 2)."""

    text: str | None  # None berarti gagal; pemanggil memakai template
    category: str     # ok | kosong | nonaktif | kuota | konfigurasi | server | lambat | jaringan
    seconds: float    # total semua percobaan, termasuk jeda; tidak pernah melebihi batas waktu
    percobaan: int = 1  # jumlah percobaan yang dimulai: 2 bila ada percobaan kedua (lihat `alasan`)
    model: str = ""     # model percobaan yang dilaporkan di category ("" bila tidak ada panggilan, mis. LLM nonaktif)
    menang: int = 0     # nomor percobaan yang jawabannya dipakai (1 atau 2); 0 bila gagal atau tidak ada panggilan
    alasan: str = ""    # alasan percobaan 2 dimulai: "server", "kuota", atau "lambat" (hedging); "" bila tidak ada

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


def ada_cadangan(model: str, model_cadangan: str) -> bool:
    """LLM_MODEL_CADANGAN diisi dan berbeda dari LLM_MODEL. Syarat ulang untuk kuota (429) dan hedging."""
    cadangan = model_cadangan.strip()
    return bool(cadangan) and cadangan != model.strip()


def keterangan_percobaan_kedua(model: str, model_cadangan: str, hedge_s: float) -> str:
    """Satu baris untuk log startup (app/main.py): model percobaan kedua, hedging aktif atau tidak, dan alasan ulang."""
    if not ada_cadangan(model, model_cadangan):
        sebab = "LLM_MODEL_CADANGAN kosong" if not model_cadangan.strip() else "LLM_MODEL_CADANGAN sama dengan LLM_MODEL"
        return f"model={model.strip()} ({sebab}), hedging mati, diulang hanya untuk error server"
    hedging = f"aktif setelah {hedge_s:g} detik" if hedge_s > 0 else "mati (LLM_HEDGE_SECONDS=0)"
    return f"model={model_cadangan.strip()}, hedging {hedging}, diulang untuk error server dan kuota"


class LLMClient:
    """Dibuat sekali saat layanan menyala, lalu dipakai bersama (tidak membuka koneksi baru tiap panggilan)."""

    def __init__(self, api_key: str, model: str, thinking: str = "", timeout_s: float = 8.0, client: Any = None,
                 model_cadangan: str = "", hedge_s: float = 0.0):
        self.model = model
        self.model_cadangan = model_cadangan.strip()   # model percobaan kedua; kosong = model yang sama
        self.thinking = thinking.strip().upper()
        self.timeout_s = timeout_s
        # LLM_HEDGE_SECONDS. Bawaan konstruktor 0 (mati), supaya klien di skrip dan tes tidak berubah perilakunya;
        # layanan memakai nilai dari config lewat get_llm(). Hedging hanya berjalan bila ada cadangan (lihat
        # ada_cadangan) dan 0 < hedge_s < batas panggilan.
        self.hedge_s = hedge_s
        # `client` hanya diisi di tes (client tiruan). Tanpa kunci, LLM nonaktif dan layanan memakai template.
        self._client = client if client is not None else (genai.Client(api_key=api_key) if api_key else None)

    @property
    def enabled(self) -> bool:
        return self._client is not None

    @property
    def ada_cadangan(self) -> bool:
        return ada_cadangan(self.model, self.model_cadangan)

    @property
    def hedging_aktif(self) -> bool:
        return self.hedge_s > 0 and self.ada_cadangan

    def _boleh_diulang(self, category: str) -> bool:
        """Kategori percobaan 1 yang memicu percobaan 2 (selain hedging): server selalu, kuota hanya bila ada cadangan."""
        return category == "server" or (category == "kuota" and self.ada_cadangan)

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
        timeout_s: float | None = None, satu_percobaan: bool = False,
    ) -> LLMResult:
        """Minta LLM menulis teks.

        `trace` dipakai untuk jejak di log bila konteks permintaan tidak punya jejak (lihat _jejak).
        `timeout_s` mengganti batas bawaan (LLM_TIMEOUT_SECONDS) untuk panggilan ini saja; hanya dipakai pemanasan.
        Batas itu berlaku untuk SEMUA percobaan bersama-sama: setiap percobaan dipotong di tenggat yang sama. Aturan
        percobaan kedua (error server, kuota, dan hedging) ada di docstring modul.
        `satu_percobaan=True`: tanpa percobaan kedua sama sekali (tanpa ulang dan tanpa hedging); dipakai pemanasan.

        Setiap percobaan berjalan sebagai task sendiri. Sebelum write() kembali (termasuk bila write() sendiri
        dibatalkan pemanggil), percobaan yang masih berjalan dibatalkan dan ditunggu sampai berhenti, jadi tidak ada task
        yang tertinggal.
        """
        if not self.enabled:
            return LLMResult(None, "nonaktif", 0.0)
        batas = self.timeout_s if timeout_s is None else timeout_s
        config = self._config(system_instruction, max_output_tokens)
        mulai = time.perf_counter()
        tenggat = mulai + batas
        model_kedua = self.model_cadangan or self.model
        percobaan: dict[asyncio.Task, tuple[int, str, float]] = {}   # task -> (nomor, model, waktu mulai)
        menang = 0

        def jalankan(nomor: int, model: str, alasan: str = "") -> asyncio.Task:
            if alasan:
                logger.info("llm percobaan kedua dimulai%s alasan=%s detik=%.2f percobaan=%d model=%s", _jejak(trace),
                            alasan, time.perf_counter() - mulai, nomor, model)
            task = asyncio.create_task(self._coba(nomor, model, content, config, tenggat, trace))
            percobaan[task] = (nomor, model, time.perf_counter())
            return task

        def hasil(text: str | None, category: str, nomor: int, model: str, alasan: str = "") -> LLMResult:
            nonlocal menang
            menang = nomor if text is not None else 0
            return LLMResult(text, category, time.perf_counter() - mulai, len(percobaan), model, menang, alasan)

        pertama = jalankan(1, self.model)
        try:
            # Tahap 1: tunggu percobaan 1, paling lama LLM_HEDGE_SECONDS bila hedging aktif dan muat di dalam batas.
            # asyncio.wait (bukan wait_for) supaya percobaan 1 tetap berjalan saat waktu tunggu ini habis.
            hedging = not satu_percobaan and self.hedging_aktif and self.hedge_s < batas
            await asyncio.wait({pertama}, timeout=self.hedge_s if hedging else None)
            if pertama.done():
                text, category = pertama.result()
                if satu_percobaan or not self._boleh_diulang(category):
                    return hasil(text, category, 1, self.model)
                sisa = tenggat - time.perf_counter()
                if sisa < ULANG_MIN_SISA_S:
                    logger.info("llm tidak diulang%s sisa=%.2f minimal=%.1f kategori=%s", _jejak(trace), sisa,
                                ULANG_MIN_SISA_S, category)
                    return hasil(text, category, 1, self.model)
                await asyncio.sleep(ULANG_JEDA_S)
                alasan = category   # "server" atau "kuota"
                text, category = await jalankan(2, model_kedua, alasan)
                return hasil(text, category, 2, model_kedua, alasan)

            # Tahap 2 (hedging): percobaan 1 belum selesai. Percobaan 2 berjalan bersamaan tanpa membatalkan percobaan 1;
            # jawaban berhasil yang datang lebih dulu menang. Yang gagal tidak memicu percobaan ketiga.
            jalankan(2, model_kedua, "lambat")
            belum = set(percobaan)
            terakhir: tuple[str | None, str, int, str] = (None, "lambat", 1, self.model)
            while belum:
                selesai, belum = await asyncio.wait(belum, return_when=asyncio.FIRST_COMPLETED)
                for task in sorted(selesai, key=lambda t: percobaan[t][0]):
                    text, category = task.result()
                    nomor, model, _ = percobaan[task]
                    if text is not None:
                        return hasil(text, category, nomor, model, "lambat")
                    terakhir = (text, category, nomor, model)
            return hasil(*terakhir, "lambat")
        finally:
            await self._batalkan(percobaan, "kalah" if menang else "dihentikan", trace)

    @staticmethod
    async def _batalkan(percobaan: dict[asyncio.Task, tuple[int, str, float]], alasan: str, trace: str) -> None:
        """Batalkan percobaan yang masih berjalan, catat, lalu tunggu sampai benar-benar berhenti.

        alasan "kalah": percobaan lain sudah berhasil. alasan "dihentikan": write() sendiri dibatalkan pemanggil (mis.
        pemanasan saat layanan berhenti). Percobaan yang dipotong tenggat tidak lewat sini: dicatat oleh _coba sebagai
        "llm gagal kategori=lambat". Menunggu sampai berhenti mencegah peringatan "Task was destroyed but it is pending".
        """
        dibatalkan = [t for t in percobaan if not t.done() or t.cancelled()]
        for task in dibatalkan:
            nomor, model, mulai = percobaan[task]
            task.cancel()
            logger.info("llm dibatalkan%s alasan=%s detik=%.2f percobaan=%d model=%s", _jejak(trace), alasan,
                        time.perf_counter() - mulai, nomor, model)
        if dibatalkan:
            await asyncio.gather(*dibatalkan, return_exceptions=True)

    async def _coba(self, percobaan: int, model: str, content: str, config: types.GenerateContentConfig,
                    tenggat: float, trace: str) -> tuple[str | None, str]:
        """Satu percobaan generate_content sampai `tenggat` (waktu time.perf_counter, sama untuk semua percobaan):
        (teks atau None, kategori). Dicatat satu baris log. Hanya CancelledError yang bisa keluar dari sini."""
        start = time.perf_counter()
        try:
            response = await asyncio.wait_for(
                self._client.aio.models.generate_content(model=model, contents=content, config=config),
                timeout=tenggat - start,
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
    Satu percobaan saja (satu_percobaan=True): tanpa ulang untuk error server atau kuota, dan tanpa hedging, karena
    permintaan kedua tidak membuat koneksi lebih hangat dan hanya memakai kuota.
    Tidak pernah melempar error (kecuali CancelledError saat layanan berhenti), jadi tidak memengaruhi layanan.
    """
    mulai = time.perf_counter()
    try:
        hasil = await llm.write(PEMANASAN_ATURAN, "ok", max_output_tokens=PEMANASAN_MAKS_TOKEN, trace="pemanasan",
                                timeout_s=PEMANASAN_BATAS_S, satu_percobaan=True)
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
                         model_cadangan=settings.llm_model_cadangan, hedge_s=settings.llm_hedge_s)
    return _llm
