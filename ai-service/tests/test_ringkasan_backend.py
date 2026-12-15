"""GET /v1/summaries dengan data asli (BackendData + MockTransport), teks template, dan kontrak yang tidak berubah.

Waktu "sekarang" dibuat tetap 9 Desember 2026 pukul 10.00 WIB, jadi "kemarin" = 8 Desember (data uji 2 dan 3 di
tests/data_uji.py) dan periode pembandingnya 7 Desember.
"""
import json
import logging
from datetime import datetime
from pathlib import Path

import httpx
import pytest

import app.routers.summaries as summaries
from app.data_client import BackendData
from app.guard import angka_asing
from app.llm_client import LLMResult
from app.periods import WIB
from app.ringkasan import siapkan_fakta, teks_template
from app.schemas import (
    BranchSales, PriceChangeFacts, PriceChangeItem, SalesFacts, SummaryData, SummaryPeriod, TopProduct,
)
from tests.conftest import KEY, EchoLLM, FixedLLM
from tests.data_uji import HARGA_8_DES, NOW, PENJUALAN_7_DES, PENJUALAN_8_DES, handler_ekspor

TEKS_PENJUALAN = ("Kemarin (8 Desember 2026) ada 3 transaksi dengan 19 item terjual, omzet Rp120.000, naik 20,0% "
                  "dibanding periode sebelumnya. Alfiamart 1 Rp72.500 dan Alfiamart 2 Rp47.500. "
                  "Terlaris: Kopi sachet (10 terjual).")
TEKS_HARGA = ("Kemarin (8 Desember 2026) ada 2 perubahan harga. Beras 5 kg: produk baru, harga Rp68.000 dan "
              "Gula pasir 1 kg: Rp17.000 menjadi Rp18.000.")
LLM_GAGAL = LLMResult(None, "kuota", 0.1)


@pytest.fixture
def backend(monkeypatch):
    """Pasang BackendData dengan MockTransport sebagai sumber data ringkasan, dan tetapkan waktu sekarang."""
    def _pasang(transaksi=None, harga=None):
        handler, diterima = handler_ekspor(transaksi, harga)
        sumber = BackendData("http://backend.test/api/v1", "kunci-layanan", 5, transport=httpx.MockTransport(handler))
        monkeypatch.setattr(summaries, "get_data_source", lambda: sumber)
        monkeypatch.setattr(summaries, "now_wib", lambda: NOW)
        return diterima
    return _pasang


def ringkasan(client, jenis="sales", period="kemarin"):
    res = client.get("/v1/summaries", params={"type": jenis, "period": period}, headers=KEY)
    assert res.status_code == 200
    return res.json()["data"]


DATA_PENJUALAN = {"2026-12-08": PENJUALAN_8_DES, "2026-12-07": PENJUALAN_7_DES}
DATA_HARGA = {"2026-12-08": HARGA_8_DES}


# ---------- Penjualan ----------

def test_fakta_penjualan_sesuai_hitungan_manual(client, backend):
    diterima = backend(transaksi=DATA_PENJUALAN)
    data = ringkasan(client)
    assert data["facts"] == {
        "transactions": 3, "total_items": 19, "revenue": 120000, "revenue_change_pct": 20.0,
        "top_products": [{"sku": "KPI-SCT", "name": "Kopi sachet", "qty": 10},
                         {"sku": "MIE-GRG", "name": "Mi instan goreng", "qty": 5},
                         {"sku": "GLA-1KG", "name": "Gula pasir 1 kg", "qty": 3},
                         {"sku": "TLR-1KG", "name": "Telur ayam 1 kg", "qty": 1}],
        "by_branch": {"alfiamart1": {"revenue": 72500, "total_items": 17},
                      "alfiamart2": {"revenue": 47500, "total_items": 2}},
    }
    assert data["period"] == {"name": "kemarin", "from": "2026-12-08T00:00:00+07:00",
                              "to": "2026-12-08T23:59:59.999000+07:00"}
    assert data["generated_at"] == "2026-12-09T10:00:00+07:00"
    assert sorted(r.url.params["from"] for r in diterima) == ["2026-12-07T00:00:00.000+07:00",
                                                              "2026-12-08T00:00:00.000+07:00"]


def test_llm_berhasil_teks_llm_tanpa_fallback(client, backend, pasang_llm):
    llm = pasang_llm(EchoLLM())
    backend(transaksi=DATA_PENJUALAN)
    data = ringkasan(client)
    assert llm.calls == 1
    assert data["fallback"] is False
    assert data["text"] != TEKS_PENJUALAN and "Rp120.000" in data["text"]


def test_llm_gagal_teks_template_dengan_fallback(client, backend, pasang_llm):
    llm = pasang_llm(FixedLLM(LLM_GAGAL))
    backend(transaksi=DATA_PENJUALAN)
    data = ringkasan(client)
    assert llm.calls == 1
    assert data["fallback"] is True
    assert data["text"] == TEKS_PENJUALAN


def test_teks_llm_ditolak_penjaga_memakai_template(client, backend, pasang_llm):
    pasang_llm(FixedLLM(LLMResult("Omzet kemarin sekitar 3,1 juta dari 3 transaksi.", "ok", 0.1)))
    backend(transaksi=DATA_PENJUALAN)
    data = ringkasan(client)
    assert data["fallback"] is True and data["text"] == TEKS_PENJUALAN
    assert data["facts"]["revenue"] == 120000   # angka tidak pernah diubah LLM


def test_log_penjaga_hanya_jumlah_angka(client, backend, pasang_llm, caplog):
    """Teks LLM: '3,1' tidak ada di data (asing), '120.000' dan '20,0' wajib tetapi tidak disebut (hilang).
    Log hanya memuat jumlahnya, bukan angka bisnis dari jawaban LLM maupun dari data."""
    pasang_llm(FixedLLM(LLMResult("Omzet kemarin sekitar 3,1 juta dari 3 transaksi.", "ok", 0.1)))
    backend(transaksi=DATA_PENJUALAN)
    assert ringkasan(client)["fallback"] is True
    baris = [r.getMessage() for r in caplog.records if r.name == "ai-service.ringkasan"]
    assert baris == ["ringkasan ditolak penjaga type=sales angka_asing=1 angka_hilang=2"]
    for angka in ("3,1", "120.000", "20,0"):
        assert angka not in caplog.text


def test_tanpa_transaksi_teks_pasti_tanpa_llm(client, backend, pasang_llm):
    llm = pasang_llm(FixedLLM(LLMResult("tidak boleh dipakai", "ok", 0.1)))
    backend(transaksi={"2026-12-07": PENJUALAN_7_DES})
    data = ringkasan(client)
    assert llm.calls == 0
    assert data["fallback"] is False
    assert data["text"] == "Belum ada transaksi untuk kemarin, 8 Desember 2026."
    assert data["facts"]["transactions"] == 0 and data["facts"]["revenue_change_pct"] == -100.0


def test_pembanding_gagal_fakta_tetap_ada_tanpa_persen(client, backend, pasang_llm):
    pasang_llm(FixedLLM(LLM_GAGAL))
    backend(transaksi={"2026-12-08": PENJUALAN_8_DES, "2026-12-07": httpx.Response(401, json={"success": False})})
    data = ringkasan(client)
    assert data["facts"]["revenue"] == 120000 and data["facts"]["revenue_change_pct"] is None
    assert data["text"] == ("Kemarin (8 Desember 2026) ada 3 transaksi dengan 19 item terjual, omzet Rp120.000. "
                            "Alfiamart 1 Rp72.500 dan Alfiamart 2 Rp47.500. Terlaris: Kopi sachet (10 terjual).")


@pytest.mark.parametrize("gangguan", [httpx.Response(401, json={"success": False}),
                                      httpx.Response(503, json={"success": False}),
                                      httpx.Response(200, text="bukan json")])
@pytest.mark.parametrize("jenis", ["sales", "price_changes"])
def test_backend_gagal_facts_null_tanpa_llm(client, backend, pasang_llm, gangguan, jenis):
    llm = pasang_llm(FixedLLM(LLMResult("Omzet Rp3.100.000 dari 87 transaksi.", "ok", 0.1)))
    backend(transaksi={"2026-12-08": gangguan, "2026-12-07": gangguan}, harga={"2026-12-08": gangguan})
    data = ringkasan(client, jenis)
    assert data["facts"] is None
    assert data["fallback"] is True
    assert data["text"] == "Ringkasan belum tersedia karena data belum bisa diambil. Coba lagi beberapa menit lagi."
    assert llm.calls == 0


# ---------- Perubahan harga ----------

def test_fakta_perubahan_harga_sesuai_hitungan_manual(client, backend, pasang_llm):
    pasang_llm(FixedLLM(LLM_GAGAL))
    backend(harga=DATA_HARGA)
    data = ringkasan(client, "price_changes")
    assert data["facts"] == {"changes_count": 2, "items": [
        {"sku": "BRS-5KG", "name": "Beras 5 kg", "old_price": None, "new_price": 68000,
         "changed_at": "2026-12-08T11:00:00+07:00"},
        {"sku": "GLA-1KG", "name": "Gula pasir 1 kg", "old_price": 17000, "new_price": 18000,
         "changed_at": "2026-12-08T10:00:00+07:00"},
    ]}
    assert data["fallback"] is True and data["text"] == TEKS_HARGA


def test_perubahan_harga_ditulis_llm(client, backend, pasang_llm):
    llm = pasang_llm(EchoLLM())
    backend(harga=DATA_HARGA)
    data = ringkasan(client, "price_changes")
    assert llm.calls == 1 and data["fallback"] is False and "Rp18.000" in data["text"]


def test_tanpa_perubahan_harga_teks_pasti_tanpa_llm(client, backend, pasang_llm):
    llm = pasang_llm(FixedLLM(LLMResult("tidak boleh dipakai", "ok", 0.1)))
    backend(harga={})
    data = ringkasan(client, "price_changes")
    assert llm.calls == 0 and data["fallback"] is False
    assert data["text"] == "Tidak ada perubahan harga untuk kemarin, 8 Desember 2026."


# ---------- Log ----------

def test_log_ringkasan_tanpa_angka_bisnis_dan_nama_produk(client, backend, caplog, pasang_llm):
    caplog.set_level(logging.INFO)
    pasang_llm(FixedLLM(LLM_GAGAL))
    backend(transaksi=DATA_PENJUALAN, harga=DATA_HARGA)
    ringkasan(client)
    ringkasan(client, "price_changes")
    baris = [r.getMessage() for r in caplog.records if r.name.startswith("ai-service")]
    assert "summary type=sales period=kemarin sumber=backend fallback=True" in baris
    assert "summary type=price_changes period=kemarin sumber=backend fallback=True" in baris
    assert "fakta penjualan periode=kemarin baris=5 baris_pembanding=2" in baris
    teks = "\n".join(baris)
    for rahasia in ("120000", "120.000", "72500", "72.500", "Kopi", "Gula", "Beras", "kunci-layanan", "backend.test"):
        assert rahasia not in teks


# ---------- Teks template ----------

def _data(facts, name="kemarin", start=datetime(2026, 12, 8, tzinfo=WIB),
          end=datetime(2026, 12, 8, 23, 59, 59, 999000, tzinfo=WIB)):
    jenis = "sales" if isinstance(facts, SalesFacts) else "price_changes"
    return SummaryData(type=jenis, period=SummaryPeriod(name=name, from_=start, to=end), facts=facts, text="-",
                       generated_at=NOW)


def _penjualan(pct):
    return SalesFacts(transactions=2, total_items=3, revenue=50000, revenue_change_pct=pct,
                      top_products=[TopProduct(sku="A", name="Beras 5 kg", qty=2)],
                      by_branch={"alfiamart1": BranchSales(revenue=50000, total_items=3),
                                 "alfiamart2": BranchSales(revenue=0, total_items=0)})


def test_template_penjualan_turun_sama_dan_rentang_tanggal():
    assert ", turun 12,5% dibanding" in teks_template(_data(_penjualan(-12.5)))
    assert ", sama dengan periode sebelumnya." in teks_template(_data(_penjualan(0.0)))
    teks = teks_template(_data(_penjualan(None), name="minggu_lalu", start=datetime(2026, 11, 30, tzinfo=WIB)))
    assert teks == ("Minggu lalu (30 November 2026 sampai 8 Desember 2026) ada 2 transaksi dengan 3 item terjual, "
                    "omzet Rp50.000. Alfiamart 1 Rp50.000 dan Alfiamart 2 Rp0. Terlaris: Beras 5 kg (2 terjual).")


def test_template_perubahan_harga_lebih_dari_lima():
    items = [PriceChangeItem(sku=f"P{n}", name=f"Produk {n}", old_price=1000 * n, new_price=1000 * n + 500,
                             changed_at=NOW) for n in range(1, 8)]
    teks = teks_template(_data(PriceChangeFacts(changes_count=25, items=items)))
    assert teks == ("Kemarin (8 Desember 2026) ada 25 perubahan harga. Produk 1: Rp1.000 menjadi Rp1.500, "
                    "Produk 2: Rp2.000 menjadi Rp2.500, Produk 3: Rp3.000 menjadi Rp3.500, "
                    "Produk 4: Rp4.000 menjadi Rp4.500, Produk 5: Rp5.000 menjadi Rp5.500, dan 20 lainnya.")
    satu = teks_template(_data(PriceChangeFacts(changes_count=1, items=items[:1])))
    assert satu == "Kemarin (8 Desember 2026) ada 1 perubahan harga. Produk 1: Rp1.000 menjadi Rp1.500."


def test_produk_baru_ditulis_harga_di_template_dan_fakta_llm():
    items = [PriceChangeItem(sku="BRS-5KG", name="Beras 5 kg", old_price=None, new_price=68000, changed_at=NOW),
             PriceChangeItem(sku="GLA-1KG", name="Gula pasir 1 kg", old_price=17000, new_price=18000, changed_at=NOW)]
    data = _data(PriceChangeFacts(changes_count=2, items=items))
    fakta, _, _ = siapkan_fakta(data)
    assert fakta["perubahan"] == ["Beras 5 kg: produk baru, harga Rp68.000",
                                  "Gula pasir 1 kg: Rp17.000 menjadi Rp18.000"]
    assert teks_template(data) == TEKS_HARGA


def test_template_data_kosong_memakai_teks_tanpa_data():
    kosong = SalesFacts(transactions=0, total_items=0, revenue=0)
    assert teks_template(_data(kosong)) == "Belum ada transaksi untuk kemarin, 8 Desember 2026."
    assert teks_template(_data(PriceChangeFacts(changes_count=0))) == \
        "Tidak ada perubahan harga untuk kemarin, 8 Desember 2026."


def test_template_lolos_penjaga_angka_dari_fakta():
    """Teks template hanya memakai angka dari fakta, jadi lolos pemeriksaan yang sama dengan teks LLM."""
    data = _data(_penjualan(-12.5))
    fakta, _, _ = siapkan_fakta(data)
    assert angka_asing(teks_template(data), json.dumps(fakta, ensure_ascii=False)) == set()


# ---------- Kontrak tidak berubah ----------

def _komponen_terpakai(spec: dict, path: str) -> dict:
    komponen, terlihat = spec["components"]["schemas"], set()

    def jelajah(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == "$ref" and isinstance(v, str):
                    nama = v.rsplit("/", 1)[1]
                    if nama not in terlihat:
                        terlihat.add(nama)
                        jelajah(komponen[nama])
                else:
                    jelajah(v)
        elif isinstance(o, list):
            for v in o:
                jelajah(v)

    jelajah(spec["paths"][path])
    return {"path": spec["paths"][path], "components": {k: komponen[k] for k in sorted(terlihat)}}


def test_skema_openapi_ringkasan_sama_dengan_sebelum_l4(client):
    """Potret diambil sebelum tugas L4 (tests/snapshot_openapi_ringkasan.json): path /v1/summaries beserta semua
    skema yang dirujuknya (SummaryResponse, SummaryData, SalesFacts, ..., ErrorResponse).
    Diperbarui L9 (15 Des): hanya keterangan (description) yang berubah."""
    sebelum = json.loads((Path(__file__).parent / "snapshot_openapi_ringkasan.json").read_text(encoding="utf-8"))
    sekarang = _komponen_terpakai(client.get("/openapi.json").json(), "/v1/summaries")
    assert "SummaryResponse" in sekarang["components"]
    assert sekarang == sebelum
