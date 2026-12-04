"""Ringkasan: LLM menulis, kode yang menjaga. Semua memakai LLM tiruan dari conftest.py."""
import asyncio
from datetime import datetime

from app.guard import angka_asing, rapikan
from app.llm_client import LLMResult
from app.periods import WIB
from app.ringkasan import nama_cabang, rupiah, tulis_ringkasan
from app.stub import build_summary
from tests.conftest import KEY, FixedLLM

PARAMS = {"type": "sales", "period": "kemarin"}
TEKS_TEMPLATE_AWAL = "Kemarin terjual 142 item"


def _ringkasan(client, params=PARAMS, headers=KEY):
    res = client.get("/v1/summaries", params=params, headers=headers)
    assert res.status_code == 200
    return res.json()["data"]


def test_llm_berhasil_teks_diganti_dan_angka_tetap(client):
    data = _ringkasan(client)
    assert data["fallback"] is False
    assert not data["text"].startswith(TEKS_TEMPLATE_AWAL)  # bukan template lagi
    assert "Rp3.100.000" in data["text"] and data["facts"]["revenue"] == 3_100_000


def test_llm_gagal_memakai_template(client, pasang_llm):
    fake = pasang_llm(FixedLLM(LLMResult(None, "kuota", 0.1)))
    data = _ringkasan(client)
    assert fake.calls == 1
    assert data["fallback"] is True and data["text"].startswith(TEKS_TEMPLATE_AWAL)


def test_angka_karangan_ditolak(client, pasang_llm):
    pasang_llm(FixedLLM(LLMResult("Omzet sekitar 3,1 juta dari 87 transaksi, naik 8,2%.", "ok", 0.1)))
    data = _ringkasan(client)
    assert data["fallback"] is True and data["text"].startswith(TEKS_TEMPLATE_AWAL)


def test_angka_wajib_hilang_ditolak(client, pasang_llm):
    pasang_llm(FixedLLM(LLMResult("Penjualan kemarin berjalan lancar di kedua cabang.", "ok", 0.1)))
    assert _ringkasan(client)["fallback"] is True


def test_format_markdown_dibuang(client, pasang_llm):
    pasang_llm(FixedLLM(LLMResult("**Omzet** Rp3.100.000 dari 87 transaksi, naik 8,2%.", "ok", 0.1)))
    data = _ringkasan(client)
    assert data["fallback"] is False and "*" not in data["text"]


def test_skenario_uji_tidak_memanggil_llm(client, pasang_llm):
    fake = pasang_llm(FixedLLM(LLMResult("tidak boleh dipakai", "ok", 0.1)))
    for skenario in ("fallback", "no_data"):
        _ringkasan(client, headers={**KEY, "X-Stub-Scenario": skenario})
    assert fake.calls == 0


def test_ringkasan_perubahan_harga_ditulis_llm(client):
    data = _ringkasan(client, params={"type": "price_changes", "period": "kemarin"})
    assert data["fallback"] is False and "Rp18.000" in data["text"]


def test_tanpa_transaksi_tidak_memanggil_llm():
    data = build_summary("sales", "kemarin", datetime(2026, 12, 4, 10, tzinfo=WIB), None)
    data = data.model_copy(update={"facts": data.facts.model_copy(update={"transactions": 0})})
    fake = FixedLLM(LLMResult("tidak boleh dipakai", "ok", 0.1))
    hasil = asyncio.run(tulis_ringkasan(fake, data))
    assert fake.calls == 0 and hasil.fallback is False
    assert hasil.text == "Belum ada transaksi untuk kemarin, 3 Desember 2026."


def test_bantuan_format():
    assert rupiah(3_100_000) == "Rp3.100.000"
    assert nama_cabang("alfiamart2") == "Alfiamart 2"
    assert angka_asing("omzet 3,1 juta", "omzet Rp3.100.000") == {"3,1"}
    panjang = "Kalimat pertama. " * 100
    assert len(rapikan(panjang)) <= 1000 and rapikan(panjang).endswith(".")
