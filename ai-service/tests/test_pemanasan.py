"""Saat layanan menyala: identitas kunci LLM di log dan pemanasan Gemini di latar belakang (app/main.py: lifespan).

TestClient dipakai sebagai context manager supaya lifespan (startup dan shutdown) ikut berjalan. LLM tiruan dipasang
lewat main.get_llm; Gemini asli tidak pernah dipanggil.
"""
import asyncio
import dataclasses
import logging
import threading
import time

import pytest
from fastapi.testclient import TestClient

import app.main as main
from app.llm_client import LLMResult

KUNCI_TIRUAN = "AQ." + "PENANDA" * 5     # 38 karakter; teks penanda setelah 3 karakter pertama tidak boleh tercatat


class LLMPemanasan:
    """LLM tiruan yang mencatat panggilan pemanasan. perilaku: ok, error, atau lambat."""

    def __init__(self, perilaku="ok", enabled=True):
        self.perilaku, self.enabled = perilaku, enabled
        self.calls: list[dict] = []
        self.dipanggil = threading.Event()   # diisi dari event loop TestClient, ditunggu dari thread tes
        self.urutan: list[str] = []

    async def write(self, system_instruction, content, **kwargs):
        self.calls.append(kwargs)
        self.dipanggil.set()
        if self.perilaku == "error":
            raise RuntimeError("RAHASIA-PEMANASAN")
        if self.perilaku == "lambat":
            try:
                await asyncio.sleep(30)
            except asyncio.CancelledError:
                self.urutan.append("dibatalkan")
                raise
        return LLMResult("ok", "ok", 0.01)

    async def aclose(self):
        self.urutan.append("ditutup")


@pytest.fixture
def pasang_llm_startup(monkeypatch, caplog):
    caplog.set_level(logging.INFO)

    def _pasang(llm, kunci=""):
        monkeypatch.setattr(main, "get_llm", lambda: llm)
        monkeypatch.setattr(main, "settings", dataclasses.replace(main.settings, llm_api_key=kunci))
        return llm
    return _pasang


def _baris(caplog, awalan):
    return [r.getMessage() for r in caplog.records if r.getMessage().startswith(awalan)]


# ---------- Identitas kunci (G.2) ----------

def test_log_startup_memuat_panjang_dan_awalan_kunci_saja(pasang_llm_startup, caplog):
    pasang_llm_startup(LLMPemanasan(), kunci=KUNCI_TIRUAN)
    with TestClient(main.app) as c:
        assert c.get("/health").status_code == 200
    [baris] = _baris(caplog, "LLM aktif")
    assert baris.endswith(", kunci 38 karakter, awalan AQ.")
    assert "PENANDA" not in caplog.text


@pytest.mark.parametrize("cadangan, hedge, akhir", [
    ("gemini-cadangan", 3.5, "model=gemini-cadangan, hedging aktif setelah 3.5 detik, diulang untuk error server dan "
                             "kuota"),
    ("", 3.5, "(LLM_MODEL_CADANGAN kosong), hedging mati, diulang hanya untuk error server"),
], ids=["hedging-aktif", "tanpa-cadangan"])
def test_log_startup_mencatat_status_hedging_dan_model(pasang_llm_startup, caplog, monkeypatch, cadangan, hedge, akhir):
    pasang_llm_startup(LLMPemanasan(), kunci=KUNCI_TIRUAN)
    monkeypatch.setattr(main, "settings", dataclasses.replace(main.settings, llm_model_cadangan=cadangan,
                                                              llm_hedge_s=hedge))
    with TestClient(main.app) as c:
        assert c.get("/health").status_code == 200
    [baris] = _baris(caplog, "LLM percobaan kedua: ")
    assert baris.endswith(akhir)
    assert "PENANDA" not in caplog.text


# ---------- Pemanasan (G.3) ----------

def test_pemanasan_dipanggil_tepat_sekali_dengan_batas_20_detik(pasang_llm_startup, caplog):
    llm = pasang_llm_startup(LLMPemanasan(), kunci=KUNCI_TIRUAN)
    with TestClient(main.app) as c:
        assert llm.dipanggil.wait(2)
        assert c.get("/health").status_code == 200
    assert len(llm.calls) == 1
    assert llm.calls[0]["timeout_s"] == 20
    assert llm.calls[0]["max_output_tokens"] == 64
    assert llm.calls[0]["satu_percobaan"] is True   # tanpa ulang dan tanpa hedging
    assert len(_baris(caplog, "llm pemanasan ok detik=")) == 1
    assert llm.urutan == ["ditutup"]


def test_llm_nonaktif_tanpa_pemanasan(pasang_llm_startup, caplog):
    llm = pasang_llm_startup(LLMPemanasan(enabled=False))
    with TestClient(main.app) as c:
        assert c.get("/health").status_code == 200
    assert llm.calls == []
    assert not [r for r in caplog.records if "pemanasan" in r.getMessage()]


def test_pemanasan_error_tidak_memengaruhi_layanan(pasang_llm_startup, caplog):
    llm = pasang_llm_startup(LLMPemanasan("error"), kunci=KUNCI_TIRUAN)
    with TestClient(main.app) as c:
        assert llm.dipanggil.wait(2)
        assert c.get("/health").status_code == 200
    assert _baris(caplog, "llm pemanasan gagal kategori=jaringan detik=")
    assert "RAHASIA-PEMANASAN" not in caplog.text
    assert not [r for r in caplog.records if r.levelno >= logging.ERROR]


def test_pemanasan_lambat_tidak_menahan_startup_dan_dibatalkan_saat_berhenti(pasang_llm_startup, caplog):
    llm = pasang_llm_startup(LLMPemanasan("lambat"), kunci=KUNCI_TIRUAN)
    mulai = time.monotonic()
    with TestClient(main.app) as c:
        assert c.get("/health").status_code == 200
        assert time.monotonic() - mulai < 2          # tidak menunggu pemanasan (30 detik)
        assert llm.dipanggil.wait(2)
    assert time.monotonic() - mulai < 5              # berhenti tanpa menunggu pemanasan selesai
    assert llm.urutan == ["dibatalkan", "ditutup"]   # tugas dibatalkan dulu, baru klien LLM ditutup
    assert _baris(caplog, "llm pemanasan dibatalkan karena layanan berhenti")
    assert not _baris(caplog, "llm pemanasan ok") and not _baris(caplog, "llm pemanasan gagal")
    assert not [r for r in caplog.records if r.levelno >= logging.ERROR]
