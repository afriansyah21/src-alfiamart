"""Format error yang sama dengan Express (sesi 2c):

    { "success": false, "error": { "code": "...", "message": "...", "details": [...] } }

`message` ditujukan untuk developer (dibaca Ammar di log), bukan untuk owner.
Jangan pernah memasukkan potongan kode, API key, atau pesan error mentah Python ke sini.
"""
import logging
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


def lokasi_error(exc: BaseException) -> str:
    """Rantai lokasi dari traceback, terluar ke terdalam: 'routers/chat.py:27 chat > app/stub.py:41 apply_...'.

    Hanya nama file (dua bagian terakhir path), nomor baris, dan nama fungsi. Isi pesan exception, baris kode,
    dan nilai variabel sengaja tidak diambil, karena bisa memuat data (mis. ValidationError pydantic).
    """
    return " > ".join(f"{'/'.join(Path(f.filename).parts[-2:])}:{f.lineno} {f.name}"
                      for f in traceback.extract_tb(exc.__traceback__))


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
