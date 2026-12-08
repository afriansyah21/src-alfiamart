"""Log aman: setiap baris membawa jejak (session_id), dan error tak terduga dicatat tanpa isi pesan exception."""
import dataclasses
import logging

import pytest

import app.data_client as data_client
import app.routers.chat as chat_router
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
