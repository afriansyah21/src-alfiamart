"""potong(): batas 1000 karakter untuk reply, dipakai rapikan() dan validator ChatData.reply."""
import re

import pytest

import app.chat_flow as chat_flow
from app.guard import potong, rapikan
from app.schemas import ChatData
from tests.conftest import KEY

SESSION = "3f6c2a10-8b1e-4c7a-9e52-0d4f1a7b9c11"


def test_teks_pendek_tidak_diubah():
    assert potong("Harga gula Rp17.500.") == "Harga gula Rp17.500."
    assert potong("a" * 1000) == "a" * 1000


def test_teks_panjang_dipotong_di_batas_kalimat():
    teks = "Kalimat nomor satu. " * 80          # 1.600 karakter
    hasil = potong(teks)
    assert len(hasil) <= 1000
    assert hasil.endswith("satu.")
    assert teks.startswith(hasil)


def test_tanpa_batas_kalimat_dipotong_keras():
    assert potong("a" * 1500) == "a" * 1000


def test_titik_terlalu_awal_dipotong_keras():
    # Satu-satunya akhir kalimat ada di awal: memotong di sana membuang lebih dari separuh teks.
    teks = "Pendek. " + "b" * 1500
    assert potong(teks) == teks[:1000]


def test_batas_bisa_diatur():
    assert potong("Satu dua. Tiga empat. Lima enam.", batas=22) == "Satu dua. Tiga empat."


@pytest.mark.parametrize("teks", [
    "**Omzet** Rp3.100.000 dari 87 transaksi.",
    "Baris satu.\n\n\n\nBaris  dua\t\tdengan spasi.",
    "Kalimat pertama. " * 100,
    "x" * 1200,
    "_miring_ dan `kode` dan # judul",
])
def test_perilaku_rapikan_tidak_berubah(teks):
    """Sama dengan rapikan() sebelum potong() dipisahkan: buang markdown, rapikan spasi, lalu potong."""
    bersih = re.sub(r"[*_#`]+", "", teks)
    bersih = re.sub(r"[ \t]+", " ", bersih)
    bersih = re.sub(r"\n{3,}", "\n\n", bersih).strip()
    if len(bersih) > 1000:
        potongan = bersih[:1000]
        titik = potongan.rfind(". ")
        bersih = potongan[: titik + 1] if titik >= 500 else potongan.rstrip()
    assert rapikan(teks) == bersih


def test_chatdata_reply_panjang_tidak_error():
    data = ChatData(intent="tanya_produk", confidence=0.9, reply="Stok aman di kedua cabang. " * 60)
    assert len(data.reply) <= 1000 and data.reply.endswith("cabang.")


def test_reply_panjang_lewat_endpoint_bukan_500(client, monkeypatch):
    monkeypatch.setattr(chat_flow, "TOLAK_REPLY", "Maaf, itu di luar urusan toko. " * 50)
    res = client.post("/v1/chat", json={"message": "bikinin pantun", "session_id": SESSION}, headers=KEY)
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["intent"] == "di_luar_konteks"
    assert len(data["reply"]) <= 1000


def test_kontrak_reply_tetap_maksimal_1000(client):
    spec = client.get("/openapi.json").json()
    reply = spec["components"]["schemas"]["ChatData"]["properties"]["reply"]
    assert reply["maxLength"] == 1000 and reply["minLength"] == 1 and reply["type"] == "string"
