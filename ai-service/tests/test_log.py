"""Log aman: setiap baris membawa jejak (session_id), dan error tak terduga dicatat tanpa isi pesan exception."""
import dataclasses
import json
import logging
import re

import pytest

import app.data_client as data_client
import app.routers.chat as chat_router
from app import request_context
from app.errors import SaringErrorAsgi, lokasi_error, pasang_saring_log_uvicorn
from app.request_context import pasang_jejak_log
from app.schemas import ChatData
from tests.conftest import KEY

SESSION = "7d2a9c40-1b3e-4f5a-8c6d-9e0f1a2b3c4d"


def chat(client, pesan="harga gula pasir 1 kg berapa?", **headers):
    return client.post("/v1/chat", json={"message": pesan, "session_id": SESSION}, headers={**KEY, **headers})


@pytest.fixture
def tanpa_backend(monkeypatch):
    """UnavailableData: chat_flow ikut mencatat peringatan, jadi log dari modul lain juga teruji."""
    monkeypatch.setattr(data_client, "settings", dataclasses.replace(
        data_client.settings, backend_url="", service_api_key="", use_sample_data=False))
    data_client.get_data_source.cache_clear()
    yield
    data_client.get_data_source.cache_clear()


# ---------- Jejak ----------

def test_semua_log_chat_membawa_session_id(client, caplog, tanpa_backend):
    caplog.set_level(logging.INFO)
    assert chat(client).status_code == 200
    milik_layanan = [r for r in caplog.records if r.name.startswith("ai-service")]
    assert {r.name for r in milik_layanan} >= {"ai-service", "ai-service.chat"}
    assert all(r.trace == SESSION for r in milik_layanan)


def test_log_ringkasan_membawa_jenis_dan_periode(client, caplog):
    caplog.set_level(logging.INFO)
    client.get("/v1/summaries", params={"type": "sales", "period": "minggu_lalu"}, headers=KEY)
    milik_layanan = [r for r in caplog.records if r.name.startswith("ai-service")]
    assert milik_layanan and all(r.trace == "ringkasan-sales-minggu_lalu" for r in milik_layanan)


def test_jejak_tidak_bocor_ke_luar_permintaan(client, caplog):
    chat(client)
    logging.getLogger("ai-service").warning("di luar permintaan")
    assert caplog.records[-1].trace == "-"


def test_semua_record_punya_trace_dan_pemasangan_idempoten():
    factory = logging.getLogRecordFactory()
    pasang_jejak_log()
    pasang_jejak_log()
    assert logging.getLogRecordFactory() is factory
    record = logging.getLogger("pustaka.lain").makeRecord("pustaka.lain", logging.INFO, __file__, 1, "x", (), None)
    assert record.trace == "-"


# ---------- Error tak terduga ----------

def _error_layanan(caplog):
    return [r for r in caplog.records if r.name == "ai-service" and r.levelno >= logging.ERROR]


def test_crash_dicatat_jenis_dan_lokasi_tanpa_isi_pesan(client, caplog):
    res = chat(client, **{"X-Stub-Scenario": "crash"})
    assert res.status_code == 500
    error = _error_layanan(caplog)
    assert len(error) == 1
    pesan = error[0].getMessage()
    assert "jenis=RuntimeError" in pesan
    assert "routers/chat.py" in pesan and "app/stub.py" in pesan and "apply_failure_scenario" in pesan
    assert error[0].trace == SESSION
    assert error[0].exc_info is None                # tanpa traceback lengkap (yang memuat isi pesan)
    assert "Simulasi" not in caplog.text            # isi pesan RuntimeError dari stub.py


def test_validation_error_tidak_membocorkan_nilai(client, caplog, monkeypatch):
    """Pesan ValidationError pydantic memuat nilai input. Nilai itu tidak boleh sampai ke log."""
    async def rusak(message, channel, scenario):
        return ChatData(intent="NILAI-RAHASIA-123", confidence=0.9, reply="ok")   # intent tidak dikenal

    monkeypatch.setattr(chat_router, "build_chat_data", rusak)
    with pytest.raises(Exception, match="NILAI-RAHASIA-123"):   # pastikan pesannya memang memuat nilai itu
        ChatData(intent="NILAI-RAHASIA-123", confidence=0.9, reply="ok")
    res = chat(client)
    assert res.status_code == 500
    error = _error_layanan(caplog)
    assert len(error) == 1 and "jenis=ValidationError" in error[0].getMessage()
    assert "NILAI-RAHASIA" not in caplog.text


# ---------- Rantai lokasi error ----------

def test_crash_rantai_lokasi_pendek_hanya_frame_app(client, caplog):
    """Frame Starlette dan FastAPI dibuang: rantai diawali router kita dan berakhir di tempat error terjadi."""
    assert chat(client, **{"X-Stub-Scenario": "crash"}).status_code == 500
    [error] = _error_layanan(caplog)
    assert re.fullmatch(r"Error tak terduga jenis=RuntimeError "
                        r"lokasi=routers/chat\.py:\d+ chat > app/stub\.py:\d+ apply_failure_scenario",
                        error.getMessage())


def test_lokasi_frame_terdalam_di_luar_app_tetap_dicatat(client, caplog, monkeypatch):
    """Frame di luar app/ dibuang (Starlette, file tes, json/__init__.py), kecuali frame terdalam."""
    async def rusak(message, channel, scenario):
        json.loads("{rusak")    # error terjadi di dalam pustaka json

    monkeypatch.setattr(chat_router, "build_chat_data", rusak)
    assert chat(client).status_code == 500
    [error] = _error_layanan(caplog)
    assert re.fullmatch(r"Error tak terduga jenis=JSONDecodeError "
                        r"lokasi=routers/chat\.py:\d+ chat > json/decoder\.py:\d+ \w+", error.getMessage())


def test_lokasi_tanpa_frame_app_hanya_frame_terdalam():
    try:
        json.loads("{rusak")
    except ValueError as e:
        lokasi = lokasi_error(e)
    assert re.fullmatch(r"json/decoder\.py:\d+ \w+", lokasi)
    assert lokasi_error(RuntimeError("tidak pernah dilempar")) == "-"   # tanpa traceback


# ---------- Log uvicorn ----------

class _Tangkap(logging.Handler):
    """Handler dengan Formatter standar, yang biasanya mencetak traceback lengkap bila record membawa exc_info."""

    def __init__(self):
        super().__init__()
        self.setFormatter(logging.Formatter("%(levelname)s %(name)s %(message)s"))
        self.records: list[logging.LogRecord] = []
        self.teks: list[str] = []

    def emit(self, record):
        self.records.append(record)
        self.teks.append(self.format(record))


@pytest.fixture
def log_uvicorn():
    log = logging.getLogger("uvicorn.error")
    tangkap = _Tangkap()
    log.addHandler(tangkap)
    yield log, tangkap
    log.removeHandler(tangkap)


def _dilempar(pesan: str) -> RuntimeError:
    try:
        raise RuntimeError(pesan)
    except RuntimeError as e:
        return e


def test_uvicorn_error_asgi_menjadi_satu_baris_tanpa_isi_pesan(log_uvicorn):
    log, tangkap = log_uvicorn
    exc = _dilempar("RAHASIA-123")
    # Kontrol: tanpa filter, Formatter yang sama mencetak traceback beserta isi pesan exception.
    mentah = log.makeRecord(log.name, logging.ERROR, __file__, 1, "Exception in ASGI application\n", (),
                            (type(exc), exc, exc.__traceback__))
    assert "Traceback" in tangkap.format(mentah) and "RAHASIA-123" in tangkap.format(mentah)

    token = request_context.trace.set(SESSION)
    try:
        log.error("Exception in ASGI application\n", exc_info=exc)   # persis seperti uvicorn (h11_impl.py)
    finally:
        request_context.trace.reset(token)

    [record] = tangkap.records
    assert record.levelno == logging.ERROR
    assert record.exc_info is None and record.exc_text is None and record.stack_info is None
    [teks] = tangkap.teks
    assert teks == f"ERROR uvicorn.error Exception in ASGI application: RuntimeError trace={SESSION}"
    assert "RAHASIA-123" not in teks and "Traceback" not in teks


@pytest.mark.parametrize("pesan", ["Application startup failed. Exiting.", "Exception in 'lifespan' protocol\n"])
def test_uvicorn_record_lain_dibiarkan_utuh(log_uvicorn, pesan):
    log, tangkap = log_uvicorn
    exc = _dilempar("RAHASIA-123")
    log.error(pesan, exc_info=exc)
    [record] = tangkap.records
    assert record.msg == pesan and record.args == ()
    assert record.exc_info == (RuntimeError, exc, exc.__traceback__)
    [teks] = tangkap.teks
    assert teks.startswith(f"ERROR uvicorn.error {pesan}")
    assert "Traceback" in teks and "RuntimeError: RAHASIA-123" in teks


def test_filter_uvicorn_terpasang_tepat_sekali():
    log = logging.getLogger("uvicorn.error")
    assert sum(isinstance(f, SaringErrorAsgi) for f in log.filters) == 1   # sudah dipasang saat app.main di-import
    pasang_saring_log_uvicorn()
    pasang_saring_log_uvicorn()
    assert sum(isinstance(f, SaringErrorAsgi) for f in log.filters) == 1
