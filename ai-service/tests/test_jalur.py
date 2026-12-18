"""Tes keputusan jalur chat (app/chat_flow.py: tentukan_jalur) dan jalannya lewat /v1/chat.

Butir yang diuji, masing-masing beserta kasus yang TIDAK boleh berubah:
a. sapaan dan terima kasih dibalas tanpa model;
b. aturan penjualan sehari-hari;
d. jaring pengaman RAG saat model ragu (butir c, kata aplikasi baru, ada di test_domain_guard.py; butir e di
   test_entities.py; butir f di test_rag.py).
Model intent diganti tebakan tiruan, dan RAG memakai embedding serta LLM tiruan dari test_rag.py.
"""
import logging

import pytest

import app.chat_flow as chat_flow
from app.chat_flow import KEYAKINAN_ATURAN, tentukan_jalur
from app.llm_client import LLMResult
from app.stub import CLARIFY_REPLY, SAPAAN_REPLY, TERIMA_KASIH_REPLY, sample_reply_penjualan
from tests.conftest import KEY
from tests.test_rag import LLMTiruan, buat_rag

SESSION = "3f6c2a10-8b1e-4c7a-9e52-0d4f1a7b9c11"


@pytest.fixture
def tebak(monkeypatch):
    """Tebakan model tiruan: tebak("cek_penjualan", 0.48). Mencatat pesan yang sampai ke model."""
    dipanggil = []

    def _pasang(intent, confidence):
        def classify(message):
            dipanggil.append(message)
            return intent, confidence
        monkeypatch.setattr(chat_flow, "classify", classify)
        return dipanggil
    return _pasang


@pytest.fixture
def rag(monkeypatch):
    def _pasang(r):
        monkeypatch.setattr(chat_flow, "get_rag", lambda: r)
    return _pasang


def kirim(client, pesan):
    res = client.post("/v1/chat", json={"message": pesan, "session_id": SESSION}, headers=KEY)
    assert res.status_code == 200
    return res.json()["data"]


# ---------- a. Sapaan dan terima kasih ----------

@pytest.mark.parametrize("pesan, jenis", [
    ("halo", "sapaan"), ("Halo bot!", "sapaan"), ("selamat pagi", "sapaan"), ("pagi kak", "sapaan"),
    ("assalamualaikum", "sapaan"), ("permisi", "sapaan"), ("tes", "sapaan"),
    ("makasih", "terima_kasih"), ("terima kasih ya", "terima_kasih"), ("makasih banyak kak", "terima_kasih"),
])
def test_sapaan_dibalas_tanpa_model(client, tebak, pesan, jenis):
    dipanggil = tebak("di_luar_konteks", 0.99)
    data = kirim(client, pesan)
    assert data["reply"] == (SAPAAN_REPLY if jenis == "sapaan" else TERIMA_KASIH_REPLY)
    assert data["intent"] == "tanya_panduan" and data["confidence"] == KEYAKINAN_ATURAN
    assert data["action"] is None and data["sources"] == [] and data["fallback"] is False
    assert dipanggil == []   # model tidak dipanggil


@pytest.mark.parametrize("pesan", [
    "halo, harga gula berapa?",            # sapaan + pertanyaan: tetap ke model
    "pagi kak, omzet kemarin berapa?",
    "selamat pagi semua kak ya",           # lebih dari 4 kata
    "terima kasih, ubah harga gula jadi 18rb",
    "bot",                                 # hanya panggilan
])
def test_bukan_sapaan_tetap_ke_model(client, tebak, pesan):
    dipanggil = tebak("di_luar_konteks", 0.99)
    data = kirim(client, pesan)
    assert dipanggil == [pesan]
    assert data["reply"] not in (SAPAAN_REPLY, TERIMA_KASIH_REPLY)


# ---------- b. Penjualan sehari-hari ----------

@pytest.mark.parametrize("tebakan, confidence, pesan, intent", [
    ("cek_penjualan", 0.48, "kemarin rame nggak?", "cek_penjualan"),                    # tadinya bertanya balik
    ("analisis_bisnis", 0.38, "hari ini toko sepi ya?", "cek_penjualan"),                # tanpa kata perbandingan
    ("analisis_bisnis", 0.58, "minggu ini lebih sepi dari minggu lalu ya?", "analisis_bisnis"),
    ("tanya_panduan", 0.90, "kemarin rame nggak?", "cek_penjualan"),                     # tadinya ditolak pengaman
    ("di_luar_konteks", 0.90, "bulan ini jualan naik atau turun?", "analisis_bisnis"),
    ("tanya_produk", 0.90, "produk paling laku bulan ini apa", "cek_penjualan"),
])
def test_aturan_penjualan(tebak, tebakan, confidence, pesan, intent):
    tebak(tebakan, confidence)
    j = tentukan_jalur(pesan)
    assert (j.jenis, j.intent, j.aturan) == ("intent", intent, "penjualan")
    assert j.confidence == KEYAKINAN_ATURAN and (j.tebakan, j.keyakinan_model) == (tebakan, confidence)


@pytest.mark.parametrize("tebakan, confidence, pesan", [
    # tebakan yakin ubah_harga, tanya_panduan, cek_penjualan, dan analisis_bisnis tidak disentuh
    ("tanya_panduan", 0.90, "cara batalin transaksi kemarin"),
    ("cek_penjualan", 0.83, "jualan bulan ini dibanding bulan lalu gimana"),
    ("analisis_bisnis", 0.90, "kemarin rame nggak?"),
    ("ubah_harga", 0.90, "naikin harga gula, kemarin laku banget"),
])
def test_aturan_penjualan_tidak_menyentuh_tebakan_yakin(tebak, tebakan, confidence, pesan):
    tebak(tebakan, confidence)
    j = tentukan_jalur(pesan)
    assert (j.jenis, j.intent, j.confidence, j.aturan) == ("intent", tebakan, confidence, "")


@pytest.mark.parametrize("pesan", [
    "cara batalin transaksi kemarin",           # kata cara
    "gimana cara cetak struk transaksi kemarin",
    "harga gula kemarin laku berapa",           # kata harga
    "omzet kemarin tembus 2 juta?",             # nominal harga
    "ganti yang laris kemarin",                 # kata kerja ubah harga
    "rame nggak?",                              # tanpa periode
    "kemarin gimana?",                          # tanpa kata hasil penjualan
])
def test_aturan_penjualan_tidak_berlaku(tebak, pesan):
    tebak("di_luar_konteks", 0.40)
    assert tentukan_jalur(pesan).aturan == ""


def test_aturan_penjualan_lewat_chat(client, tebak, caplog):
    tebak("di_luar_konteks", 0.45)
    with caplog.at_level(logging.INFO, logger="ai-service.chat"):
        data = kirim(client, "kemarin rame nggak?")
    assert data["intent"] == "cek_penjualan" and data["confidence"] == KEYAKINAN_ATURAN
    assert data["reply"] == sample_reply_penjualan("cek_penjualan")   # data contoh di tes
    assert "aturan penjualan: tebakan model di_luar_konteks 0.45 diganti cek_penjualan" in caplog.text
    assert "rame" not in caplog.text   # isi pesan tidak dicatat


# ---------- d. Jaring pengaman RAG ----------

def test_jaring_rag_dijawab(client, tebak, rag, caplog):
    tebak("di_luar_konteks", 0.45)
    rag(buat_rag(LLMTiruan()))
    with caplog.at_level(logging.INFO, logger="ai-service.chat"):
        data = kirim(client, "status gagal di kasir artinya apa")
    assert data["intent"] == "tanya_panduan" and data["confidence"] == pytest.approx(0.45)
    assert data["reply"] == "Tekan Coba Lagi pada transaksi itu."
    assert data["sources"][0]["id"] == "faq-a-1" and data["fallback"] is False
    assert "jaring pengaman RAG: tebakan model di_luar_konteks 0.45, status rag, dijawab tanya_panduan" in caplog.text
    assert "kasir" not in caplog.text


def test_jaring_rag_template_dipakai_dengan_fallback(client, tebak, rag):
    tebak("tanya_panduan", 0.50)
    rag(buat_rag(LLMTiruan(LLMResult(None, "server", 0.1)), min_skor_template=0.3))
    data = kirim(client, "status gagal di kasir artinya apa")
    assert data["intent"] == "tanya_panduan" and data["fallback"] is True
    assert "Gagal artinya server menolak transaksi" in data["reply"]


@pytest.mark.parametrize("buat, status", [
    (lambda: buat_rag(LLMTiruan(), min_skor=0.99), "rendah"),
    (lambda: buat_rag(LLMTiruan(LLMResult("TIDAK_ADA", "ok", 0.1))), "tidak_ada"),
    (lambda: buat_rag(LLMTiruan(LLMResult(None, "kuota", 0.1)), min_skor_template=0.99), "llm_gagal"),
    (lambda: buat_rag(LLMTiruan(embed_gagal=True)), "embedding_gagal"),
    (lambda: None, "rag_nonaktif"),
])
def test_jaring_rag_tidak_menjawab_bertanya_balik(client, tebak, rag, caplog, buat, status):
    tebak("di_luar_konteks", 0.45)
    rag(buat())
    with caplog.at_level(logging.INFO, logger="ai-service.chat"):
        data = kirim(client, "status gagal di kasir artinya apa")
    assert data["reply"] == CLARIFY_REPLY
    assert data["intent"] == "di_luar_konteks" and data["confidence"] == pytest.approx(0.45)
    assert data["sources"] == [] and data["action"] is None
    assert f"status {status}, bertanya balik" in caplog.text


class RagDilarang:
    """RAG yang tidak boleh dipanggil."""

    async def jawab(self, pertanyaan):
        raise AssertionError("pesan ini tidak boleh dikirim ke RAG")


@pytest.mark.parametrize("pesan", [
    "transaksi gagal di kasir statusnya apa",   # kata hasil penjualan: privasi R4, tidak dikirim ke Gemini
    "gimana cara masak rendang",                # tidak lolos pengaman topik tanya_panduan
])
def test_jaring_rag_tidak_dipakai(client, tebak, rag, pesan):
    tebak("di_luar_konteks", 0.45)
    rag(RagDilarang())
    j = tentukan_jalur(pesan)
    assert j.jenis == "tanya_balik"
    assert kirim(client, pesan)["reply"] == CLARIFY_REPLY


def test_model_yakin_tidak_lewat_jaring_rag(tebak):
    tebak("tanya_panduan", 0.95)
    assert tentukan_jalur("status gagal di kasir artinya apa").jenis == "intent"
    tebak("ubah_harga", 0.35)   # ragu, tanpa kata aplikasi: tetap bertanya balik (tes model lama)
    assert tentukan_jalur("gula 18rb").jenis == "tanya_balik"


# ---------- Urutan dan jalur lama ----------

def test_pengaman_topik_tetap_menolak(tebak):
    tebak("tanya_panduan", 0.90)
    j = tentukan_jalur("gimana cara ganti oli motor sendiri?")
    assert (j.jenis, j.intent, j.confidence) == ("tolak_topik", "di_luar_konteks", 0.90)


def test_ubah_harga_rp_koma_bertanya_balik(client, tebak):
    """Butir e lewat /v1/chat: "Rp18,500" tidak dibaca Rp18; bot menanyakan harga barunya."""
    tebak("ubah_harga", 0.99)
    data = kirim(client, "ubah harga gula pasir jadi Rp18,500")
    assert data["action"] is None
    assert data["reply"].startswith("Harga baru Gula pasir 1 kg berapa?")
