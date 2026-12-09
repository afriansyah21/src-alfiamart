"""Tes alur jawaban /v1/chat per intent (app/chat_flow.py) dan klien data (app/data_client.py).

Intent dan data diganti tiruan, supaya yang diuji hanya logika jawabannya:
- `pasang` menentukan intent yang "ditebak" dan data produk yang "ada di database".
- Klien data Express diuji dengan httpx.MockTransport, tanpa backend sungguhan.
"""
import asyncio
import dataclasses
from uuid import UUID

import httpx
import pytest

import app.chat_flow as chat_flow
from app.data_client import BackendData, DataUnavailable, PriceChange, Product
from app.stub import NO_DATA_REPLY
from tests.conftest import KEY

SESSION = "3f6c2a10-8b1e-4c7a-9e52-0d4f1a7b9c11"
GULA = Product(UUID("11111111-1111-4111-8111-111111111111"), "GLA-1KG", "Gula pasir 1 kg", "kg", 17500, 15, 9)
GULA_MERAH = Product(UUID("22222222-2222-4222-8222-222222222222"), "GLM-500", "Gula merah 500 gr", "pcs", 12000, 4, None)
BERAS = Product(UUID("33333333-3333-4333-8333-333333333333"), "BRS-5KG", "Beras 5 kg", "karung", 68000, 12, 5)


class DataTiruan:
    def __init__(self, produk, riwayat=(), gagal=False, is_sample=False):
        self.produk, self.riwayat, self.gagal, self.is_sample = list(produk), list(riwayat), gagal, is_sample

    async def products(self, fresh=False):
        if self.gagal:
            raise DataUnavailable("backend mati")
        return self.produk

    async def price_history(self, product_id):
        milik = [r for r in self.riwayat if r.product_id == product_id]
        return sorted(milik, key=lambda r: (r.changed_at, r.id), reverse=True)

    async def transactions(self, start, end):
        # Data tiruan ini tidak punya transaksi: jawaban penjualan dari data asli menjadi NO_DATA_REPLY.
        raise DataUnavailable("data transaksi tiruan tidak ada")


@pytest.fixture
def pasang(monkeypatch):
    def _pasang(intent, produk=(GULA, GULA_MERAH, BERAS), riwayat=(), **kwargs):
        monkeypatch.setattr(chat_flow, "classify", lambda message: (intent, 0.95))
        monkeypatch.setattr(chat_flow, "get_data_source", lambda: DataTiruan(produk, riwayat, **kwargs))
    return _pasang


def kirim(client, pesan, **extra):
    res = client.post("/v1/chat", json={"message": pesan, "session_id": SESSION, **extra}, headers=KEY)
    assert res.status_code == 200
    return res.json()["data"]


# ---------- tanya_produk ----------

def test_tanya_produk_harga_dan_stok(client, pasang):
    pasang("tanya_produk")
    data = kirim(client, "harga beras berapa")
    assert data["reply"] == "Harga Beras 5 kg saat ini Rp68.000 per karung. Stoknya: Alfiamart 1 ada 12, Alfiamart 2 ada 5."
    assert data["sources"] == [{"type": "product", "id": "BRS-5KG", "title": "Beras 5 kg"}]
    assert data["action"] is None


def test_tanya_produk_stok_satu_cabang(client, pasang):
    pasang("tanya_produk")
    assert "Stok di Alfiamart 2 ada 5." in kirim(client, "stok beras di cabang 2 brp")["reply"]


def test_tanya_produk_beberapa_cocok_ditampilkan_semua(client, pasang):
    pasang("tanya_produk")
    data = kirim(client, "harga gula")
    assert "Gula pasir 1 kg (Rp17.500)" in data["reply"] and "Gula merah 500 gr (Rp12.000)" in data["reply"]
    assert [s["id"] for s in data["sources"]] == ["GLA-1KG", "GLM-500"]


def test_tanya_produk_tidak_ada(client, pasang):
    pasang("tanya_produk")
    data = kirim(client, "harga emas")
    assert "belum ada di daftar produk" in data["reply"]
    assert data["sources"] == []


# ---------- ubah_harga ----------

def test_ubah_harga_usulan(client, pasang):
    pasang("ubah_harga")
    data = kirim(client, "ganti harga gula pasir jd 18rb")
    assert data["action"] == {"type": "price_proposal", "product_id": str(GULA.id), "sku": "GLA-1KG",
                              "name": "Gula pasir 1 kg", "old_price": 17500, "new_price": 18000}
    assert "pratinjau" in data["reply"]


def test_ubah_harga_lewat_telegram_diarahkan_ke_dasbor(client, pasang):
    pasang("ubah_harga")
    assert "dasbor" in kirim(client, "ganti harga gula pasir jd 18rb", channel="telegram")["reply"]


def test_ubah_harga_produk_ambigu_bertanya_balik(client, pasang):
    pasang("ubah_harga")
    data = kirim(client, "ganti harga gula jd 18rb")
    assert data["action"] is None              # tidak boleh menebak produk yang harganya diubah
    assert "Produk yang mana" in data["reply"]


def test_ubah_harga_tanpa_harga_bertanya_balik(client, pasang):
    pasang("ubah_harga")
    data = kirim(client, "ubah harga beras dong")
    assert data["action"] is None
    assert "Harga baru Beras 5 kg berapa?" in data["reply"]


def test_ubah_harga_sama_dengan_sekarang(client, pasang):
    pasang("ubah_harga")
    data = kirim(client, "ubah harga beras jadi 68rb")
    assert data["action"] is None
    assert "tidak perlu diubah" in data["reply"]


def test_ubah_harga_perubahan_besar_diberi_peringatan(client, pasang):
    pasang("ubah_harga")
    data = kirim(client, "ubah harga beras jadi 6800")   # kemungkinan salah ketik, kurang satu nol
    assert data["action"]["new_price"] == 6800
    assert "lebih dari 50%" in data["reply"]


def test_ubah_harga_produk_tidak_ada(client, pasang):
    pasang("ubah_harga")
    data = kirim(client, "ubah harga emas jadi 1jt")
    assert data["action"] is None
    assert "belum saya temukan" in data["reply"]


# ---------- ubah_harga: pembatalan ----------

def test_batal_memakai_perubahan_terakhir_yang_belum_dibatalkan(client, pasang):
    riwayat = [
        PriceChange(7, BERAS.id, 60000, 65000, True, "2026-12-01T08:00:00Z"),    # sudah dibatalkan
        PriceChange(9, BERAS.id, 65000, 68000, False, "2026-12-03T08:00:00Z"),   # terakhir, ini yang dipakai
        PriceChange(8, BERAS.id, 60000, 65000, False, "2026-12-02T08:00:00Z"),
    ]
    pasang("ubah_harga", riwayat=riwayat)
    data = kirim(client, "batalin perubahan harga beras")
    assert data["action"] == {"type": "price_revert", "history_id": 9, "product_id": str(BERAS.id), "sku": "BRS-5KG",
                              "name": "Beras 5 kg", "current_price": 68000, "revert_to_price": 65000}


def test_batal_tanpa_riwayat(client, pasang):
    pasang("ubah_harga")
    data = kirim(client, "batalin perubahan harga beras")
    assert data["action"] is None
    assert "Belum ada perubahan harga" in data["reply"]


def test_batal_produk_baru_tidak_bisa(client, pasang):
    pasang("ubah_harga", riwayat=[PriceChange(3, BERAS.id, None, 68000, False, "2026-12-01T08:00:00Z")])
    data = kirim(client, "batalin perubahan harga beras")
    assert data["action"] is None
    assert "tidak bisa dibatalkan" in data["reply"]


# ---------- intent lain ----------

def test_tanya_panduan_dengan_link_faq(client, pasang, monkeypatch):
    pasang("tanya_panduan")
    monkeypatch.setattr(chat_flow, "settings", dataclasses.replace(chat_flow.settings, faq_url="https://contoh.id/faq"))
    data = kirim(client, "cara impor csv gimana")
    assert "https://contoh.id/faq" in data["reply"]
    assert data["sources"] == [{"type": "guide", "id": "faq", "title": "Panduan penggunaan aplikasi"}]


def test_di_luar_konteks_ditolak(client, pasang):
    pasang("di_luar_konteks")
    assert "hanya bisa membantu urusan toko" in kirim(client, "bikinin pantun")["reply"]


def test_cek_penjualan_dengan_data_asli_tidak_memakai_angka_contoh(client, pasang):
    pasang("cek_penjualan", is_sample=False)
    data = kirim(client, "omzet kemarin brp")
    assert "Rp" not in data["reply"]
    assert data["reply"] == NO_DATA_REPLY and data["fallback"] is True


def test_data_gagal_diambil_menjadi_fallback(client, pasang):
    pasang("tanya_produk", gagal=True)
    data = kirim(client, "harga beras")
    assert data["fallback"] is True
    assert "Rp" not in data["reply"]


# ---------- Klien data Express (tanpa backend sungguhan) ----------

PRODUK_JSON = [
    {"id": str(GULA.id), "sku": "GLA-1KG", "name": "Gula pasir 1 kg", "unit": "kg", "price": 17500,
     "stock_alfiamart1": 15, "stock_alfiamart2": 9, "is_active": True},
    {"id": str(BERAS.id), "sku": "BRS-5KG", "name": "Beras 5 kg", "unit": "karung", "price": 68000,
     "stock_alfiamart1": 12, "stock_alfiamart2": 5, "is_active": False},
]


def backend(handler, **kwargs):
    return BackendData("http://backend.test/api/v1", "kunci-layanan", 5, transport=httpx.MockTransport(handler), **kwargs)


def test_klien_mengirim_kunci_dan_membuang_produk_nonaktif():
    diterima = []

    def handler(req):
        diterima.append(req)
        return httpx.Response(200, json={"success": True, "data": PRODUK_JSON})

    produk = asyncio.run(backend(handler).products())
    assert [p.sku for p in produk] == ["GLA-1KG"]
    assert diterima[0].url.path == "/api/v1/export/products"
    assert diterima[0].headers["X-Service-Key"] == "kunci-layanan"


def test_klien_menyimpan_produk_sementara():
    panggilan = []

    def handler(req):
        panggilan.append(req)
        return httpx.Response(200, json={"success": True, "data": PRODUK_JSON})

    klien = backend(handler)

    async def tiga_kali():
        await klien.products()
        await klien.products()
        jumlah_sebelum_dibuang = len(panggilan)
        klien.forget_products()
        await klien.products()
        return jumlah_sebelum_dibuang

    assert asyncio.run(tiga_kali()) == 1   # panggilan kedua memakai cache
    assert len(panggilan) == 2             # setelah cache dibuang, data diambil lagi
    assert len(panggilan) == 2


@pytest.mark.parametrize("handler", [
    lambda req: httpx.Response(401, json={"success": False}),
    lambda req: httpx.Response(200, text="bukan json"),
    lambda req: httpx.Response(200, json={"success": True, "data": [{"sku": "tanpa-id"}]}),
])
def test_klien_gagal_menjadi_data_unavailable(handler):
    with pytest.raises(DataUnavailable):
        asyncio.run(backend(handler).products())


def test_klien_timeout_menjadi_data_unavailable():
    def handler(req):
        raise httpx.ConnectTimeout("lambat", request=req)

    with pytest.raises(DataUnavailable):
        asyncio.run(backend(handler).products())


def test_klien_riwayat_harga_hanya_produk_itu_terbaru_dulu():
    def handler(req):
        assert req.url.path == "/api/v1/export/price-history"
        return httpx.Response(200, json={"success": True, "data": [
            {"id": 1, "product_id": str(GULA.id), "old_price": 17000, "new_price": 17500, "reverted": False,
             "changed_at": "2026-12-01T08:00:00.000Z"},
            {"id": 2, "product_id": str(BERAS.id), "old_price": 65000, "new_price": 68000, "reverted": False,
             "changed_at": "2026-12-02T08:00:00.000Z"},
            {"id": 3, "product_id": str(GULA.id), "old_price": 17500, "new_price": 18000, "reverted": False,
             "changed_at": "2026-12-03T08:00:00.000Z"},
        ]})

    riwayat = asyncio.run(backend(handler).price_history(GULA.id))
    assert [r.id for r in riwayat] == [3, 1]


# ---------- Pengaman topik (app/domain_guard.py) ----------

@pytest.mark.parametrize("intent, pesan", [
    ("tanya_panduan", "gimana cara memperbaiki keran bocor?"),
    ("cek_penjualan", "kapan libur nasional berikutnya?"),
    ("analisis_bisnis", "kenapa langit sore warnanya oranye?"),
])
def test_pengaman_menolak_tebakan_tanpa_kata_khas(client, pasang, intent, pesan):
    pasang(intent)
    data = kirim(client, pesan)
    assert data["intent"] == "di_luar_konteks"
    assert "di luar urusan toko" in data["reply"]
    assert data["action"] is None


def test_pengaman_tanya_produk_tanpa_produk_dan_kata_barang(client, pasang):
    pasang("tanya_produk")
    data = kirim(client, "jam tujuh malam di sana sudah gelap belum")
    assert data["intent"] == "di_luar_konteks"
    assert "di luar urusan toko" in data["reply"]


def test_pengaman_tidak_menolak_pertanyaan_toko(client, pasang):
    pasang("tanya_panduan")
    assert kirim(client, "cara impor csv gimana")["intent"] == "tanya_panduan"
    pasang("tanya_produk")
    assert kirim(client, "harga emas")["intent"] == "tanya_produk"   # ada kata "harga": dijawab "produk belum ada"
