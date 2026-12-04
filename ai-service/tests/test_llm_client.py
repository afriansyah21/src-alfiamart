"""LLMClient diuji dengan client Gemini tiruan. Tidak ada panggilan ke Gemini asli."""
import asyncio

from google.genai import errors

from app.llm_client import LLMClient, classify_error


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


def _err(code, status):
    cls = errors.ClientError if code < 500 else errors.ServerError
    return cls(code, {"error": {"code": code, "message": "simulasi", "status": status}})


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
