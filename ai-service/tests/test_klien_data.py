"""Klien data Express (BackendData): batas waktu TOTAL per permintaan, ulang satu kali, dan cache produk.

Semua memakai httpx.MockTransport, tanpa backend sungguhan. Handler async dengan asyncio.sleep meniru backend lambat.
"""
import asyncio
import time
from uuid import UUID

import httpx
import pytest

import app.chat_flow as chat_flow
from app.data_client import CACHE_PRODUK_S, SISA_MINIMAL_ULANG_S, BackendData, DataUnavailable
from app.request_context import mulai_permintaan
from tests.conftest import KEY

SESSION = "3f6c2a10-8b1e-4c7a-9e52-0d4f1a7b9c11"
GULA_ID = UUID("11111111-1111-4111-8111-111111111111")
TOLERANSI_S = 0.15   # ruang untuk penjadwalan event loop dan resolusi timer Windows


def produk_json(harga=17500):
    return {"success": True, "data": [
        {"id": str(GULA_ID), "sku": "GLA-1KG", "name": "Gula pasir 1 kg", "unit": "kg", "price": harga,
         "stock_alfiamart1": 15, "stock_alfiamart2": 9, "is_active": True},
    ]}


RIWAYAT_JSON = {"success": True, "data": []}


def klien(handler, timeout_s=5.0, **kwargs):
    return BackendData("http://backend.test/api/v1", "kunci-layanan", timeout_s,
                       transport=httpx.MockTransport(handler), **kwargs)


def berurutan(*balasan):
    """Handler yang menjawab sesuai urutan, dan mencatat setiap permintaan yang masuk."""
    antrian, diterima = list(balasan), []

    def handler(req):
        diterima.append(req)
        b = antrian.pop(0) if len(antrian) > 1 else antrian[0]
        if isinstance(b, Exception):
            raise b
        return b
    return handler, diterima


# ---------- Batas total ----------

def test_dua_pemanggilan_berbagi_satu_anggaran():
    """Anggaran 0,5 detik, backend butuh 0,2 detik per panggilan. Panggilan pertama selesai, panggilan kedua hanya
    kebagian sisa (sekitar 0,3 detik, jatah percobaan 60% = 0,18 detik) sehingga gagal. Bila anggaran tidak dibagi,
    panggilan kedua akan mendapat jatah baru dan berhasil."""
    async def lambat(req):
        await asyncio.sleep(0.2)
        return httpx.Response(200, json=produk_json() if req.url.path.endswith("products") else RIWAYAT_JSON)

    k = klien(lambat)

    async def satu_permintaan():
        mulai_permintaan("tes-anggaran", 0.5)
        mulai = time.monotonic()
        produk = await k.products()
        with pytest.raises(DataUnavailable):
            await k.price_history(GULA_ID)
        return produk, time.monotonic() - mulai

    produk, lama = asyncio.run(satu_permintaan())
    assert [p.sku for p in produk] == ["GLA-1KG"]
    assert lama <= 0.5 + TOLERANSI_S


def test_backend_menggantung_dihentikan_oleh_batas_total():
    """Tanpa wait_for, MockTransport yang tidur 10 detik tidak akan pernah dihentikan timeout httpx."""
    async def menggantung(req):
        await asyncio.sleep(10)
        return httpx.Response(200, json=produk_json())

    async def ambil():
        mulai = time.monotonic()
        with pytest.raises(DataUnavailable):
            await klien(menggantung, timeout_s=0.3).products()
        return time.monotonic() - mulai

    assert asyncio.run(ambil()) <= 0.3 + TOLERANSI_S


def test_anggaran_sudah_habis_tidak_memanggil_backend():
    handler, diterima = berurutan(httpx.Response(200, json=produk_json()))

    async def ambil():
        mulai_permintaan("tes-habis", 0)
        await klien(handler).products()

    with pytest.raises(DataUnavailable, match="anggaran"):
        asyncio.run(ambil())
    assert diterima == []


# ---------- Ulang satu kali ----------

@pytest.mark.parametrize("gangguan", [
    httpx.Response(503, json={"success": False}),
    httpx.Response(500, text="error"),
    httpx.Response(429, json={"success": False}),
    httpx.ReadTimeout("lambat"),
    httpx.ConnectTimeout("lambat"),
])
def test_gangguan_sementara_diulang_sekali_lalu_berhasil(gangguan):
    handler, diterima = berurutan(gangguan, httpx.Response(200, json=produk_json()))
    produk = asyncio.run(klien(handler).products())
    assert [p.sku for p in produk] == ["GLA-1KG"]
    assert len(diterima) == 2


def test_gangguan_terus_menerus_hanya_diulang_sekali():
    handler, diterima = berurutan(httpx.Response(503, json={"success": False}))
    with pytest.raises(DataUnavailable, match="percobaan 2"):
        asyncio.run(klien(handler).products())
    assert len(diterima) == 2


@pytest.mark.parametrize("balasan", [
    httpx.Response(400, json={"success": False}),
    httpx.Response(401, json={"success": False}),
    httpx.Response(404, json={"success": False}),
    httpx.Response(200, text="bukan json"),
    httpx.Response(200, json={"success": False, "data": None}),
    httpx.ConnectError("ditolak"),
])
def test_gangguan_bukan_sementara_tidak_diulang(balasan):
    handler, diterima = berurutan(balasan, httpx.Response(200, json=produk_json()))
    with pytest.raises(DataUnavailable):
        asyncio.run(klien(handler).products())
    assert len(diterima) == 1


def test_sisa_anggaran_kurang_dari_batas_minimal_tidak_diulang():
    handler, diterima = berurutan(httpx.Response(503, json={"success": False}), httpx.Response(200, json=produk_json()))
    with pytest.raises(DataUnavailable, match="percobaan 1"):
        asyncio.run(klien(handler, timeout_s=SISA_MINIMAL_ULANG_S - 0.1).products())
    assert len(diterima) == 1


def test_log_klien_data_tanpa_kunci(caplog):
    handler, _ = berurutan(httpx.Response(503, json={"success": False}))
    with pytest.raises(DataUnavailable):
        asyncio.run(klien(handler).products())
    pesan = [r.getMessage() for r in caplog.records if r.name == "ai-service.data"]
    assert len(pesan) == 2
    assert "path=/export/products percobaan=1 alasan=status 503 diulang=ya" in pesan[0]
    assert "percobaan=2" in pesan[1] and "diulang=tidak" in pesan[1]
    assert "kunci-layanan" not in caplog.text


# ---------- Cache produk ----------

def test_cache_produk_bawaan_10_detik():
    assert CACHE_PRODUK_S == 10
    assert klien(lambda req: httpx.Response(200, json=produk_json())).cache_s == 10


def test_dua_kali_dalam_masa_cache_hanya_satu_panggilan():
    handler, diterima = berurutan(httpx.Response(200, json=produk_json()))
    k = klien(handler)

    async def dua_kali():
        await k.products()
        await k.products()

    asyncio.run(dua_kali())
    assert len(diterima) == 1


def test_fresh_melewati_cache_lalu_mengisinya_ulang():
    handler, diterima = berurutan(httpx.Response(200, json=produk_json(17500)),
                                  httpx.Response(200, json=produk_json(18000)))
    k = klien(handler)

    async def ambil():
        lama = await k.products()
        segar = await k.products(fresh=True)
        sesudahnya = await k.products()      # memakai cache yang baru diisi
        return lama, segar, sesudahnya

    lama, segar, sesudahnya = asyncio.run(ambil())
    assert (lama[0].price, segar[0].price, sesudahnya[0].price) == (17500, 18000, 18000)
    assert len(diterima) == 2


def test_ubah_harga_memakai_data_segar(client, monkeypatch):
    """Owner bertanya harga (cache terisi 17.500), lalu menyimpan harga 18.000 di dasbor. Pertanyaan berikutnya
    boleh memakai cache, tetapi usulan ubah harga wajib berangkat dari harga terbaru."""
    harga = {"sekarang": 17500}
    diterima = []

    def handler(req):
        diterima.append(req)
        return httpx.Response(200, json=produk_json(harga["sekarang"]))

    k = klien(handler)
    monkeypatch.setattr(chat_flow, "get_data_source", lambda: k)

    def kirim(pesan):
        res = client.post("/v1/chat", json={"message": pesan, "session_id": SESSION}, headers=KEY)
        assert res.status_code == 200
        return res.json()["data"]

    assert "Rp17.500" in kirim("harga gula pasir berapa?")["reply"]
    harga["sekarang"] = 18000                                         # owner menyimpan harga baru di dasbor
    assert "Rp17.500" in kirim("harga gula pasir berapa?")["reply"]   # tanya_produk boleh memakai cache
    assert len(diterima) == 1

    data = kirim("ubah harga gula pasir jadi 19rb")
    assert data["intent"] == "ubah_harga"
    assert data["action"]["old_price"] == 18000 and data["action"]["new_price"] == 19000
    assert len(diterima) == 2
