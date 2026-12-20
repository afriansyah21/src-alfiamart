"""Titik masuk layanan AI SRC Alfiamart.

Jalankan:  uvicorn app.main:app --reload --port 8000
Dokumentasi (Swagger): http://localhost:8000/docs
"""
import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI
from fastapi.openapi.utils import get_openapi

from .config import settings
from .data_client import BackendData, SampleData, UnavailableData, get_data_source
from .errors import pasang_saring_log_uvicorn, register_error_handlers
from .intent_model import get_classifier
from .llm_client import LLMClient, get_llm, keterangan_percobaan_kedua, pemanasan
from .rag import catat_status_rag
from .request_context import pasang_jejak_log
from .routers import chat, summaries
from .schemas import HealthData, HealthResponse
from .security import require_internal_key

# Setiap baris log membawa trace: session_id untuk chat, "ringkasan-<type>-<period>" untuk ringkasan, "-" di luar itu.
pasang_jejak_log()
# Uvicorn mencatat ulang setiap error 500 dengan traceback dan isi pesan exception. Filter ini meringkasnya menjadi
# satu baris (jenis + trace). Uvicorn mengatur logging-nya sebelum meng-import modul ini (lihat app/errors.py).
pasang_saring_log_uvicorn()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s trace=%(trace)s %(message)s")
# Pustaka HTTP mencatat setiap permintaan di level INFO (termasuk URL lengkap). Cukup peringatan dan error saja.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpx2").setLevel(logging.WARNING)

DESCRIPTION = """
Layanan AI untuk chatbot dan ringkasan dasbor owner. **Status:** bila `BACKEND_URL` dan `SERVICE_API_KEY` terisi, chat (`tanya_produk`, `ubah_harga`, `cek_penjualan`, `analisis_bisnis`) dan ringkasan (`/v1/summaries`) memakai data asli dari backend Express; angka dihitung kode dan teks ringkasan serta jawaban penjualan ditulis LLM (Gemini), atau template bila LLM gagal. Tanpa backend, layanan memakai data contoh (`USE_SAMPLE_DATA=true`) atau menjawab `fallback: true` tanpa angka.

Aturan global (sesi 5):
- Hanya dipanggil oleh back-end Express, tidak pernah langsung dari browser. Karena itu CORS sengaja tidak diaktifkan.
- Semua endpoint `/v1/*` wajib membawa header `X-Internal-Key`. `/health` terbuka dan tidak berisi rahasia.
- Respons: `{ success: true, data }` atau `{ success: false, error: { code, message, details? } }`.
- Harga dalam bilangan bulat rupiah. Waktu dalam ISO 8601; periode dihitung dalam WIB (+07:00).
- Express menunggu maksimal 15 detik. Di dalam layanan: ambil data maksimal 5 detik, LLM maksimal 8 detik.
- Masalah LLM atau data dijawab dengan `fallback: true`, bukan error. Error hanya bila layanan tidak bisa bekerja.
- `/health` menampilkan `llm: aktif/nonaktif` untuk pengecekan setelah deploy.
"""

logger = logging.getLogger("ai-service")


def _catat_sumber_data() -> None:
    """Satu baris log tentang sumber data, supaya .env yang salah isi langsung terlihat di log deploy.

    Nilai BACKEND_URL dan SERVICE_API_KEY tidak pernah dicatat. Gagal di sini tidak menghentikan layanan:
    get_data_source tidak menyimpan error di cache, jadi permintaan berikutnya mencoba lagi.
    """
    try:
        sumber = get_data_source()
    except Exception as e:  # noqa: BLE001
        logger.error("Sumber data: gagal dipilih jenis=%s", type(e).__name__)
        return
    if isinstance(sumber, BackendData):
        logger.info("Sumber data: backend")
    elif isinstance(sumber, SampleData):
        logger.info("Sumber data: data contoh (USE_SAMPLE_DATA=true)")
    else:
        logger.warning("Sumber data: tidak tersedia (%s)", UnavailableData.ALASAN)


async def _hentikan_pemanasan(tugas: asyncio.Task | None) -> None:
    """Batalkan pemanasan yang belum selesai, dan tunggu sampai benar-benar berhenti sebelum klien LLM ditutup."""
    if tugas is None or tugas.done():
        return
    tugas.cancel()
    await asyncio.wait({tugas})   # menunggu tanpa melempar CancelledError ke lifespan
    logger.info("llm pemanasan dibatalkan karena layanan berhenti")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Muat model intent saat menyala, supaya file rusak atau label salah langsung ketahuan di log,
    # bukan saat owner mengirim pesan pertama.
    get_classifier()
    llm = get_llm()
    tugas_pemanasan = None
    if llm.enabled:
        # Panjang dan 3 karakter pertama kunci: cukup untuk mengenali kunci yang terpotong atau salah tempel
        # (temuan Render 9 Des). Bagian kunci selain 3 karakter pertama tidak pernah dicatat.
        kunci = settings.llm_api_key
        logger.info("LLM aktif, model=%s, batas=%.0f detik, kunci %d karakter, awalan %s",
                    settings.llm_model, settings.llm_timeout_s, len(kunci), kunci[:3])
        # Percobaan kedua: model cadangan, hedging aktif atau mati beserta sebabnya, dan kategori yang diulang.
        logger.info("LLM percobaan kedua: %s", keterangan_percobaan_kedua(
            settings.llm_model, settings.llm_model_cadangan, settings.llm_hedge_s))
        # Di latar belakang: startup dan /health tidak menunggu pemanasan selesai.
        tugas_pemanasan = asyncio.create_task(pemanasan(llm), name="llm-pemanasan")
    else:
        logger.warning("LLM NONAKTIF (LLM_API_KEY kosong): teks ringkasan dan jawaban chat penjualan memakai template")
    _catat_sumber_data()
    catat_status_rag()   # RAG FAQ: aktif, atau alasan nonaktif (tanpa memanggil API)
    try:
        yield
    finally:
        await _hentikan_pemanasan(tugas_pemanasan)
        await llm.aclose()  # tutup koneksi ke Gemini saat layanan berhenti


app = FastAPI(title="SRC Alfiamart AI Service", version="0.2.0", description=DESCRIPTION, lifespan=lifespan)
register_error_handlers(app)


@app.get("/health", response_model=HealthResponse, tags=["sistem"], summary="Cek layanan hidup")
def health(llm: LLMClient = Depends(get_llm)) -> HealthResponse:
    model_intent = "loaded" if get_classifier() is not None else "stub"
    return HealthResponse(data=HealthData(status="ok", model_intent=model_intent, llm="aktif" if llm.enabled else "nonaktif"))


v1 = APIRouter(prefix="/v1", dependencies=[Depends(require_internal_key)])
v1.include_router(chat.router)
v1.include_router(summaries.router)
app.include_router(v1)


def _openapi_without_422():
    """FastAPI otomatis menulis status 422 di Swagger, padahal kontrak kita memakai 400. Bagian itu dihapus
    supaya dokumentasi yang dibaca Ammar sama dengan perilaku sebenarnya."""
    if app.openapi_schema:
        return app.openapi_schema
    schema = get_openapi(title=app.title, version=app.version, description=app.description, routes=app.routes)
    for path in schema.get("paths", {}).values():
        for operation in path.values():
            operation.get("responses", {}).pop("422", None)
    app.openapi_schema = schema
    return schema


app.openapi = _openapi_without_422
