"""Pemilihan sumber data (BackendData, SampleData, UnavailableData) dan akibatnya untuk chat dan ringkasan.

Tanpa backend dan tanpa USE_SAMPLE_DATA, owner tidak boleh melihat angka contoh seolah-olah data toko.
"""
import asyncio
import dataclasses
import logging
import re

import pytest

import app.data_client as data_client
from app.chat_flow import MENYUSUL_REPLY
from app.data_client import BackendData, DataUnavailable, SampleData, UnavailableData
from app.llm_client import LLMResult
from app.stub import NO_DATA_REPLY, sample_reply_penjualan
from tests.conftest import KEY, FixedLLM

SESSION = "3f6c2a10-8b1e-4c7a-9e52-0d4f1a7b9c11"
TANPA_BACKEND = {"backend_url": "", "service_api_key": ""}


@pytest.fixture
def sumber(monkeypatch):
    """Ganti pengaturan sumber data, lalu pilih ulang sumbernya. get_data_source memakai lru_cache, jadi cache-nya
    dibersihkan sebelum dan sesudah tes (tes lain kembali memakai SampleData dari conftest.py)."""
    def _atur(**ubah):
        monkeypatch.setattr(data_client, "settings", dataclasses.replace(data_client.settings, **ubah))
        data_client.get_data_source.cache_clear()
        return data_client.get_data_source()
    yield _atur
    data_client.get_data_source.cache_clear()


def kirim(client, pesan):
    res = client.post("/v1/chat", json={"message": pesan, "session_id": SESSION}, headers=KEY)
    assert res.status_code == 200
    return res.json()["data"]


# ---------- Pemilihan sumber ----------

@pytest.mark.parametrize("pakai_contoh", [True, False])
def test_backend_terisi_memakai_backend(sumber, pakai_contoh):
    src = sumber(backend_url="http://backend.test/api/v1", service_api_key="kunci-layanan", use_sample_data=pakai_contoh)
    assert isinstance(src, BackendData) and src.is_sample is False


def test_tanpa_backend_dan_data_contoh_diizinkan_memakai_data_contoh(sumber):
    src = sumber(**TANPA_BACKEND, use_sample_data=True)
    assert isinstance(src, SampleData) and src.is_sample is True


@pytest.mark.parametrize("pengaturan", [
    TANPA_BACKEND,
    {"backend_url": "http://backend.test/api/v1", "service_api_key": ""},   # kunci lupa diisi
    {"backend_url": "", "service_api_key": "kunci-layanan"},
])
def test_tanpa_backend_lengkap_dan_tanpa_data_contoh_data_tidak_tersedia(sumber, pengaturan):
    src = sumber(**pengaturan, use_sample_data=False)
    assert isinstance(src, UnavailableData) and src.is_sample is False
    for ambil in (src.products(), src.products(fresh=True), src.price_history(data_client.GULA_ID)):
        with pytest.raises(DataUnavailable, match="BACKEND_URL atau SERVICE_API_KEY belum diisi"):
            asyncio.run(ambil)
    src.forget_products()  # tidak melakukan apa-apa, tidak error


def test_data_tidak_tersedia_diperingatkan_sekali_di_log(sumber, caplog):
    caplog.set_level(logging.WARNING, logger="ai-service.data")
    sumber(**TANPA_BACKEND, use_sample_data=False)
    data_client.get_data_source()   # dari cache: tidak mencatat lagi
    peringatan = [r for r in caplog.records if r.name == "ai-service.data" and r.levelno == logging.WARNING]
    assert len(peringatan) == 1
    assert "USE_SAMPLE_DATA=false" in peringatan[0].getMessage()


# ---------- Chat tanpa backend ----------

@pytest.mark.parametrize("pesan, intent", [
    ("harga gula pasir 1 kg berapa?", "tanya_produk"),
    ("naikin harga gula jadi 18rb", "ubah_harga"),
    ("batalin perubahan harga telur", "ubah_harga"),
])
def test_chat_tanpa_backend_fallback_tanpa_angka(client, sumber, pesan, intent):
    sumber(**TANPA_BACKEND, use_sample_data=False)
    data = kirim(client, pesan)
    assert data["intent"] == intent
    assert data["fallback"] is True
    assert data["reply"] == NO_DATA_REPLY
    assert data["action"] is None and data["sources"] == []
    assert not re.search(r"\d", data["reply"])


@pytest.mark.parametrize("pesan, intent", [
    ("omzet kemarin berapa?", "cek_penjualan"),
    ("kenapa omzet turun?", "analisis_bisnis"),
])
def test_penjualan_tanpa_backend_bukan_jawaban_contoh(client, sumber, pesan, intent):
    sumber(**TANPA_BACKEND, use_sample_data=False)
    data = kirim(client, pesan)
    assert data["intent"] == intent
    assert data["reply"] == MENYUSUL_REPLY
    assert data["reply"] != sample_reply_penjualan(intent)
    assert "Rp" not in data["reply"]


# ---------- Ringkasan tanpa data contoh ----------

@pytest.mark.parametrize("pengaturan", [
    {**TANPA_BACKEND, "use_sample_data": False},                                                 # UnavailableData
    {"backend_url": "http://backend.test/api/v1", "service_api_key": "kunci-layanan"},           # BackendData
])
@pytest.mark.parametrize("jenis", ["sales", "price_changes"])
@pytest.mark.parametrize("skenario", [None, "fallback"])
def test_ringkasan_bukan_data_contoh_facts_null_tanpa_llm(client, sumber, pasang_llm, pengaturan, jenis, skenario):
    llm = pasang_llm(FixedLLM(LLMResult("Omzet Rp3.100.000 dari 87 transaksi.", "ok", 0.1)))
    sumber(**pengaturan)
    headers = {**KEY, "X-Stub-Scenario": skenario} if skenario else KEY
    res = client.get("/v1/summaries", params={"type": jenis, "period": "kemarin"}, headers=headers)
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["facts"] is None
    assert data["fallback"] is True
    assert "Rp" not in data["text"]
    assert llm.calls == 0


def test_ringkasan_data_contoh_tetap_memakai_angka_contoh(client, sumber):
    sumber(**TANPA_BACKEND, use_sample_data=True)
    data = client.get("/v1/summaries", params={"type": "sales"}, headers=KEY).json()["data"]
    assert data["facts"]["revenue"] == 3_100_000 and data["fallback"] is False
