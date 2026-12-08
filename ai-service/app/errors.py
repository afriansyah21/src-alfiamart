"""Format error yang sama dengan Express (sesi 2c):

    { "success": false, "error": { "code": "...", "message": "...", "details": [...] } }

`message` ditujukan untuk developer (dibaca Ammar di log), bukan untuk owner.
Jangan pernah memasukkan potongan kode, API key, atau pesan error mentah Python ke sini.
"""
import logging
import os
import traceback
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("ai-service")


class ApiError(Exception):
    """Error yang memang direncanakan, misalnya kunci salah atau model belum siap."""

    def __init__(self, status: int, code: str, message: str, details: list | None = None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.details = details


def error_response(status: int, code: str, message: str, details: list | None = None) -> JSONResponse:
    error = {"code": code, "message": message}
    if details:
        error["details"] = details
    return JSONResponse(status_code=status, content={"success": False, "error": error})


_HTTP_ERRORS = {
    404: ("NOT_FOUND", "Endpoint tidak ditemukan"),
    405: ("METHOD_NOT_ALLOWED", "Metode HTTP tidak diizinkan untuk endpoint ini"),
}


# Folder paket app/ (folder file ini). Dibandingkan sebagai teks, tanpa membaca disk.
_APP_DIR = os.path.normcase(os.path.dirname(os.path.abspath(__file__)))


def _di_app(filename: str) -> bool:
    return os.path.normcase(os.path.abspath(filename)).startswith(_APP_DIR + os.sep)


def lokasi_error(exc: BaseException) -> str:
    """Rantai lokasi dari traceback, terluar ke terdalam: 'routers/chat.py:27 chat > app/stub.py:41 apply_...'.

    Hanya frame di dalam paket app/; frame Starlette, FastAPI, dan pustaka lain dibuang supaya rantainya pendek.
    Bila frame terdalam (tempat exception terjadi) ada di luar app/, frame itu ditambahkan di akhir. Bila tidak ada
    frame app/ sama sekali, hanya frame terdalam yang dipakai.

    Per frame hanya nama file (dua bagian terakhir path), nomor baris, dan nama fungsi. Isi pesan exception, baris
    kode, dan nilai variabel sengaja tidak diambil, karena bisa memuat data (mis. ValidationError pydantic).
    """
    frames = traceback.extract_tb(exc.__traceback__)
    if not frames:
        return "-"
    dipilih = [f for f in frames if _di_app(f.filename)]
    if not _di_app(frames[-1].filename):
        dipilih.append(frames[-1])
    return " > ".join(f"{'/'.join(Path(f.filename).parts[-2:])}:{f.lineno} {f.name}" for f in dipilih)


PESAN_ERROR_ASGI = "Exception in ASGI application"


class SaringErrorAsgi(logging.Filter):
    """Filter logger "uvicorn.error": record "Exception in ASGI application" menjadi satu baris tanpa traceback.

    Setelah handler 500 kita menjawab, Starlette melempar ulang exception-nya supaya server bisa mencatatnya, lalu
    uvicorn mencatat traceback lengkap beserta isi pesan exception (bisa memuat data, CLAUDE.md aturan 10). Filter ini
    menggantinya dengan jenis exception dan jejak saja; lokasinya sudah dicatat handler 500 (on_unexpected_error).
    Level tetap ERROR dan record tidak dibuang.

    Record lain dari "uvicorn.error" (startup, shutdown, "Application startup failed", error lifespan) dibiarkan utuh:
    traceback-nya dibutuhkan untuk memperbaiki deploy yang gagal.
    """

    _saring_error_asgi = True  # penanda supaya pemasangan idempoten, juga bila modul ini di-import ulang

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str) and record.msg.startswith(PESAN_ERROR_ASGI):
            exc_info = record.exc_info
            jenis = exc_info[0].__name__ if isinstance(exc_info, tuple) and exc_info[0] is not None else "-"
            record.msg = PESAN_ERROR_ASGI + ": %s trace=%s"
            record.args = (jenis, getattr(record, "trace", "-"))
            record.exc_info = None
            record.exc_text = None
            record.stack_info = None
        return True


def pasang_saring_log_uvicorn() -> None:
    """Pasang SaringErrorAsgi di logger "uvicorn.error". Aman dipanggil berkali-kali: filter hanya dipasang sekali.

    Filter dipasang di logger, bukan di handler, jadi tetap berlaku apa pun handler yang dipasang uvicorn.
    """
    log = logging.getLogger("uvicorn.error")
    if not any(getattr(f, "_saring_error_asgi", False) for f in log.filters):
        log.addFilter(SaringErrorAsgi())


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def on_api_error(_request: Request, exc: ApiError):
        return error_response(exc.status, exc.code, exc.message, exc.details)

    @app.exception_handler(RequestValidationError)
    async def on_validation_error(_request: Request, exc: RequestValidationError):
        # Bawaan FastAPI: 422 + {"detail": [...]}. Kontrak kita: 400 + amplop, sama seperti Express.
        details = [
            {"field": ".".join(str(part) for part in err["loc"][1:]) or str(err["loc"][0]), "message": err["msg"]}
            for err in exc.errors()
        ]
        return error_response(400, "VALIDATION_ERROR", "Request tidak sesuai kontrak", details)

    @app.exception_handler(StarletteHTTPException)
    async def on_http_error(_request: Request, exc: StarletteHTTPException):
        code, message = _HTTP_ERRORS.get(exc.status_code, ("HTTP_ERROR", str(exc.detail)))
        return error_response(exc.status_code, code, message)

    @app.exception_handler(Exception)
    async def on_unexpected_error(_request: Request, exc: Exception):
        # Bukan logger.exception: itu ikut mencatat isi pesan exception (CLAUDE.md aturan 10).
        # Jejak (session_id) ikut tercatat lewat atribut trace di setiap record log.
        logger.error("Error tak terduga jenis=%s lokasi=%s", type(exc).__name__, lokasi_error(exc))
        return error_response(500, "INTERNAL_ERROR", "Terjadi kesalahan pada layanan AI")
