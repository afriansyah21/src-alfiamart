"""Tes keputusan jalur chat (app/chat_flow.py: tentukan_jalur) dan jalannya lewat /v1/chat.

Butir yang diuji, masing-masing beserta kasus yang TIDAK boleh berubah:
a. sapaan dan terima kasih dibalas tanpa model;
b. aturan penjualan sehari-hari (termasuk "dapet");
d. jaring pengaman RAG saat model ragu (butir c, kata aplikasi baru, ada di test_domain_guard.py; butir e di
   test_entities.py; butir f di test_rag.py);
aturan cara: pertanyaan cara yang ditebak intent lain diarahkan ke tanya_panduan, kecuali permintaan saran bisnis
(biar/supaya/agar + kata hasil penjualan); penanda cara di test_domain_guard.py, nominal harga di test_entities.py.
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
    ("cek_penjualan", 0.89, "hari ini dapet berapa?", "cek_penjualan"),                 # "dapet": tadinya ditolak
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
    "hari ini dapat berapa?",                   # "dapat" sengaja bukan kata hasil penjualan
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


# ---------- Aturan cara ----------

@pytest.mark.parametrize("tebakan, confidence, pesan", [
    ("cek_penjualan", 0.72, "cara ekspor riwayat transaksi bulan lalu ke csv"),    # yakin
    ("cek_penjualan", 0.49, "cara lihat transaksi hari ini di riwayat"),           # ragu, kata hasil penjualan
    ("analisis_bisnis", 0.80, "langkah lihat grafik penjualan bulan ini"),
    ("tanya_produk", 0.90, "cara cek stok barang di cabang 2"),
    ("ubah_harga", 0.86, "caranya naikin harga telor gimana?"),
    ("ubah_harga", 0.40, "langkahnya ganti harga produk apa aja"),
    ("tanya_panduan", 0.46, "caranya lihat omzet kemarin di dasbor?"),             # ragu: tadinya bertanya balik
    ("di_luar_konteks", 0.62, "cara naikin harga telor"),                          # di_luar_konteks + kata harga
])
def test_aturan_cara(tebak, tebakan, confidence, pesan):
    tebak(tebakan, confidence)
    j = tentukan_jalur(pesan)
    assert (j.jenis, j.intent, j.aturan) == ("intent", "tanya_panduan", "cara")
    assert j.confidence == KEYAKINAN_ATURAN and (j.tebakan, j.keyakinan_model) == (tebakan, confidence)


@pytest.mark.parametrize("tebakan, confidence, pesan, jenis, intent", [
    # nominal harga: tetap ke alur ubah harga, termasuk nominal yang bentuknya tidak dikenali
    ("ubah_harga", 0.86, "cara naikin harga telor jadi 30rb", "intent", "ubah_harga"),
    ("ubah_harga", 0.99, "cara ubah harga gula jadi Rp18,500", "intent", "ubah_harga"),
    ("ubah_harga", 0.95, "caranya ganti harga gula dari 17.000 jadi 18,500", "intent", "ubah_harga"),
    # "secara" bukan penanda cara
    ("analisis_bisnis", 0.90, "secara keseluruhan penjualan minggu ini gimana?", "intent", "analisis_bisnis"),
    ("tanya_produk", 0.90, "secara umum stok gula aman?", "intent", "tanya_produk"),
    # tidak lolos pengaman topik tanya_panduan
    ("cek_penjualan", 0.80, "cara masak rendang kemarin", "tolak_topik", "di_luar_konteks"),
    # di_luar_konteks tanpa kata harga: pola luar konteks dengan kata aplikasi umum
    ("di_luar_konteks", 0.91, "Cara ganti password wifi rumah", "intent", "di_luar_konteks"),
    ("di_luar_konteks", 0.45, "Cara bikin akun Gmail baru gimana?", "jaring_rag", "tanya_panduan"),   # jalur lama
    # tanya_panduan yakin sudah ke panduan; confidence tetap dari model
    ("tanya_panduan", 0.96, "langkah tambah produk baru gimana", "intent", "tanya_panduan"),
    # tanpa penanda cara: jalur lama
    ("ubah_harga", 0.91, "harga yang salah tadi bisa dibalikin ke semula?", "intent", "ubah_harga"),
    ("tanya_produk", 0.92, "harga gula berapa?", "intent", "tanya_produk"),
])
def test_aturan_cara_tidak_berlaku(tebak, tebakan, confidence, pesan, jenis, intent):
    tebak(tebakan, confidence)
    j = tentukan_jalur(pesan)
    assert (j.jenis, j.intent, j.aturan) == (jenis, intent, "")
    assert j.confidence == confidence


@pytest.mark.parametrize("tebakan, confidence, pesan, jenis, intent", [
    # biar / supaya / agar + kata hasil penjualan = permintaan saran bisnis: kembali ke jalur model
    ("analisis_bisnis", 0.95, "Gimana caranya biar omzet cabang satu naik?", "intent", "analisis_bisnis"),
    ("analisis_bisnis", 0.95, "bot gimana caranya biar omzet toko 2 niak", "intent", "analisis_bisnis"),
    ("analisis_bisnis", 0.80, "cara supaya produk terlaris tetap laku", "intent", "analisis_bisnis"),
    ("cek_penjualan", 0.75, "langkah agar transaksi di cabang 2 lebih rame", "intent", "cek_penjualan"),
    ("tanya_panduan", 0.45, "caranya biar transaksi di kasir rame", "tanya_balik", "tanya_panduan"),
])
def test_aturan_cara_tidak_berlaku_untuk_saran_bisnis(tebak, tebakan, confidence, pesan, jenis, intent):
    tebak(tebakan, confidence)
    j = tentukan_jalur(pesan)
    assert (j.jenis, j.intent, j.aturan) == (jenis, intent, "")
    assert j.confidence == confidence


@pytest.mark.parametrize("tebakan, confidence, pesan", [
    # kata tujuan TANPA kata hasil penjualan: tetap pertanyaan cara memakai aplikasi
    ("ubah_harga", 0.80, "cara biar harga baru langsung tampil di katalog"),
    ("tanya_produk", 0.85, "caranya supaya stok produk muncul di kasir"),
    # kata hasil penjualan TANPA kata tujuan: aturan cara tetap berlaku
    ("cek_penjualan", 0.72, "cara ekspor riwayat transaksi bulan lalu ke csv"),
])
def test_aturan_cara_kata_tujuan_saja_tetap_berlaku(tebak, tebakan, confidence, pesan):
    tebak(tebakan, confidence)
    j = tentukan_jalur(pesan)
    assert (j.jenis, j.intent, j.aturan) == ("intent", "tanya_panduan", "cara")


def test_aturan_cara_lewat_chat(client, tebak, rag, caplog):
    tebak("cek_penjualan", 0.72)
    r = buat_rag(LLMTiruan())
    rag(r)
    with caplog.at_level(logging.INFO, logger="ai-service.chat"):
        data = kirim(client, "cara impor csv transaksi bulan lalu")
    assert data["intent"] == "tanya_panduan" and data["confidence"] == KEYAKINAN_ATURAN
    assert data["reply"] == "Tekan Coba Lagi pada transaksi itu."   # jawaban RAG (LLM tiruan)
    assert data["sources"][0]["id"] == "faq-a-2" and data["action"] is None
    assert "aturan cara: tebakan model cek_penjualan 0.72 diganti tanya_panduan" in caplog.text
    assert "impor" not in caplog.text   # isi pesan tidak dicatat


def test_aturan_cara_rag_mati_tautan_faq(client, tebak, rag):
    tebak("ubah_harga", 0.90)
    rag(None)
    data = kirim(client, "cara naikin harga telor")
    assert data["intent"] == "tanya_panduan" and data["action"] is None
    assert data["reply"].startswith("Panduan memakai aplikasi ada di dokumen FAQ")
    assert data["sources"][0]["id"] == "faq"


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
