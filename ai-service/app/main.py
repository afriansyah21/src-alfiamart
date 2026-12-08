"""Titik masuk layanan AI SRC Alfiamart.

Jalankan:  uvicorn app.main:app --reload --port 8000
Dokumentasi (Swagger): http://localhost:8000/docs
"""
import logging
from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI
from fastapi.openapi.utils import get_openapi

from .config import settings
from .errors import register_error_handlers
from .intent_model import get_classifier
from .llm_client import LLMClient, get_llm
from .request_context import pasang_jejak_log
from .routers import chat, summaries
from .schemas import HealthData, HealthResponse
from .security import require_internal_key

# Setiap baris log membawa trace: session_id untuk chat, "ringkasan-<type>-<period>" untuk ringkasan, "-" di luar itu.
pasang_jejak_log()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s trace=%(trace)s %(message)s")
# Pustaka HTTP mencatat setiap permintaan di level INFO (termasuk URL lengkap). Cukup peringatan dan error saja.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpx2").setLevel(logging.WARNING)

DESCRIPTION = """
Layanan AI untuk chatbot dan ringkasan dasbor owner. **Status: stub** (jawaban contoh sesuai kontrak), kecuali teks ringkasan yang sudah ditulis LLM (Gemini) dari angka contoh.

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


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Muat model intent saat menyala, supaya file rusak atau label salah langsung ketahuan di log,
    # bukan saat owner mengirim pesan pertama.
    get_classifier()
    llm = get_llm()
    if llm.enabled:
        logger.info("LLM aktif, model=%s, batas=%.0f detik", settings.llm_model, settings.llm_timeout_s)
    else:
        logger.warning("LLM NONAKTIF (LLM_API_KEY kosong): teks ringkasan memakai template")
    yield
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
