"""Pengaturan: gagal cepat untuk hal yang berbahaya, aman secara bawaan untuk sisanya."""
import re
from pathlib import Path

import pytest

from app.config import PLACEHOLDER_KEY, load_settings

AI_SERVICE = Path(__file__).resolve().parents[1]


def test_kunci_internal_kosong_ditolak(monkeypatch):
    monkeypatch.setenv("INTERNAL_API_KEY", "")
    with pytest.raises(RuntimeError, match="belum diisi"):
        load_settings()


def test_kunci_internal_teks_contoh_ditolak(monkeypatch):
    monkeypatch.setenv("INTERNAL_API_KEY", PLACEHOLDER_KEY)
    with pytest.raises(RuntimeError, match="teks contoh"):
        load_settings()


def test_skenario_stub_mati_bila_tidak_diisi(monkeypatch):
    monkeypatch.setenv("INTERNAL_API_KEY", "kunci-tes")
    monkeypatch.delenv("STUB_SCENARIOS", raising=False)
    assert load_settings().stub_scenarios is False


def test_data_contoh_mati_bila_tidak_diisi(monkeypatch):
    monkeypatch.setenv("INTERNAL_API_KEY", "kunci-tes")
    monkeypatch.delenv("USE_SAMPLE_DATA", raising=False)
    assert load_settings().use_sample_data is False


def test_conftest_mengisi_semua_variabel_config():
    """Setiap variabel yang dibaca config.py harus diisi eksplisit di conftest.py, supaya .env lokal tidak terbaca."""
    dibaca = set(re.findall(r'(?:getenv|_flag)\("([A-Z_]+)"', (AI_SERVICE / "app" / "config.py").read_text("utf-8")))
    diisi = set(re.findall(r'^os\.environ\["([A-Z_]+)"\] = ', (AI_SERVICE / "tests" / "conftest.py").read_text("utf-8"),
                           re.MULTILINE))
    assert "USE_SAMPLE_DATA" in dibaca
    assert dibaca == diisi


def test_model_cadangan_kosong_bila_tidak_diisi(monkeypatch):
    """Kosong = percobaan kedua setelah error server memakai LLM_MODEL lagi (app/llm_client.py)."""
    monkeypatch.setenv("INTERNAL_API_KEY", "kunci-tes")
    monkeypatch.delenv("LLM_MODEL_CADANGAN", raising=False)
    assert load_settings().llm_model_cadangan == ""
    monkeypatch.setenv("LLM_MODEL_CADANGAN", "  gemini-cadangan  ")
    assert load_settings().llm_model_cadangan == "gemini-cadangan"


def test_skor_minimum_template_bawaan_0_75(monkeypatch):
    monkeypatch.setenv("INTERNAL_API_KEY", "kunci-tes")
    monkeypatch.delenv("RAG_TEMPLATE_MIN_SCORE", raising=False)
    monkeypatch.delenv("RAG_MIN_SCORE", raising=False)
    s = load_settings()
    assert (s.rag_min_score, s.rag_template_min_score) == (0.7, 0.75)


@pytest.mark.parametrize("template, minimum, dipakai", [
    ("0.8", "0.7", 0.8), ("1", "0.7", 1.0), ("0", "0.7", 0.7), ("0.6", "0.7", 0.7), ("0.75", "0.9", 0.9),
])
def test_skor_minimum_template_tidak_pernah_di_bawah_skor_minimum(monkeypatch, template, minimum, dipakai):
    monkeypatch.setenv("INTERNAL_API_KEY", "kunci-tes")
    monkeypatch.setenv("RAG_TEMPLATE_MIN_SCORE", template)
    monkeypatch.setenv("RAG_MIN_SCORE", minimum)
    assert load_settings().rag_template_min_score == dipakai


@pytest.mark.parametrize("template", ["-0.1", "1.5"])
def test_skor_minimum_template_di_luar_0_sampai_1_ditolak(monkeypatch, template):
    monkeypatch.setenv("INTERNAL_API_KEY", "kunci-tes")
    monkeypatch.setenv("RAG_TEMPLATE_MIN_SCORE", template)
    with pytest.raises(RuntimeError, match="RAG_TEMPLATE_MIN_SCORE"):
        load_settings()


def test_hedge_bawaan_3_5_detik(monkeypatch):
    monkeypatch.setenv("INTERNAL_API_KEY", "kunci-tes")
    monkeypatch.delenv("LLM_HEDGE_SECONDS", raising=False)
    monkeypatch.delenv("LLM_TIMEOUT_SECONDS", raising=False)
    assert load_settings().llm_hedge_s == 3.5


@pytest.mark.parametrize("hedge, batas", [("0", "8"), ("3.5", "8"), ("7.9", "8"), ("1", "2")])
def test_hedge_0_atau_di_bawah_batas_diterima(monkeypatch, hedge, batas):
    monkeypatch.setenv("INTERNAL_API_KEY", "kunci-tes")
    monkeypatch.setenv("LLM_HEDGE_SECONDS", hedge)
    monkeypatch.setenv("LLM_TIMEOUT_SECONDS", batas)
    assert load_settings().llm_hedge_s == float(hedge)


@pytest.mark.parametrize("hedge, batas", [("-1", "8"), ("8", "8"), ("9", "8"), ("3.5", "3"), ("nan", "8")],
                         ids=["negatif", "sama-dengan-batas", "lebih-dari-batas", "batas-diturunkan", "nan"])
def test_hedge_tidak_valid_ditolak(monkeypatch, hedge, batas):
    monkeypatch.setenv("INTERNAL_API_KEY", "kunci-tes")
    monkeypatch.setenv("LLM_HEDGE_SECONDS", hedge)
    monkeypatch.setenv("LLM_TIMEOUT_SECONDS", batas)
    with pytest.raises(RuntimeError, match="LLM_HEDGE_SECONDS"):
        load_settings()


def test_tanpa_kunci_llm_layanan_tetap_jalan(monkeypatch):
    monkeypatch.setenv("INTERNAL_API_KEY", "kunci-tes")
    monkeypatch.setenv("LLM_API_KEY", "")
    s = load_settings()
    assert s.llm_api_key == ""
    assert s.llm_timeout_s == 8.0
