import json
import os

# Diisi sebelum app diimpor, karena config.py membaca .env saat start.
# load_dotenv() tidak menimpa variabel yang sudah ada, jadi nilai di bawah ini menang atas .env di laptop.
os.environ.setdefault("INTERNAL_API_KEY", "kunci-tes")
os.environ["STUB_SCENARIOS"] = "true"
# Tes TIDAK BOLEH memanggil Gemini asli (kuota harian bisa habis hanya karena testing).
os.environ["LLM_API_KEY"] = ""
# Tes kontrak memakai aturan kata kunci (stub), supaya hasilnya sama walaupun di laptop sudah ada file model.
# Model asli diuji terpisah di test_intent_model.py.
os.environ["INTENT_MODEL_PATH"] = ""
# Tes memakai data contoh (app/data_client.py: SampleData), tidak pernah memanggil backend asli.
os.environ["BACKEND_URL"] = ""

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.llm_client import LLMResult, get_llm  # noqa: E402
from app.main import app  # noqa: E402

KEY = {"X-Internal-Key": os.environ["INTERNAL_API_KEY"]}


def _ratakan(nilai) -> list[str]:
    if isinstance(nilai, dict):
        return [x for v in nilai.values() for x in _ratakan(v)]
    if isinstance(nilai, list):
        return [x for v in nilai for x in _ratakan(v)]
    return [str(nilai)]


class EchoLLM:
    """LLM tiruan: menyalin semua nilai DATA menjadi kalimat. Selalu lolos penjaga, tanpa memanggil Gemini."""

    enabled = True

    def __init__(self):
        self.calls = 0

    async def write(self, system_instruction, content, **kwargs):
        self.calls += 1
        data = json.loads(content.split("DATA:\n", 1)[1].split("\n\n", 1)[0])
        return LLMResult(". ".join(_ratakan(data)) + ".", "ok", 0.0)


class FixedLLM:
    """LLM tiruan dengan hasil tetap, untuk menguji jawaban yang gagal atau melanggar aturan."""

    enabled = True

    def __init__(self, result: LLMResult):
        self.result = result
        self.calls = 0

    async def write(self, system_instruction, content, **kwargs):
        self.calls += 1
        return self.result


app.dependency_overrides[get_llm] = EchoLLM


@pytest.fixture
def client():
    # raise_server_exceptions=False: bug disimulasikan menjadi respons 500, bukan menghentikan tes
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def pasang_llm():
    """Ganti LLM tiruan untuk satu tes, lalu kembalikan ke EchoLLM."""
    def _pasang(fake):
        app.dependency_overrides[get_llm] = lambda: fake
        return fake
    yield _pasang
    app.dependency_overrides[get_llm] = EchoLLM
