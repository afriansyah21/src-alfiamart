"""Hedging di LLMClient.write (app/llm_client.py): bila percobaan 1 belum selesai setelah LLM_HEDGE_SECONDS, percobaan 2
dikirim bersamaan, dan jawaban berhasil yang datang lebih dulu dipakai.

Client Gemini tiruan, tanpa panggilan asli. Waktu diperkecil (batas di bawah 3 detik, hedging 0,2 detik) supaya tes cepat;
aturannya sama dengan nilai asli (batas 8 detik, hedging 3,5 detik). Aturan ulang-sekali untuk error server tanpa hedging
(LLM_HEDGE_SECONDS=0, bawaan konstruktor) diuji di tests/test_llm_ulang.py.
"""
import asyncio
import dataclasses
import gc
import logging
import time

import pytest

from app import llm_client
from app.llm_client import ULANG_JEDA_S, LLMClient
from tests.test_llm_ulang import _err, berhasil, gagal

HEDGE = 0.2
TOLERANSI = 0.1   # jam event loop asyncio di Windows (Python 3.12) beresolusi sekitar 16 milidetik
LEBIH_AWAL = 0.03  # timer asyncio boleh berbunyi sedikit lebih awal (sebesar resolusi jam)


class _GeminiTercatat:
    """generate_content tiruan: panggilan ke-i menjalankan langkah ke-i. Mencatat waktu mulai dan pembatalan."""

    def __init__(self, *langkah):
        self.langkah = list(langkah)
        self.calls = []
        self.mulai = []
        self.dibatalkan = []   # nomor panggilan yang dibatalkan (oleh percobaan lain, tenggat, atau pemanggil)
        tiruan = self

        class _Models:
            async def generate_content(self, **kwargs):
                tiruan.calls.append(kwargs)
                nomor = len(tiruan.calls)
                tiruan.mulai.append(time.perf_counter())
                try:
                    return await tiruan.langkah[nomor - 1]()
                except asyncio.CancelledError:
                    tiruan.dibatalkan.append(nomor)
                    raise

        class _Aio:
            models = _Models()

        self.aio = _Aio()

    @property
    def model_dipanggil(self) -> list[str]:
        return [c["model"] for c in self.calls]

    def jeda_mulai(self) -> float:
        """Selisih waktu mulai panggilan 2 terhadap panggilan 1."""
        return self.mulai[1] - self.mulai[0]


def _llm(*langkah, timeout_s=2.0, hedge_s=HEDGE, model_cadangan="model-cadangan"):
    gemini = _GeminiTercatat(*langkah)
    llm = LLMClient("", "model-utama", timeout_s=timeout_s, client=gemini, model_cadangan=model_cadangan,
                    hedge_s=hedge_s)
    return llm, gemini


def _tulis(llm):
    """Jalankan write(); pastikan tidak ada task yang tertinggal saat write() kembali. Hasil: (LLMResult, detik)."""
    async def utama():
        hasil = await llm.write("aturan", "isi")
        return hasil, asyncio.all_tasks() - {asyncio.current_task()}

    mulai = time.perf_counter()
    hasil, tertinggal = asyncio.run(utama())
    assert tertinggal == set()
    return hasil, time.perf_counter() - mulai


def _pesan(caplog) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.name == "ai-service.llm"]


# ---------- Kapan percobaan 2 dimulai ----------

def test_percobaan_1_selesai_sebelum_hedge_tanpa_percobaan_2(caplog):
    caplog.set_level(logging.INFO)
    llm, gemini = _llm(berhasil(setelah=0.05), berhasil("tidak boleh dipakai"))
    hasil, _ = _tulis(llm)
    assert hasil.ok and hasil.text == "Omzet kemarin Rp2.486.500." and hasil.model == "model-utama"
    assert hasil.percobaan == 1 and hasil.menang == 1 and hasil.alasan == ""
    assert gemini.model_dipanggil == ["model-utama"]
    assert not [m for m in _pesan(caplog) if "percobaan kedua" in m or "dibatalkan" in m]


def test_percobaan_1_lambat_percobaan_2_menang_percobaan_1_dibatalkan():
    llm, gemini = _llm(berhasil("jawaban percobaan 1", setelah=1.5), berhasil("jawaban percobaan 2", setelah=0.1))
    hasil, lama = _tulis(llm)
    assert hasil.ok and hasil.text == "jawaban percobaan 2"
    assert hasil.menang == 2 and hasil.percobaan == 2 and hasil.alasan == "lambat" and hasil.model == "model-cadangan"
    assert HEDGE - LEBIH_AWAL <= gemini.jeda_mulai() < HEDGE + TOLERANSI   # dimulai setelah LLM_HEDGE_SECONDS
    assert gemini.dibatalkan == [1]          # percobaan 1 baru dibatalkan setelah percobaan 2 menang
    assert lama < 0.3 + 2 * TOLERANSI        # tidak menunggu percobaan 1 (1,5 detik)


def test_percobaan_1_menang_setelah_percobaan_2_dimulai_percobaan_2_dibatalkan():
    llm, gemini = _llm(berhasil("jawaban percobaan 1", setelah=0.4), berhasil("jawaban percobaan 2", setelah=1.5))
    hasil, lama = _tulis(llm)
    assert hasil.ok and hasil.text == "jawaban percobaan 1" and hasil.model == "model-utama"
    assert hasil.menang == 1 and hasil.percobaan == 2 and hasil.alasan == "lambat"
    assert gemini.dibatalkan == [2] and lama < 0.4 + 2 * TOLERANSI


@pytest.mark.parametrize("langkah_2", [
    gagal(_err(503, "UNAVAILABLE"), setelah=0.05),
    gagal(_err(429, "RESOURCE_EXHAUSTED"), setelah=0.05),
    berhasil(None, setelah=0.05),
], ids=["server", "kuota", "kosong"])
def test_percobaan_2_karena_lambat_gagal_percobaan_1_tetap_selesai_dan_dipakai(langkah_2):
    llm, gemini = _llm(berhasil("jawaban percobaan 1", setelah=0.6), langkah_2)
    hasil, _ = _tulis(llm)
    assert hasil.ok and hasil.text == "jawaban percobaan 1" and hasil.model == "model-utama"
    assert hasil.menang == 1 and hasil.percobaan == 2 and hasil.alasan == "lambat"
    assert len(gemini.calls) == 2           # percobaan 2 gagal karena server pun tidak memicu percobaan ketiga
    assert gemini.dibatalkan == []          # percobaan 1 tidak dibatalkan, ditunggu sampai selesai


def test_error_server_cepat_percobaan_2_langsung_tanpa_menunggu_hedge(caplog):
    """503 seketika dengan batas 3 detik: sisa sekitar 3 detik (minimal 2,5), jadi percobaan 2 dimulai setelah jeda
    0,3 detik, jauh sebelum LLM_HEDGE_SECONDS (1,5 detik di tes ini)."""
    caplog.set_level(logging.INFO)
    llm, gemini = _llm(gagal(_err(503, "UNAVAILABLE")), berhasil(), timeout_s=3.0, hedge_s=1.5)
    hasil, lama = _tulis(llm)
    assert hasil.ok and hasil.menang == 2 and hasil.percobaan == 2 and hasil.alasan == "server"
    assert ULANG_JEDA_S - LEBIH_AWAL <= gemini.jeda_mulai() < ULANG_JEDA_S + TOLERANSI
    assert lama < 1.0
    assert [m for m in _pesan(caplog) if m.startswith("llm percobaan kedua dimulai trace=- alasan=server detik=")]


@pytest.mark.parametrize("langkah_1, langkah_2, kategori, model", [
    # Keduanya dipotong di tenggat yang sama; mana yang tercatat terakhir tergantung urutan timer, jadi model tidak dicek.
    (berhasil(setelah=5), berhasil(setelah=5), "lambat", None),
    (berhasil(setelah=5), gagal(_err(503, "UNAVAILABLE"), setelah=0.05), "lambat", "model-utama"),
    (gagal(_err(503, "UNAVAILABLE"), setelah=0.4), berhasil(setelah=5), "lambat", "model-cadangan"),
    (gagal(_err(503, "UNAVAILABLE"), setelah=0.4), gagal(_err(429, "RESOURCE_EXHAUSTED"), setelah=0.05), "server",
     "model-utama"),
], ids=["keduanya-lambat", "p2-server-p1-lambat", "p1-server-p2-lambat", "p2-kuota-p1-server"])
def test_keduanya_gagal_atau_lambat_hasil_gagal_di_dalam_batas(langkah_1, langkah_2, kategori, model):
    """category dan model = percobaan yang terakhir selesai. Total tidak pernah melebihi batas."""
    batas = 0.8
    llm, gemini = _llm(langkah_1, langkah_2, timeout_s=batas)
    hasil, lama = _tulis(llm)
    assert not hasil.ok and hasil.text is None and hasil.menang == 0
    assert hasil.category == kategori and (model is None or hasil.model == model)
    assert hasil.percobaan == 2 and hasil.alasan == "lambat" and len(gemini.calls) == 2
    assert hasil.seconds <= batas + 0.05 and lama < batas + 2 * TOLERANSI


def test_tenggat_memotong_kedua_percobaan_dan_dicatat_lambat(caplog):
    caplog.set_level(logging.INFO)
    llm, gemini = _llm(berhasil(setelah=5), berhasil(setelah=5), timeout_s=0.6)
    hasil, _ = _tulis(llm)
    assert hasil.category == "lambat" and sorted(gemini.dibatalkan) == [1, 2]
    lambat = [m for m in _pesan(caplog) if m.startswith("llm gagal trace=- kategori=lambat jenis=TimeoutError ")]
    assert sorted(m.rsplit(" percobaan=", 1)[1] for m in lambat) == ["1 model=model-utama", "2 model=model-cadangan"]
    assert not [m for m in _pesan(caplog) if m.startswith("llm dibatalkan")]   # dipotong tenggat, bukan kalah


# ---------- LLM_HEDGE_SECONDS=0 dan batas pendek ----------

@pytest.mark.parametrize("hedge_s, jumlah_panggilan", [(0.0, 1), (0.1, 2)], ids=["hedge-0-mati", "hedge-0,1-pembanding"])
def test_hedge_0_tidak_mengirim_percobaan_kedua(hedge_s, jumlah_panggilan):
    """Percobaan 1 butuh 0,4 detik. LLM_HEDGE_SECONDS=0: satu panggilan saja, seperti sebelum tahap ini."""
    llm, gemini = _llm(berhasil("jawaban percobaan 1", setelah=0.4), berhasil("jawaban percobaan 2", setelah=1.0),
                       hedge_s=hedge_s)
    hasil, _ = _tulis(llm)
    assert hasil.ok and hasil.text == "jawaban percobaan 1" and hasil.menang == 1
    assert len(gemini.calls) == jumlah_panggilan and hasil.percobaan == jumlah_panggilan


def test_hedge_0_lambat_sampai_batas_tanpa_percobaan_kedua():
    llm, gemini = _llm(berhasil(setelah=5), berhasil(), timeout_s=0.3, hedge_s=0)
    hasil, lama = _tulis(llm)
    assert hasil.category == "lambat" and hasil.percobaan == 1 and hasil.alasan == "" and len(gemini.calls) == 1
    assert lama < 0.3 + 2 * TOLERANSI


def test_hedge_tidak_berjalan_bila_batas_panggilan_lebih_pendek():
    """Mis. timeout_s per panggilan lebih kecil dari LLM_HEDGE_SECONDS: tidak ada percobaan kedua untuk lambat."""
    llm, gemini = _llm(berhasil(setelah=5), berhasil(), timeout_s=0.3, hedge_s=0.5)
    hasil, _ = _tulis(llm)
    assert hasil.category == "lambat" and hasil.percobaan == 1 and len(gemini.calls) == 1


# ---------- Model percobaan 2 ----------

def test_model_cadangan_dipakai_di_percobaan_2_hedging():
    llm, gemini = _llm(berhasil(setelah=1.0), berhasil("jawaban percobaan 2"), model_cadangan="model-cadangan")
    hasil, _ = _tulis(llm)
    assert gemini.model_dipanggil == ["model-utama", "model-cadangan"]
    assert hasil.model == "model-cadangan" and hasil.menang == 2 and hasil.text == "jawaban percobaan 2"
    # Isi dan pengaturan (thinking, temperature, batas token) sama di kedua percobaan.
    assert gemini.calls[1]["contents"] == "isi" and gemini.calls[1]["config"] is gemini.calls[0]["config"]


@pytest.mark.parametrize("cadangan", ["", "model-utama", "  model-utama  "], ids=["kosong", "sama", "sama-berspasi"])
def test_hedging_mati_bila_cadangan_kosong_atau_sama(cadangan):
    """LLM_HEDGE_SECONDS > 0 tetapi tidak ada cadangan: percobaan 1 ditunggu sendirian, tanpa permintaan kedua."""
    llm, gemini = _llm(berhasil("jawaban percobaan 1", setelah=0.5), berhasil("jawaban percobaan 2"),
                       model_cadangan=cadangan)
    assert llm.hedge_s == HEDGE and llm.hedging_aktif is False
    hasil, _ = _tulis(llm)
    assert hasil.ok and hasil.text == "jawaban percobaan 1" and hasil.menang == 1
    assert hasil.percobaan == 1 and hasil.alasan == "" and gemini.model_dipanggil == ["model-utama"]


def test_tanpa_cadangan_error_server_tetap_diulang_ke_model_yang_sama():
    """Hedging mati tanpa cadangan, tetapi ulang-sekali untuk error server tetap berlaku seperti sebelumnya."""
    llm, gemini = _llm(gagal(_err(503, "UNAVAILABLE")), berhasil(), timeout_s=3.0, model_cadangan="")
    hasil, _ = _tulis(llm)
    assert hasil.ok and hasil.alasan == "server" and gemini.model_dipanggil == ["model-utama", "model-utama"]


@pytest.mark.parametrize("model, cadangan, hedge, harapan", [
    ("m-utama", "m-cadangan", 3.5, "model=m-cadangan, hedging aktif setelah 3.5 detik, diulang untuk error server dan kuota"),
    ("m-utama", "m-cadangan", 0.0, "model=m-cadangan, hedging mati (LLM_HEDGE_SECONDS=0), diulang untuk error server dan "
                                   "kuota"),
    ("m-utama", "", 3.5, "model=m-utama (LLM_MODEL_CADANGAN kosong), hedging mati, diulang hanya untuk error server"),
    ("m-utama", "m-utama", 3.5, "model=m-utama (LLM_MODEL_CADANGAN sama dengan LLM_MODEL), hedging mati, diulang hanya "
                                "untuk error server"),
], ids=["aktif", "hedge-0", "cadangan-kosong", "cadangan-sama"])
def test_keterangan_percobaan_kedua_untuk_log_startup(model, cadangan, hedge, harapan):
    assert llm_client.keterangan_percobaan_kedua(model, cadangan, hedge) == harapan


# ---------- Pemanasan: satu percobaan, tanpa hedging ----------

@pytest.mark.parametrize("langkah_1, kategori", [
    (berhasil("ok", setelah=0.5), "ok"),                       # lebih lama dari LLM_HEDGE_SECONDS: tanpa hedging
    (gagal(_err(503, "UNAVAILABLE")), "server"),               # tanpa ulang untuk error server
    (gagal(_err(429, "RESOURCE_EXHAUSTED")), "kuota"),         # tanpa ulang untuk kuota walau ada cadangan
], ids=["lambat", "server", "kuota"])
def test_pemanasan_satu_percobaan_tanpa_hedging(caplog, langkah_1, kategori):
    caplog.set_level(logging.INFO)
    llm, gemini = _llm(langkah_1, berhasil("tidak boleh dipanggil"), timeout_s=3.0)
    assert llm.hedging_aktif   # ada cadangan dan hedging 0,2 detik: tanpa satu_percobaan, permintaan kedua terkirim
    asyncio.run(llm_client.pemanasan(llm))
    assert gemini.model_dipanggil == ["model-utama"]
    [hasil] = [m for m in _pesan(caplog) if m.startswith("llm pemanasan")]
    assert hasil.startswith("llm pemanasan ok detik=" if kategori == "ok" else f"llm pemanasan gagal kategori={kategori} ")
    assert not [m for m in _pesan(caplog) if "percobaan kedua" in m]


def test_get_llm_memakai_pengaturan_hedging(monkeypatch):
    monkeypatch.setattr(llm_client, "_llm", None)
    monkeypatch.setattr(llm_client, "settings",
                        dataclasses.replace(llm_client.settings, llm_hedge_s=2.5, llm_model_cadangan="model-cadangan"))
    llm = llm_client.get_llm()
    assert llm.hedge_s == 2.5 and llm.model_cadangan == "model-cadangan"


# ---------- Log ----------

def test_log_hedging_mencatat_alasan_pemenang_dan_pembatalan_tanpa_isi(caplog):
    caplog.set_level(logging.INFO)
    llm, _ = _llm(berhasil("JAWABAN-RAHASIA-1", setelah=1.5), berhasil("JAWABAN-RAHASIA-2", setelah=0.1))
    asyncio.run(llm.write("ATURAN-RAHASIA", "PROMPT-RAHASIA"))
    baris = _pesan(caplog)
    assert len(baris) == 3
    assert baris[0].startswith("llm percobaan kedua dimulai trace=- alasan=lambat detik=")
    assert baris[0].endswith(" percobaan=2 model=model-cadangan")
    assert baris[1].startswith("llm ok trace=- detik=") and baris[1].endswith(" percobaan=2 model=model-cadangan")
    assert baris[2].startswith("llm dibatalkan trace=- alasan=kalah detik=")
    assert baris[2].endswith(" percobaan=1 model=model-utama")
    assert "RAHASIA" not in caplog.text


# ---------- Tidak ada task yang tertinggal ----------

def test_write_dibatalkan_pemanggil_kedua_percobaan_ikut_berhenti(caplog):
    """Mis. pemanasan dibatalkan saat layanan berhenti: kedua percobaan dibatalkan dan ditunggu sampai berhenti."""
    caplog.set_level(logging.INFO)
    llm, gemini = _llm(berhasil(setelah=5), berhasil(setelah=5))

    async def utama():
        task = asyncio.create_task(llm.write("aturan", "isi"))
        await asyncio.sleep(HEDGE + 0.2)        # hedging sudah berjalan: dua percobaan aktif
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        return asyncio.all_tasks() - {asyncio.current_task()}

    assert asyncio.run(utama()) == set()
    assert sorted(gemini.dibatalkan) == [1, 2]
    batal = [m for m in _pesan(caplog) if m.startswith("llm dibatalkan")]
    assert len(batal) == 2 and all(m.startswith("llm dibatalkan trace=- alasan=dihentikan ") for m in batal)


@pytest.mark.parametrize("skenario", [
    lambda: _llm(berhasil(setelah=1.5), berhasil(setelah=0.1)),                       # percobaan 1 kalah
    lambda: _llm(berhasil(setelah=0.4), berhasil(setelah=1.5)),                       # percobaan 2 kalah
    lambda: _llm(berhasil(setelah=5), berhasil(setelah=5), timeout_s=0.5),            # keduanya dipotong tenggat
    lambda: _llm(gagal(_err(503, "UNAVAILABLE")), berhasil(), timeout_s=3.0),          # ulang karena error server
], ids=["p1-kalah", "p2-kalah", "tenggat", "server"])
def test_tidak_ada_task_tertinggal_dan_tanpa_peringatan_asyncio(caplog, skenario):
    """Saat write() kembali, semua percobaan sudah BERHENTI, bukan sekadar diminta berhenti (task.cancel() saja masih
    menyisakan task tertunda sampai putaran loop berikutnya). Diperiksa di dalam loop, tepat setelah write() kembali:
    pemeriksaan sesudah loop selesai tidak bisa membedakan, karena loop masih menjalankan satu putaran lagi.
    Lalu loop ditutup dan sampah dikumpulkan: tidak boleh ada pesan asyncio (mis. "Task was destroyed but it is
    pending" atau "Task exception was never retrieved")."""
    caplog.set_level(logging.WARNING, logger="asyncio")
    llm, _ = skenario()

    async def utama():
        hasil = await llm.write("aturan", "isi")
        return hasil, [t for t in asyncio.all_tasks() if t is not asyncio.current_task()]

    loop = asyncio.new_event_loop()
    try:
        hasil, tertinggal = loop.run_until_complete(utama())
    finally:
        loop.close()
    del loop
    gc.collect()
    assert tertinggal == []
    assert hasil.category in ("ok", "lambat")
    assert not [r for r in caplog.records if r.name == "asyncio"]
