"""Tes RAG FAQ (app/rag.py) dan embedding di klien LLM. Tidak pernah memanggil Gemini asli.

Embedding tiruan: setiap kata di-hash ke satu posisi vektor (bag of words), jadi kalimat yang berbagi kata punya skor
kemiripan tinggi. Cukup untuk menguji alur pencarian, ambang, jawaban, dan semua jalur cadangan.
"""
import asyncio
import dataclasses
import re
import zlib
from types import SimpleNamespace

import numpy as np
import pytest

import app.chat_flow as chat_flow
from app.llm_client import EmbedResult, LLMClient, LLMResult
from app.rag import FaqRag, Potongan, baca_potongan, muat_index, muat_rag, sidik, simpan_index
from tests.conftest import KEY

DIM = 64
SESSION = "3f6c2a10-8b1e-4c7a-9e52-0d4f1a7b9c11"


def vektor_tiruan(teks: str) -> list[float]:
    v = np.zeros(DIM, dtype=np.float32)
    for kata in re.findall(r"[a-z]+", teks.lower()):
        v[zlib.crc32(kata.encode()) % DIM] += 1
    return v.tolist()


class LLMTiruan:
    """Embedding bag-of-words dan LLM dengan hasil yang bisa diatur per tes."""

    enabled = True

    def __init__(self, tulisan: LLMResult | None = None, embed_gagal: bool = False):
        self.tulisan = tulisan or LLMResult("Tekan Coba Lagi pada transaksi itu.", "ok", 0.1)
        self.embed_gagal = embed_gagal
        self.konten = []

    async def embed(self, text, *, model, dimensi, timeout_s):
        if self.embed_gagal:
            return EmbedResult(None, "kuota", 0.1)
        return EmbedResult(vektor_tiruan(text), "ok", 0.1)

    async def write(self, system_instruction, content, **kwargs):
        self.konten.append(content)
        return self.tulisan


POTONGAN = [
    Potongan("faq-a-1", "Apa arti status Gagal di kasir?", "Gagal artinya server menolak transaksi. Tekan Coba Lagi."),
    Potongan("faq-a-2", "Bagaimana cara impor CSV?", "Buka Katalog Owner, tekan Impor CSV, lalu pilih berkas."),
    Potongan("faq-a-3", "Berapa harga maksimal?", "Harga paling besar Rp100.000.000."),
]


def buat_rag(llm, min_skor=0.3, min_skor_template=None):
    vektor = np.array([vektor_tiruan(p.teks) for p in POTONGAN], dtype=np.float32)
    return FaqRag(POTONGAN, vektor, model="m", dimensi=DIM, min_skor=min_skor, min_skor_template=min_skor_template,
                  llm=llm)


def jawab(r, teks):
    return asyncio.run(r.jawab(teks))


# ---------- Dokumen FAQ di repo ----------

def test_faq_di_repo_terbaca_bersih():
    potongan = baca_potongan()
    assert len(potongan) >= 40
    assert len({p.id for p in potongan}) == len(potongan)
    for p in potongan:
        assert p.judul and p.isi
        assert "Sumber:" not in p.isi        # baris sumber hanya untuk pemeriksa
        assert "[cek FS" not in p.isi        # penanda pemeriksaan tidak ikut ke model
    assert not any(p.id.startswith("faq-README") for p in potongan)


def test_sidik_berubah_bila_isi_berubah():
    ubah = [*POTONGAN[:2], dataclasses.replace(POTONGAN[2], isi="Harga paling besar Rp50.000.000.")]
    assert sidik(POTONGAN) != sidik(ubah)
    assert sidik(POTONGAN) == sidik(list(POTONGAN))


def test_pemotongan_file(tmp_path):
    (tmp_path / "README.md").write_text("## Bukan FAQ\nAturan format.\n", encoding="utf-8")
    (tmp_path / "01-contoh.md").write_text(
        "# Judul file\n\n## Pertanyaan satu?\n\nJawaban satu. **[cek FS: x]**\n\nSumber: kode.py\n\n"
        "## Pertanyaan dua?\nJawaban dua.\n", encoding="utf-8")
    potongan = baca_potongan(tmp_path)
    assert [(p.id, p.judul, p.isi) for p in potongan] == [
        ("faq-01-contoh-1", "Pertanyaan satu?", "Jawaban satu."),
        ("faq-01-contoh-2", "Pertanyaan dua?", "Jawaban dua."),
    ]


# ---------- Index ----------

def test_index_disimpan_dan_dimuat(tmp_path):
    path = tmp_path / "index.npz"
    simpan_index(path, np.array([[3.0, 4.0], [0.0, 2.0]]), model="m", dimensi=2, sidik_faq="abc", ids=["a", "b"])
    vektor, meta = muat_index(path)
    assert meta == {"model": "m", "dimensi": 2, "sidik": "abc", "ids": ["a", "b"]}
    np.testing.assert_allclose(vektor, [[0.6, 0.8], [0.0, 1.0]], rtol=1e-6)   # tersimpan ternormalisasi


def _cfg(**ubah):
    nilai = {"rag_enabled": True, "embedding_model": "m", "embedding_dim": DIM, **ubah}
    return dataclasses.replace(chat_flow.settings, **nilai)


def _siapkan_folder(tmp_path):
    faq = tmp_path / "faq"
    faq.mkdir()
    (faq / "01-a.md").write_text("## Apa arti status Gagal?\nServer menolak transaksi.\n", encoding="utf-8")
    potongan = baca_potongan(faq)
    index = tmp_path / "index.npz"
    simpan_index(index, np.array([vektor_tiruan(p.teks) for p in potongan]), model="m", dimensi=DIM,
                 sidik_faq=sidik(potongan), ids=[p.id for p in potongan])
    return faq, index


def test_muat_rag_berhasil(tmp_path):
    faq, index = _siapkan_folder(tmp_path)
    r, alasan = muat_rag(_cfg(), faq_dir=faq, index_path=index, llm=LLMTiruan())
    assert r is not None and "1 potongan" in alasan
    assert r.min_skor == chat_flow.settings.rag_min_score == 0.6                      # dari conftest
    assert r.min_skor_template == chat_flow.settings.rag_template_min_score == 0.75   # RAG_TEMPLATE_MIN_SCORE


@pytest.mark.parametrize("ubah, kata_alasan", [
    ({"rag_enabled": False}, "RAG_ENABLED=false"),
    ({"embedding_model": "lain"}, "index dibuat dengan"),
    ({"embedding_dim": 32}, "index dibuat dengan"),
])
def test_muat_rag_menolak_pengaturan_tidak_cocok(tmp_path, ubah, kata_alasan):
    faq, index = _siapkan_folder(tmp_path)
    r, alasan = muat_rag(_cfg(**ubah), faq_dir=faq, index_path=index, llm=LLMTiruan())
    assert r is None and kata_alasan in alasan


def test_muat_rag_menolak_faq_yang_berubah_setelah_index_dibuat(tmp_path):
    faq, index = _siapkan_folder(tmp_path)
    (faq / "01-a.md").write_text("## Apa arti status Gagal?\nIsi baru.\n", encoding="utf-8")
    r, alasan = muat_rag(_cfg(), faq_dir=faq, index_path=index, llm=LLMTiruan())
    assert r is None and "jalankan ulang" in alasan


def test_muat_rag_tanpa_index_atau_tanpa_kunci(tmp_path):
    faq, index = _siapkan_folder(tmp_path)
    assert muat_rag(_cfg(), faq_dir=faq, index_path=tmp_path / "tidak-ada.npz", llm=LLMTiruan())[0] is None
    llm_mati = SimpleNamespace(enabled=False)
    assert muat_rag(_cfg(), faq_dir=faq, index_path=index, llm=llm_mati)[1] == "LLM_API_KEY kosong"


# ---------- Menjawab ----------

def test_jawaban_dari_llm_dengan_sumber():
    llm = LLMTiruan()
    hasil = jawab(buat_rag(llm), "status gagal di kasir artinya apa")
    assert (hasil.status, hasil.teks, hasil.fallback) == ("rag", "Tekan Coba Lagi pada transaksi itu.", False)
    assert hasil.sources[0].id == "faq-a-1" and hasil.sources[0].type == "guide"
    assert "PANDUAN" in llm.konten[0] and "status gagal di kasir artinya apa" in llm.konten[0]


# ---------- Sumber yang ditampilkan: paling banyak SELISIH_SUMBER (0,03) di bawah skor teratas ----------

class LLMVektorTetap(LLMTiruan):
    """Embedding pertanyaan selalu [1, 0], jadi skor tiap potongan sama persis dengan komponen pertamanya."""

    async def embed(self, text, *, model, dimensi, timeout_s):
        return EmbedResult([1.0, 0.0], "ok", 0.1)


def rag_dengan_skor(skor, tulisan=None, min_skor=0.5, min_skor_template=None):
    vektor = np.array([[s, (1 - s * s) ** 0.5] for s in skor], dtype=np.float32)
    llm = LLMVektorTetap(tulisan)
    return FaqRag(POTONGAN[:len(skor)], vektor, model="m", dimensi=2, min_skor=min_skor,
                  min_skor_template=min_skor_template, llm=llm), llm


@pytest.mark.parametrize("skor, sumber, dikirim", [
    ([0.95, 0.93, 0.80], ["faq-a-1", "faq-a-2"], 3),              # 0,80: dikirim ke LLM, tidak ditampilkan
    ([0.95, 0.91, 0.90], ["faq-a-1"], 3),                         # selisih 0,04: hanya yang teratas
    ([0.95, 0.94, 0.93], ["faq-a-1", "faq-a-2", "faq-a-3"], 3),   # semua dekat: paling banyak 3
    ([0.95, 0.94, 0.40], ["faq-a-1", "faq-a-2"], 2),              # di bawah RAG_MIN_SCORE: tidak dikirim, tidak tampil
])
def test_sumber_hanya_yang_dekat_dengan_skor_teratas(skor, sumber, dikirim):
    r, llm = rag_dengan_skor(skor)
    hasil = jawab(r, "pertanyaan apa saja")
    assert hasil.status == "rag" and [s.id for s in hasil.sources] == sumber
    assert sum(p.judul in llm.konten[0] for p in POTONGAN) == dikirim   # potongan untuk LLM tidak berubah


def test_sumber_template_tetap_potongan_teratas():
    r, _ = rag_dengan_skor([0.95, 0.94, 0.93], tulisan=LLMResult(None, "server", 0.1), min_skor_template=0.5)
    hasil = jawab(r, "pertanyaan apa saja")
    assert hasil.status == "template" and [s.id for s in hasil.sources] == ["faq-a-1"]


def test_skor_rendah_tidak_dijawab():
    hasil = jawab(buat_rag(LLMTiruan(), min_skor=0.99), "jadwal olahraga")
    assert hasil.teks is None and hasil.status == "rendah" and hasil.fallback is False


@pytest.mark.parametrize("teks_llm", ["TIDAK_ADA", "tidak_ada", "TIDAK ADA", "**TIDAK_ADA**"])
def test_llm_bilang_tidak_ada(teks_llm):
    hasil = jawab(buat_rag(LLMTiruan(LLMResult(teks_llm, "ok", 0.1))), "status gagal di kasir")
    assert hasil.teks is None and hasil.status == "tidak_ada"   # penanda tidak pernah terkirim ke owner


def test_llm_gagal_memakai_isi_potongan():
    hasil = jawab(buat_rag(LLMTiruan(LLMResult(None, "kuota", 0.1))), "status gagal di kasir")
    assert hasil.status == "template" and hasil.fallback is True
    assert "Gagal artinya server menolak transaksi" in hasil.teks
    assert [s.id for s in hasil.sources] == ["faq-a-1"]


def test_angka_karangan_ditolak_penjaga():
    llm = LLMTiruan(LLMResult("Harga paling besar Rp200.000.000.", "ok", 0.1))
    hasil = jawab(buat_rag(llm), "harga maksimal berapa")
    assert hasil.status == "template" and "100.000.000" in hasil.teks


# ---------- RAG_TEMPLATE_MIN_SCORE: isi potongan apa adanya hanya bila skornya cukup ----------

TANYA_GAGAL = "status gagal di kasir"


def _skor(pertanyaan: str) -> float:
    """Skor teratas pertanyaan ini dengan embedding tiruan (dipakai untuk memasang ambang tepat di sekitarnya)."""
    return jawab(buat_rag(LLMTiruan()), pertanyaan).skor


def test_skor_tes_berada_di_antara_ambang():
    assert 0.3 < _skor(TANYA_GAGAL) < 0.99   # syarat tes di bawah: di atas RAG_MIN_SCORE, di bawah 0,99


@pytest.mark.parametrize("geser", [-0.05, 0.0], ids=["skor-di-atas-ambang", "skor-tepat-di-ambang"])
def test_llm_gagal_skor_minimal_ambang_template_memakai_isi_potongan(geser):
    ambang = _skor(TANYA_GAGAL) + geser
    hasil = jawab(buat_rag(LLMTiruan(LLMResult(None, "server", 0.1)), min_skor_template=ambang), TANYA_GAGAL)
    assert hasil.status == "template" and hasil.fallback is True
    assert "Gagal artinya server menolak transaksi" in hasil.teks


@pytest.mark.parametrize("tulisan", [
    LLMResult(None, "lambat", 8.0),                           # LLM gagal
    LLMResult(None, "kosong", 0.1),                           # jawaban kosong
    LLMResult("Tekan Coba Lagi 3 kali.", "ok", 0.1),          # ditolak penjaga: angka 3 tidak ada di FAQ
], ids=["gagal", "kosong", "ditolak-penjaga"])
def test_llm_gagal_skor_di_bawah_ambang_template_membalas_tautan(tulisan):
    skor = _skor(TANYA_GAGAL)
    hasil = jawab(buat_rag(LLMTiruan(tulisan), min_skor_template=skor + 0.01), TANYA_GAGAL)
    assert hasil.teks is None and hasil.status == "llm_gagal" and hasil.fallback is True
    assert hasil.skor == pytest.approx(skor) and [s.id for s in hasil.sources] == ["faq-a-1"]   # untuk log


def test_ambang_template_tidak_pernah_di_bawah_skor_minimum():
    r = buat_rag(LLMTiruan(), min_skor=0.6, min_skor_template=0.5)
    assert r.min_skor_template == 0.6
    assert buat_rag(LLMTiruan(), min_skor=0.6).min_skor_template == 0.6   # tanpa nilai: sama dengan min_skor


def test_ambang_template_tidak_berlaku_bila_llm_berhasil():
    skor = _skor(TANYA_GAGAL)
    hasil = jawab(buat_rag(LLMTiruan(), min_skor_template=skor + 0.01), TANYA_GAGAL)
    assert hasil.status == "rag" and hasil.teks == "Tekan Coba Lagi pada transaksi itu."


def test_angka_dari_faq_diterima():
    llm = LLMTiruan(LLMResult("Harga paling besar Rp100.000.000.", "ok", 0.1))
    assert jawab(buat_rag(llm), "harga maksimal berapa").status == "rag"


def test_markdown_dibuang():
    llm = LLMTiruan(LLMResult("**Tekan** Coba Lagi.", "ok", 0.1))
    assert jawab(buat_rag(llm), "status gagal di kasir").teks == "Tekan Coba Lagi."


def test_embedding_gagal():
    hasil = jawab(buat_rag(LLMTiruan(embed_gagal=True)), "status gagal di kasir")
    assert hasil.teks is None and hasil.status == "embedding_gagal" and hasil.fallback is True


# ---------- Lewat /v1/chat ----------

@pytest.fixture
def panduan(monkeypatch):
    monkeypatch.setattr(chat_flow, "classify", lambda message: ("tanya_panduan", 0.95))

    def _pasang(r):
        monkeypatch.setattr(chat_flow, "get_rag", lambda: r)
    return _pasang


def kirim(client, pesan):
    res = client.post("/v1/chat", json={"message": pesan, "session_id": SESSION}, headers=KEY)
    assert res.status_code == 200
    return res.json()["data"]


def test_chat_memakai_rag(client, panduan):
    panduan(buat_rag(LLMTiruan()))
    data = kirim(client, "status gagal di kasir artinya apa")
    assert data["intent"] == "tanya_panduan"
    assert data["reply"] == "Tekan Coba Lagi pada transaksi itu."
    assert data["sources"][0]["id"] == "faq-a-1" and data["fallback"] is False


def test_chat_rag_tidak_ketemu_kembali_ke_tautan(client, panduan):
    panduan(buat_rag(LLMTiruan(), min_skor=0.99))
    data = kirim(client, "status aplikasi kasir")
    assert "dokumen FAQ" in data["reply"] and data["sources"][0]["id"] == "faq" and data["fallback"] is False


def test_chat_llm_gagal_skor_di_bawah_ambang_template_tautan_dengan_fallback(client, panduan):
    panduan(buat_rag(LLMTiruan(LLMResult(None, "kuota", 0.1)), min_skor_template=0.99))
    data = kirim(client, "status gagal di kasir artinya apa")
    assert "dokumen FAQ" in data["reply"] and data["sources"][0]["id"] == "faq" and data["fallback"] is True


def test_chat_llm_gagal_skor_di_atas_ambang_template_isi_potongan(client, panduan):
    panduan(buat_rag(LLMTiruan(LLMResult(None, "kuota", 0.1)), min_skor_template=0.3))
    data = kirim(client, "status gagal di kasir artinya apa")
    assert "Gagal artinya server menolak transaksi" in data["reply"]
    assert data["sources"][0]["id"] == "faq-a-1" and data["fallback"] is True


def test_chat_embedding_gagal_tautan_dengan_fallback(client, panduan):
    panduan(buat_rag(LLMTiruan(embed_gagal=True)))
    data = kirim(client, "status aplikasi kasir")
    assert "dokumen FAQ" in data["reply"] and data["fallback"] is True


def test_chat_rag_nonaktif_tetap_tautan(client, panduan):
    panduan(None)
    assert "dokumen FAQ" in kirim(client, "status aplikasi kasir")["reply"]


def test_rag_mati_di_tes_umum():
    assert chat_flow.settings.rag_enabled is False
    assert muat_rag()[0] is None


# ---------- LLMClient.embed ----------

class _ModelsTiruan:
    def __init__(self, hasil=None, error=None, jeda=0.0):
        self.hasil, self.error, self.jeda, self.panggilan = hasil, error, jeda, []

    async def embed_content(self, *, model, contents, config):
        self.panggilan.append((model, contents, config.output_dimensionality))
        if self.jeda:
            await asyncio.sleep(self.jeda)
        if self.error:
            raise self.error
        return self.hasil


def _klien(models):
    return LLMClient("kunci", "flash", client=SimpleNamespace(aio=SimpleNamespace(models=models)))


def test_embed_berhasil():
    models = _ModelsTiruan(SimpleNamespace(embeddings=[SimpleNamespace(values=[0.1, 0.2])]))
    hasil = asyncio.run(_klien(models).embed("teks", model="gemini-embedding-2", dimensi=2, timeout_s=1))
    assert hasil.ok and hasil.values == [0.1, 0.2]
    assert models.panggilan == [("gemini-embedding-2", "teks", 2)]


@pytest.mark.parametrize("models, kategori", [
    (_ModelsTiruan(SimpleNamespace(embeddings=[])), "konfigurasi"),
    (_ModelsTiruan(SimpleNamespace(embeddings=[SimpleNamespace(values=[1.0])] * 2)), "konfigurasi"),
    (_ModelsTiruan(error=ConnectionError("putus")), "jaringan"),
    (_ModelsTiruan(SimpleNamespace(embeddings=[SimpleNamespace(values=[1.0])]), jeda=0.5), "lambat"),
])
def test_embed_gagal_tidak_melempar_error(models, kategori):
    hasil = asyncio.run(_klien(models).embed("teks", model="m", dimensi=1, timeout_s=0.05))
    assert not hasil.ok and hasil.category == kategori


def test_embed_tanpa_kunci_nonaktif():
    hasil = asyncio.run(LLMClient("", "flash").embed("teks", model="m", dimensi=1, timeout_s=1))
    assert hasil.category == "nonaktif"
