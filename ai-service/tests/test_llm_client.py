"""LLMClient diuji dengan client Gemini tiruan. Tidak ada panggilan ke Gemini asli."""
import asyncio
import logging

import pytest
from google.genai import errors

from app import request_context
from app.llm_client import PEMANASAN_BATAS_S, LLMClient, classify_error, pemanasan


class _Resp:
    def __init__(self, text):
        self.text = text
        self.usage_metadata = None


class _FakeGenai:
    """Meniru bentuk client.aio.models.generate_content milik SDK."""

    def __init__(self, behavior):
        self.calls = []
        self.closed = False
        fake = self

        class _Models:
            async def generate_content(self, **kwargs):
                fake.calls.append(kwargs)
                return await behavior()

        class _Aio:
            models = _Models()

            async def aclose(self):
                fake.closed = True

        self.aio = _Aio()


def _llm(behavior, **kwargs):
    fake = _FakeGenai(behavior)
    return LLMClient("", "model-tes", client=fake, **kwargs), fake


def _err(code, status, message="simulasi"):
    cls = errors.ClientError if code < 500 else errors.ServerError
    return cls(code, {"error": {"code": code, "message": message, "status": status}})


def test_berhasil_mengembalikan_teks():
    async def ok():
        return _Resp("  Omzet kemarin Rp3.100.000.  ")
    llm, fake = _llm(ok, thinking="minimal")
    res = asyncio.run(llm.write("aturan", "isi"))
    assert res.ok and res.category == "ok" and res.text == "Omzet kemarin Rp3.100.000."
    config = fake.calls[0]["config"]
    assert config.system_instruction == "aturan" and config.temperature == 0.3
    assert config.thinking_config.thinking_level.value == "MINIMAL"


def test_lebih_dari_batas_waktu_dipotong_kode_kita():
    async def lambat():
        await asyncio.sleep(1)
        return _Resp("terlambat")
    llm, _ = _llm(lambat, timeout_s=0.05)
    res = asyncio.run(llm.write("aturan", "isi"))
    assert res.category == "lambat" and res.text is None and res.seconds < 0.5


def test_kuota_habis_tidak_melempar_error():
    async def kuota():
        raise _err(429, "RESOURCE_EXHAUSTED")
    llm, fake = _llm(kuota)
    res = asyncio.run(llm.write("aturan", "isi"))
    assert res.category == "kuota" and res.text is None
    assert len(fake.calls) == 1  # tidak ada percobaan ulang


def test_jawaban_kosong_dianggap_gagal():
    async def kosong():
        return _Resp(None)
    llm, _ = _llm(kosong)
    assert asyncio.run(llm.write("aturan", "isi")).category == "kosong"


def test_tanpa_kunci_llm_nonaktif():
    llm = LLMClient("", "model-tes")
    assert llm.enabled is False
    assert asyncio.run(llm.write("aturan", "isi")).category == "nonaktif"


def test_tutup_koneksi():
    async def ok():
        return _Resp("x")
    llm, fake = _llm(ok)
    asyncio.run(llm.aclose())
    assert fake.closed is True


def test_klasifikasi_error():
    assert classify_error(_err(429, "RESOURCE_EXHAUSTED")) == "kuota"
    assert classify_error(_err(404, "NOT_FOUND")) == "konfigurasi"
    assert classify_error(_err(400, "INVALID_ARGUMENT")) == "konfigurasi"
    assert classify_error(_err(503, "UNAVAILABLE")) == "server"
    assert classify_error(TimeoutError()) == "lambat"
    assert classify_error(ConnectionError()) == "jaringan"


# ---------- Pesan error konfigurasi di log (G.1) ----------

KUNCI_SALAH = "API key not valid. Please pass a valid API key."


def _semua_baris_gagal(caplog, error) -> list[str]:
    async def gagal():
        raise error
    llm, _ = _llm(gagal)
    asyncio.run(llm.write("aturan", "isi", trace="ringkasan-sales-kemarin"))
    return [r.getMessage() for r in caplog.records if r.getMessage().startswith("llm gagal")]


def _baris_gagal(caplog, error) -> str:
    [baris] = _semua_baris_gagal(caplog, error)   # untuk error yang tidak diulang: tepat satu baris
    return baris


def test_kesalahan_konfigurasi_mencatat_pesan_google(caplog):
    baris = _baris_gagal(caplog, _err(400, "INVALID_ARGUMENT", KUNCI_SALAH))
    assert "kategori=konfigurasi" in baris and "kode=400" in baris
    assert baris.endswith(f" pesan={KUNCI_SALAH}")


@pytest.mark.parametrize("code, status", [(401, "UNAUTHENTICATED"), (403, "PERMISSION_DENIED"), (404, "NOT_FOUND")])
def test_kode_konfigurasi_lain_juga_mencatat_pesan(caplog, code, status):
    assert _baris_gagal(caplog, _err(code, status, f"pesan {code}")).endswith(f" pesan=pesan {code}")


@pytest.mark.parametrize("code, status, jumlah_baris", [
    (429, "RESOURCE_EXHAUSTED", 1),   # kuota tidak diulang
    (500, "INTERNAL", 2),             # error server diulang sekali: satu baris per percobaan
    (503, "UNAVAILABLE", 2),
])
def test_kuota_dan_server_tidak_mencatat_pesan_google(caplog, code, status, jumlah_baris):
    semua = _semua_baris_gagal(caplog, _err(code, status, "PESAN-GOOGLE-RAHASIA"))
    assert len(semua) == jumlah_baris
    assert all("pesan=" not in baris for baris in semua)
    assert "PESAN-GOOGLE-RAHASIA" not in caplog.text


def test_pesan_google_dipotong_200_karakter_dan_satu_baris(caplog):
    panjang = "kunci\nsalah " + "x" * 300
    baris = _baris_gagal(caplog, _err(400, "INVALID_ARGUMENT", panjang))
    pesan = baris.split(" pesan=", 1)[1]
    assert len(pesan) == 200 and pesan.startswith("kunci salah xxx") and "\n" not in baris


def test_pesan_google_kosong_ditulis_strip(caplog):
    assert _baris_gagal(caplog, _err(400, "INVALID_ARGUMENT", "")).endswith(" pesan=-")


# ---------- Batas waktu opsional (G.3) ----------

def test_batas_waktu_per_panggilan_mengganti_bawaan():
    async def agak_lambat():
        await asyncio.sleep(0.2)
        return _Resp("ok")
    llm, _ = _llm(agak_lambat, timeout_s=0.05)
    assert asyncio.run(llm.write("aturan", "isi")).category == "lambat"            # bawaan 0,05 detik
    assert asyncio.run(llm.write("aturan", "isi", timeout_s=2)).category == "ok"   # khusus panggilan ini


def test_pemanasan_memakai_batas_sendiri_bukan_batas_permintaan(caplog):
    """Batas permintaan 0,05 detik, Gemini butuh 0,2 detik: pemanasan tetap berhasil karena batasnya 20 detik."""
    caplog.set_level(logging.INFO)

    async def agak_lambat():
        await asyncio.sleep(0.2)
        return _Resp("ok")
    llm, fake = _llm(agak_lambat, timeout_s=0.05)
    asyncio.run(pemanasan(llm))
    assert PEMANASAN_BATAS_S == 20
    assert len(fake.calls) == 1 and fake.calls[0]["config"].max_output_tokens == 64
    baris = [r.getMessage() for r in caplog.records if "pemanasan" in r.getMessage()]
    assert len(baris) == 2 and baris[0].startswith("llm ok trace=pemanasan ")
    assert baris[1].startswith("llm pemanasan ok detik=")


@pytest.mark.parametrize("error, kategori", [
    (_err(400, "INVALID_ARGUMENT", KUNCI_SALAH), "konfigurasi"),
    (_err(429, "RESOURCE_EXHAUSTED"), "kuota"),
    (_err(503, "UNAVAILABLE"), "server"),
    (ConnectionError(), "jaringan"),
])
def test_pemanasan_gagal_dicatat_satu_baris_tanpa_isi(caplog, error, kategori):
    async def gagal():
        raise error
    llm, _ = _llm(gagal)
    asyncio.run(pemanasan(llm))
    [hasil] = [r.getMessage() for r in caplog.records if r.getMessage().startswith("llm pemanasan")]
    assert hasil.startswith(f"llm pemanasan gagal kategori={kategori} detik=")


def test_pemanasan_jawaban_kosong_dicatat_ok_dengan_penanda(caplog):
    """Gemini menjawab sukses tanpa teks: koneksi sudah hangat, jadi pemanasan tetap ok (dengan penanda)."""
    caplog.set_level(logging.INFO)

    async def kosong():
        return _Resp(None)
    llm, fake = _llm(kosong)
    asyncio.run(pemanasan(llm))
    assert len(fake.calls) == 1
    [hasil] = [r for r in caplog.records if r.getMessage().startswith("llm pemanasan")]
    assert hasil.levelno == logging.INFO
    assert hasil.getMessage().startswith("llm pemanasan ok detik=") and hasil.getMessage().endswith(" jawaban=kosong")
    assert not [r for r in caplog.records if "pemanasan gagal" in r.getMessage()]


def test_pemanasan_jawaban_kosong_tidak_mengubah_write_biasa():
    """Untuk permintaan biasa, jawaban kosong tetap gagal (kategori kosong, text None), jadi pemanggil memakai template."""
    async def kosong():
        return _Resp(None)
    llm, _ = _llm(kosong)
    hasil = asyncio.run(llm.write("aturan", "isi"))
    assert hasil.ok is False and hasil.category == "kosong" and hasil.text is None


# ---------- Trace tidak tercatat dua kali (G.4) ----------

FORMAT_LOG = "%(levelname)s %(name)s trace=%(trace)s %(message)s"   # sama dengan app/main.py


def _baris_terformat(caplog) -> list[str]:
    fmt = logging.Formatter(FORMAT_LOG)
    return [fmt.format(r) for r in caplog.records if r.name == "ai-service.llm"]


@pytest.mark.parametrize("hasil", ["ok", "kosong", "gagal"])
def test_di_dalam_permintaan_trace_hanya_dari_format_log(caplog, hasil):
    caplog.set_level(logging.INFO)

    async def gemini():
        if hasil == "gagal":
            raise _err(503, "UNAVAILABLE")
        return _Resp("Omzet Rp120.000." if hasil == "ok" else None)
    llm, _ = _llm(gemini)

    async def dalam_permintaan():
        request_context.trace.set("ringkasan-sales-kemarin")
        await llm.write("aturan", "isi", trace="ringkasan-sales-kemarin")

    asyncio.run(dalam_permintaan())
    semua = _baris_terformat(caplog)
    # 503 diulang sekali: satu baris per percobaan, ditambah satu baris alasan percobaan kedua dimulai.
    assert len(semua) == (3 if hasil == "gagal" else 1)
    for baris in semua:
        assert baris.count("trace=") == 1 and "trace=ringkasan-sales-kemarin llm " in baris


def test_di_luar_permintaan_trace_ditulis_di_isi_pesan(caplog):
    caplog.set_level(logging.INFO)

    async def ok():
        return _Resp("ok")
    llm, _ = _llm(ok)
    asyncio.run(llm.write("aturan", "isi", trace="pemanasan"))
    [record] = [r for r in caplog.records if r.name == "ai-service.llm"]
    assert record.trace == "-"
    assert record.getMessage().count("trace=") == 1 and record.getMessage().startswith("llm ok trace=pemanasan ")
