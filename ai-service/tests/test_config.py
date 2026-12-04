"""Pengaturan: gagal cepat untuk hal yang berbahaya, aman secara bawaan untuk sisanya."""
import pytest

from app.config import PLACEHOLDER_KEY, load_settings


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


def test_tanpa_kunci_llm_layanan_tetap_jalan(monkeypatch):
    monkeypatch.setenv("INTERNAL_API_KEY", "kunci-tes")
    monkeypatch.setenv("LLM_API_KEY", "")
    s = load_settings()
    assert s.llm_api_key == ""
    assert s.llm_timeout_s == 8.0
