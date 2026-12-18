"""Ulang sekali untuk error server, dan untuk kuota bila ada model cadangan, di LLMClient.write (app/llm_client.py).

Client Gemini tiruan, tanpa panggilan asli.
"""
import asyncio
import logging
import time

import pytest
from google.genai import errors

from app import llm_client
from app.llm_client import ULANG_JEDA_S, ULANG_MIN_SISA_S, LLMClient, LLMResult


class _Resp:
    def __init__(self, text):
        self.text = text
        self.usage_metadata = None


class _GeminiBerurutan:
    """client.aio.models.generate_content tiruan: panggilan ke-i menjalankan langkah ke-i (boleh melempar error)."""

    def __init__(self, *langkah):
        self.langkah = list(langkah)
        self.calls = []
        tiruan = self

        class _Models:
            async def generate_content(self, **kwargs):
                tiruan.calls.append(kwargs)
                return await tiruan.langkah[len(tiruan.calls) - 1]()

        class _Aio:
            models = _Models()

        self.aio = _Aio()

    @property
    def model_dipanggil(self) -> list[str]:
        return [c["model"] for c in self.calls]


def _llm(*langkah, timeout_s=8.0, model_cadangan=""):
    gemini = _GeminiBerurutan(*langkah)
    return LLMClient("", "model-utama", timeout_s=timeout_s, client=gemini, model_cadangan=model_cadangan), gemini


def _err(code, status="SIMULASI"):
    cls = errors.ClientError if code < 500 else errors.ServerError
    return cls(code, {"error": {"code": code, "message": "simulasi", "status": status}})


def gagal(error, setelah=0.0):
    async def langkah():
        if setelah:
            await asyncio.sleep(setelah)
        raise error
    return langkah


def berhasil(teks="Omzet kemarin Rp2.486.500.", setelah=0.0):
    async def langkah():
        if setelah:
            await asyncio.sleep(setelah)
        return _Resp(teks)
    return langkah


def test_nilai_aturan_ulang():
    assert ULANG_MIN_SISA_S == 2.5 and ULANG_JEDA_S == 0.3


def test_503_lalu_berhasil():
    llm, gemini = _llm(gagal(_err(503, "UNAVAILABLE")), berhasil())
    hasil = asyncio.run(llm.write("aturan", "isi"))
    assert hasil.ok and hasil.category == "ok" and hasil.text == "Omzet kemarin Rp2.486.500."
    assert hasil.percobaan == 2 and hasil.model == "model-utama"
    assert hasil.menang == 2 and hasil.alasan == "server"
    assert gemini.model_dipanggil == ["model-utama", "model-utama"]   # cadangan kosong: model yang sama
    # Jeda ikut dihitung di total. Toleransi 0,03 detik: di Windows (Python 3.12) timer asyncio boleh berbunyi sampai
    # sekitar 16 milidetik lebih awal, jadi sleep(0,3) kadang terukur 0,298 detik (sekitar 6% percobaan, sudah terjadi
    # sebelum hedging ditambahkan).
    assert hasil.seconds >= ULANG_JEDA_S - 0.03


def test_503_dua_kali_tanpa_percobaan_ketiga():
    llm, gemini = _llm(gagal(_err(503, "UNAVAILABLE")), gagal(_err(503, "UNAVAILABLE")))
    hasil = asyncio.run(llm.write("aturan", "isi"))
    assert not hasil.ok and hasil.category == "server" and hasil.percobaan == 2
    assert len(gemini.calls) == 2


@pytest.mark.parametrize("batas, setelah", [(2.0, 0.0), (3.0, 0.6)], ids=["batas-2-detik", "503-setelah-0,6-detik"])
def test_503_dengan_sisa_waktu_di_bawah_2_5_detik_tidak_diulang(caplog, batas, setelah):
    caplog.set_level(logging.INFO)
    llm, gemini = _llm(gagal(_err(503, "UNAVAILABLE"), setelah=setelah), berhasil(), timeout_s=batas)
    hasil = asyncio.run(llm.write("aturan", "isi"))
    assert hasil.category == "server" and hasil.percobaan == 1 and len(gemini.calls) == 1
    assert any(r.getMessage().startswith("llm tidak diulang trace=- sisa=") for r in caplog.records)


def test_503_dengan_sisa_waktu_cukup_diulang():
    """Pembanding tes di atas: batas 3 detik dan 503 seketika, jadi sisanya sekitar 3 detik (minimal 2,5)."""
    llm, gemini = _llm(gagal(_err(503, "UNAVAILABLE")), berhasil(), timeout_s=3.0)
    hasil = asyncio.run(llm.write("aturan", "isi"))
    assert hasil.ok and hasil.percobaan == 2 and len(gemini.calls) == 2


@pytest.mark.parametrize("langkah, kategori", [
    (gagal(TimeoutError()), "lambat"),            # batas waktu pustaka HTTP SDK, datang saat sisa waktu masih banyak
    (gagal(_err(400, "INVALID_ARGUMENT")), "konfigurasi"),
    (gagal(ConnectionError()), "jaringan"),
    (berhasil(None), "kosong"),
], ids=["batas-waktu", "konfigurasi", "jaringan", "kosong"])
def test_kategori_selain_server_dan_kuota_tidak_diulang(langkah, kategori):
    """Walaupun ada model cadangan. Kuota (429) diuji terpisah di bawah karena diulang bila ada cadangan."""
    llm, gemini = _llm(langkah, berhasil(), model_cadangan="model-cadangan")
    hasil = asyncio.run(llm.write("aturan", "isi"))
    assert hasil.category == kategori and hasil.text is None
    assert hasil.percobaan == 1 and gemini.model_dipanggil == ["model-utama"]


# ---------- Kuota (429): diulang hanya ke model cadangan yang berbeda ----------

def test_429_dengan_cadangan_berbeda_diulang_ke_model_cadangan(caplog):
    caplog.set_level(logging.INFO)
    llm, gemini = _llm(gagal(_err(429, "RESOURCE_EXHAUSTED")), berhasil(), model_cadangan="model-cadangan")
    hasil = asyncio.run(llm.write("aturan", "isi"))
    assert hasil.ok and hasil.menang == 2 and hasil.percobaan == 2 and hasil.alasan == "kuota"
    assert hasil.model == "model-cadangan" and gemini.model_dipanggil == ["model-utama", "model-cadangan"]
    assert hasil.seconds >= ULANG_JEDA_S - 0.03                    # jeda yang sama dengan error server
    baris = [r.getMessage() for r in caplog.records if r.name == "ai-service.llm"]
    assert baris[0].startswith("llm gagal trace=- kategori=kuota ")
    assert baris[1].startswith("llm percobaan kedua dimulai trace=- alasan=kuota detik=")
    assert baris[1].endswith(" percobaan=2 model=model-cadangan")


@pytest.mark.parametrize("cadangan", ["", "model-utama", "  model-utama  "], ids=["kosong", "sama", "sama-berspasi"])
def test_429_tanpa_cadangan_atau_cadangan_sama_tidak_diulang(cadangan):
    llm, gemini = _llm(gagal(_err(429, "RESOURCE_EXHAUSTED")), berhasil(), model_cadangan=cadangan)
    hasil = asyncio.run(llm.write("aturan", "isi"))
    assert hasil.category == "kuota" and hasil.text is None
    assert hasil.percobaan == 1 and hasil.alasan == "" and gemini.model_dipanggil == ["model-utama"]


@pytest.mark.parametrize("batas, setelah", [(2.0, 0.0), (3.0, 0.6)], ids=["batas-2-detik", "429-setelah-0,6-detik"])
def test_429_dengan_sisa_waktu_di_bawah_2_5_detik_tidak_diulang(caplog, batas, setelah):
    caplog.set_level(logging.INFO)
    llm, gemini = _llm(gagal(_err(429, "RESOURCE_EXHAUSTED"), setelah=setelah), berhasil(), timeout_s=batas,
                       model_cadangan="model-cadangan")
    hasil = asyncio.run(llm.write("aturan", "isi"))
    assert hasil.category == "kuota" and hasil.percobaan == 1 and len(gemini.calls) == 1
    assert any(r.getMessage().startswith("llm tidak diulang trace=- sisa=") and r.getMessage().endswith(" kategori=kuota")
               for r in caplog.records)


def test_429_di_model_cadangan_juga_tanpa_percobaan_ketiga():
    llm, gemini = _llm(gagal(_err(429, "RESOURCE_EXHAUSTED")), gagal(_err(429, "RESOURCE_EXHAUSTED")),
                       model_cadangan="model-cadangan")
    hasil = asyncio.run(llm.write("aturan", "isi"))
    assert not hasil.ok and hasil.category == "kuota" and hasil.model == "model-cadangan"
    assert hasil.percobaan == 2 and hasil.alasan == "kuota" and len(gemini.calls) == 2


def test_batas_waktu_kita_tidak_diulang():
    """Gemini tidak menjawab sampai batas habis: kategori lambat, tanpa percobaan kedua."""
    llm, gemini = _llm(berhasil(setelah=1), berhasil(), timeout_s=0.05)
    hasil = asyncio.run(llm.write("aturan", "isi"))
    assert hasil.category == "lambat" and hasil.percobaan == 1 and len(gemini.calls) == 1


def test_model_cadangan_dipakai_pada_percobaan_kedua():
    llm, gemini = _llm(gagal(_err(503, "UNAVAILABLE")), berhasil(), model_cadangan="model-cadangan")
    hasil = asyncio.run(llm.write("aturan", "isi"))
    assert hasil.ok and hasil.percobaan == 2 and hasil.model == "model-cadangan"
    assert gemini.model_dipanggil == ["model-utama", "model-cadangan"]
    # Isi dan pengaturan (thinking, temperature, batas token) sama di kedua percobaan.
    assert gemini.calls[1]["contents"] == "isi" and gemini.calls[1]["config"] is gemini.calls[0]["config"]


def test_model_cadangan_tidak_dipakai_bila_percobaan_pertama_berhasil():
    llm, gemini = _llm(berhasil(), model_cadangan="model-cadangan")
    hasil = asyncio.run(llm.write("aturan", "isi"))
    assert hasil.ok and hasil.percobaan == 1 and hasil.model == "model-utama"
    assert gemini.model_dipanggil == ["model-utama"]


def test_total_waktu_tidak_melebihi_batas(monkeypatch):
    """503 setelah 0,1 detik, lalu percobaan kedua menggantung: dipotong di sisa waktu, jadi total tetap di dalam batas.

    Bila percobaan kedua diberi batas penuh, totalnya sekitar 0,1 + 0,05 + 0,8 = 0,95 detik. Konstanta diperkecil supaya
    tes cepat; aturannya sama dengan nilai asli (2,5 dan 0,3 detik).
    """
    monkeypatch.setattr(llm_client, "ULANG_MIN_SISA_S", 0.5)
    monkeypatch.setattr(llm_client, "ULANG_JEDA_S", 0.05)
    batas = 0.8
    llm, gemini = _llm(gagal(_err(503, "UNAVAILABLE"), setelah=0.1), berhasil(setelah=5), timeout_s=batas)
    mulai = time.perf_counter()
    hasil = asyncio.run(llm.write("aturan", "isi"))
    lama = time.perf_counter() - mulai
    assert hasil.category == "lambat" and hasil.percobaan == 2 and len(gemini.calls) == 2
    assert hasil.seconds <= batas + 0.05
    assert lama < 0.95


def test_setiap_percobaan_dicatat_tanpa_isi(caplog):
    caplog.set_level(logging.INFO)
    llm, _ = _llm(gagal(_err(503, "UNAVAILABLE")), berhasil("JAWABAN-RAHASIA"), model_cadangan="model-cadangan")
    asyncio.run(llm.write("ATURAN-RAHASIA", "PROMPT-RAHASIA"))
    baris = [r.getMessage() for r in caplog.records if r.name == "ai-service.llm"]
    assert len(baris) == 3   # percobaan 1, alasan percobaan 2 dimulai, percobaan 2
    assert baris[0].startswith("llm gagal trace=- kategori=server ")
    assert baris[0].endswith(" percobaan=1 model=model-utama")
    assert baris[1].startswith("llm percobaan kedua dimulai trace=- alasan=server detik=")
    assert baris[1].endswith(" percobaan=2 model=model-cadangan")
    assert baris[2].startswith("llm ok trace=- detik=") and baris[2].endswith(" percobaan=2 model=model-cadangan")
    assert all(" detik=" in b for b in baris)
    assert "RAHASIA" not in caplog.text


def test_llmresult_lama_tetap_bisa_dibuat():
    """Pemanggil dan LLM tiruan lama membuat LLMResult(text, category, seconds) tanpa field baru."""
    hasil = LLMResult("teks", "ok", 1.0)
    assert hasil.ok and hasil.percobaan == 1 and hasil.model == ""
    assert hasil.menang == 0 and hasil.alasan == ""
    nonaktif = asyncio.run(LLMClient("", "model-utama").write("aturan", "isi"))
    assert nonaktif.category == "nonaktif" and nonaktif.percobaan == 1
