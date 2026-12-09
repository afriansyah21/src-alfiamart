"""Klien data untuk ringkasan: /export/transactions dan /export/price-history berhalaman (app/data_client.py).

Semua memakai httpx.MockTransport, tanpa backend sungguhan.
"""
import asyncio
import dataclasses
import time
from datetime import datetime
from uuid import UUID

import httpx
import pytest

import app.data_client as data_client
from app.data_client import (
    BATAS_PER_HALAMAN, MAKS_HALAMAN, BackendData, DataUnavailable, PriceChangeRow, SaleItem, SampleData,
    UnavailableData,
)
from app.periods import WIB
from app.request_context import mulai_permintaan
from tests.data_uji import GULA, HARGA_8_DES, PENJUALAN_8_DES, ekspor, item, riwayat

AWAL = datetime(2026, 12, 8, tzinfo=WIB)
AKHIR = datetime(2026, 12, 8, 23, 59, 59, 999000, tzinfo=WIB)
TOLERANSI_S = 0.15


def klien(handler, timeout_s=5.0):
    return BackendData("http://backend.test/api/v1", "kunci-layanan", timeout_s, transport=httpx.MockTransport(handler))


def per_halaman(halaman: dict[int, httpx.Response]):
    """Handler yang menjawab menurut parameter page, dan mencatat setiap permintaan."""
    diterima = []

    def handler(req):
        diterima.append(req)
        return halaman[int(req.url.params["page"])]
    return handler, diterima


def baris_ke(n: int) -> dict:
    return item(n, "alfiamart1", GULA, 1, 17500, 17500)


# ---------- Berhalaman ----------

def test_tiga_halaman_digabung_dengan_parameter_yang_benar():
    assert BATAS_PER_HALAMAN == 5000 and MAKS_HALAMAN == 20
    total = 5000 + 5000 + 3
    handler, diterima = per_halaman({
        1: ekspor([baris_ke(n) for n in range(0, 5000)], page=1, total=total),
        2: ekspor([baris_ke(n) for n in range(5000, 10000)], page=2, total=total),
        3: ekspor([baris_ke(n) for n in range(10000, 10003)], page=3, total=total),
    })
    hasil = asyncio.run(klien(handler).transactions(AWAL, AKHIR))
    assert len(hasil) == 10003
    assert [h.transaction_id for h in hasil[:2]] == [UUID(baris_ke(0)["transaction_id"]), UUID(baris_ke(1)["transaction_id"])]
    assert hasil[-1].transaction_id == UUID(baris_ke(10002)["transaction_id"])
    assert [r.url.params["page"] for r in diterima] == ["1", "2", "3"]
    for r in diterima:
        assert r.url.path == "/api/v1/export/transactions"
        assert r.url.params["from"] == "2026-12-08T00:00:00.000+07:00"
        assert r.url.params["to"] == "2026-12-08T23:59:59.999+07:00"
        assert r.url.params["limit"] == "5000"
        assert r.headers["X-Service-Key"] == "kunci-layanan"


def test_berhenti_saat_jumlah_baris_mencapai_meta_total():
    handler, diterima = per_halaman({1: ekspor([baris_ke(n) for n in range(5000)], total=5000)})
    assert len(asyncio.run(klien(handler).transactions(AWAL, AKHIR))) == 5000
    assert len(diterima) == 1   # halaman penuh, tetapi total sudah tercapai: halaman 2 tidak diminta


def test_berhenti_saat_halaman_kurang_dari_limit_walau_meta_tidak_ada():
    handler, diterima = per_halaman({1: httpx.Response(200, json={"success": True, "data": [baris_ke(1)]})})
    assert len(asyncio.run(klien(handler).transactions(AWAL, AKHIR))) == 1
    assert len(diterima) == 1


def test_lebih_dari_20_halaman_data_tidak_tersedia(monkeypatch):
    monkeypatch.setattr(data_client, "BATAS_PER_HALAMAN", 2)
    diterima = []

    def handler(req):
        diterima.append(req)
        return ekspor([baris_ke(1), baris_ke(2)], page=int(req.url.params["page"]), limit=2, total=1000)

    with pytest.raises(DataUnavailable, match="lebih dari 20 halaman"):
        asyncio.run(klien(handler).transactions(AWAL, AKHIR))
    assert len(diterima) == 20


def test_semua_halaman_berbagi_satu_anggaran(monkeypatch):
    """Anggaran 0,5 detik, setiap halaman 0,1 detik, data tidak habis-habis: gagal dalam batas anggaran, bukan
    0,5 detik per halaman."""
    monkeypatch.setattr(data_client, "BATAS_PER_HALAMAN", 1)
    diterima = []

    async def lambat(req):
        diterima.append(req)
        await asyncio.sleep(0.1)
        return ekspor([baris_ke(1)], limit=1, total=1000)

    async def satu_permintaan():
        mulai_permintaan("tes-anggaran-halaman", 0.5)
        mulai = time.monotonic()
        with pytest.raises(DataUnavailable):
            await klien(lambat).transactions(AWAL, AKHIR)
        return time.monotonic() - mulai

    assert asyncio.run(satu_permintaan()) <= 0.5 + TOLERANSI_S
    assert 1 <= len(diterima) < MAKS_HALAMAN


def test_halaman_kedua_gangguan_sementara_diulang_sekali():
    total = 5001
    hasil_halaman_2 = iter([httpx.Response(503, json={"success": False}), ekspor([baris_ke(5000)], page=2, total=total)])
    diterima = []

    def handler(req):
        diterima.append(req)
        if req.url.params["page"] == "1":
            return ekspor([baris_ke(n) for n in range(5000)], total=total)
        return next(hasil_halaman_2)

    assert len(asyncio.run(klien(handler).transactions(AWAL, AKHIR))) == 5001
    assert [r.url.params["page"] for r in diterima] == ["1", "2", "2"]


# ---------- Isi baris transaksi ----------

def test_hanya_field_yang_dipakai_yang_disimpan():
    handler, _ = per_halaman({1: ekspor(PENJUALAN_8_DES)})
    hasil = asyncio.run(klien(handler).transactions(AWAL, AKHIR))
    assert [f.name for f in dataclasses.fields(SaleItem)] == [
        "transaction_id", "occurred_at", "branch", "product_id", "sku", "name", "qty", "subtotal"]
    pertama = hasil[0]
    assert pertama == SaleItem(
        transaction_id=UUID("aaaaaaaa-0000-4000-8000-000000000001"),
        occurred_at=datetime(2026, 12, 8, 8, 15, tzinfo=WIB), branch="alfiamart1", product_id=UUID(GULA),
        sku="GLA-1KG", name="Gula pasir 1 kg", qty=2, subtotal=35000)
    assert pertama.occurred_at.tzinfo is not None
    assert "Kasir Rahasia" not in repr(hasil)


@pytest.mark.parametrize("ubah, jenis", [
    ({"branch": "alfiamart3-RAHASIA"}, "ValueError"),
    ({"branch": None}, "TypeError"),
    ({"qty": "2"}, "TypeError"),
    ({"qty": 0}, "ValueError"),
    ({"subtotal": 1.5}, "TypeError"),
    ({"subtotal": True}, "TypeError"),
    ({"occurred_at": "RAHASIA-bukan-tanggal"}, "ValueError"),
    ({"occurred_at": "2026-12-08T08:15:00"}, "ValueError"),    # tanpa zona waktu
    ({"product_id": "RAHASIA-bukan-uuid"}, "ValueError"),
])
def test_baris_transaksi_salah_data_tidak_tersedia_tanpa_nilai_data(ubah, jenis):
    rusak = {**PENJUALAN_8_DES[0], **ubah}
    handler, _ = per_halaman({1: ekspor([PENJUALAN_8_DES[1], rusak])})
    with pytest.raises(DataUnavailable) as e:
        asyncio.run(klien(handler).transactions(AWAL, AKHIR))
    assert str(e.value) == f"data transaksi tidak lengkap: {jenis}"
    assert "RAHASIA" not in str(e.value)


@pytest.mark.parametrize("hilang", ["branch", "subtotal", "product_name", "transaction_id"])
def test_field_transaksi_hilang_data_tidak_tersedia(hilang):
    rusak = {k: v for k, v in PENJUALAN_8_DES[0].items() if k != hilang}
    handler, _ = per_halaman({1: ekspor([rusak])})
    with pytest.raises(DataUnavailable, match="^data transaksi tidak lengkap: KeyError$"):
        asyncio.run(klien(handler).transactions(AWAL, AKHIR))


# ---------- Isi baris riwayat harga ----------

def test_riwayat_harga_berhalaman_tanpa_changed_by():
    handler, diterima = per_halaman({1: ekspor(HARGA_8_DES)})
    hasil = asyncio.run(klien(handler).price_changes(AWAL, AKHIR))
    assert diterima[0].url.path == "/api/v1/export/price-history"
    assert diterima[0].url.params["to"] == "2026-12-08T23:59:59.999+07:00"
    assert "changed_by" not in [f.name for f in dataclasses.fields(PriceChangeRow)]
    assert hasil[0] == PriceChangeRow(id=100, product_id=UUID("33333333-3333-4333-8333-333333333333"), sku="KPI-SCT",
                                      name="Kopi sachet", old_price=None, new_price=2000, source="import",
                                      reverted=False, changed_at=datetime(2026, 12, 8, 7, 0, tzinfo=WIB))
    assert [h.id for h in hasil] == [100, 101, 102, 103, 104, 105]   # id BIGSERIAL dikirim Express sebagai teks
    assert "Owner Rahasia" not in repr(hasil)


@pytest.mark.parametrize("ubah, jenis", [
    ({"source": "RAHASIA"}, "ValueError"),
    ({"reverted": "false"}, "TypeError"),
    ({"new_price": "18000"}, "TypeError"),
    ({"id": "12a"}, "TypeError"),
    ({"name": None}, "TypeError"),
])
def test_baris_riwayat_salah_data_tidak_tersedia(ubah, jenis):
    rusak = {**riwayat(1, GULA, 17000, 17500, "08:00"), **ubah}
    handler, _ = per_halaman({1: ekspor([rusak])})
    with pytest.raises(DataUnavailable) as e:
        asyncio.run(klien(handler).price_changes(AWAL, AKHIR))
    assert str(e.value) == f"data riwayat harga tidak lengkap: {jenis}"


# ---------- Sumber lain ----------

@pytest.mark.parametrize("sumber", [SampleData(), UnavailableData()])
def test_data_contoh_dan_data_tidak_tersedia_melempar_data_tidak_tersedia(sumber):
    for ambil in (sumber.transactions(AWAL, AKHIR), sumber.price_changes(AWAL, AKHIR)):
        with pytest.raises(DataUnavailable):
            asyncio.run(ambil)
