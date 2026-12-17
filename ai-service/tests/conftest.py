import json
import os

# Diisi sebelum app diimpor, karena config.py membaca .env saat start.
# load_dotenv() tidak menimpa variabel yang sudah ada, jadi nilai di bawah ini menang atas .env di laptop.
# SEMUA variabel yang dibaca app/config.py diisi di sini (bukan setdefault), supaya isi .env lokal tidak pernah
# ikut terbaca. Variabel baru di config.py wajib ditambahkan juga di sini.
os.environ["INTERNAL_API_KEY"] = "kunci-tes"
os.environ["STUB_SCENARIOS"] = "true"
# Tes TIDAK BOLEH memanggil Gemini asli (kuota harian bisa habis hanya karena testing).
os.environ["LLM_API_KEY"] = ""
os.environ["LLM_MODEL"] = "gemini-3.5-flash-lite"
os.environ["LLM_THINKING"] = "minimal"
os.environ["LLM_TIMEOUT_SECONDS"] = "8"
os.environ["LLM_MODEL_CADANGAN"] = ""
os.environ["LLM_HEDGE_SECONDS"] = "3.5"
# Tes kontrak memakai aturan kata kunci (stub), supaya hasilnya sama walaupun di laptop sudah ada file model.
# Model asli diuji terpisah di test_intent_model.py.
os.environ["INTENT_MODEL_PATH"] = ""
os.environ["INTENT_THRESHOLD"] = "0.6"
# Tes memakai data contoh (app/data_client.py: SampleData), tidak pernah memanggil backend asli.
os.environ["BACKEND_URL"] = ""
os.environ["SERVICE_API_KEY"] = ""
os.environ["USE_SAMPLE_DATA"] = "true"
os.environ["DATA_TIMEOUT_SECONDS"] = "5"
os.environ["FAQ_URL"] = ""
# RAG FAQ mati di tes umum; perilakunya diuji terpisah di test_rag.py dengan embedding dan LLM tiruan.
os.environ["RAG_ENABLED"] = "false"
os.environ["EMBEDDING_MODEL"] = "gemini-embedding-2"
os.environ["EMBEDDING_DIM"] = "768"
os.environ["RAG_MIN_SCORE"] = "0.6"
os.environ["RAG_TEMPLATE_MIN_SCORE"] = "0.75"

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
