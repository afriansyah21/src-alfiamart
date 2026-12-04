"""Pengaturan layanan AI, dibaca dari environment variable (file .env saat pengembangan)."""
import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()

# Nilai contoh di .env.example. Repo kita publik, jadi nilai ini diketahui siapa saja dan tidak boleh dipakai.
PLACEHOLDER_KEY = "ganti-dengan-string-acak-panjang"


def _flag(name: str, default: str) -> bool:
    return os.getenv(name, default).strip().lower() in ("1", "true", "yes")


@dataclass(frozen=True)
class Settings:
    internal_api_key: str
    stub_scenarios: bool
    llm_api_key: str
    llm_model: str
    llm_thinking: str
    llm_timeout_s: float


def load_settings() -> Settings:
    key = os.getenv("INTERNAL_API_KEY", "").strip()
    if not key:
        # Sengaja gagal saat start, seperti config.js di Express: lebih baik ketahuan sekarang
        # daripada layanan jalan tanpa kunci.
        raise RuntimeError('Variabel lingkungan "INTERNAL_API_KEY" belum diisi (lihat .env.example)')
    if key == PLACEHOLDER_KEY:
        raise RuntimeError(
            '"INTERNAL_API_KEY" masih berisi teks contoh dari .env.example. Buat nilai acak dengan: '
            'python -c "import secrets; print(secrets.token_urlsafe(32))"'
        )
    return Settings(
        internal_api_key=key,
        # Bawaan MATI (fail-closed): skenario uji hanya menyala bila sengaja diisi true.
        stub_scenarios=_flag("STUB_SCENARIOS", "false"),
        # Boleh kosong. Layanan tetap jalan, ringkasan memakai template (fallback: true).
        # Berbeda dengan INTERNAL_API_KEY: tanpa LLM layanan masih aman dan berguna, tanpa kunci internal tidak.
        llm_api_key=os.getenv("LLM_API_KEY", "").strip(),
        llm_model=os.getenv("LLM_MODEL", "gemini-3.5-flash-lite").strip(),
        llm_thinking=os.getenv("LLM_THINKING", "minimal").strip(),
        llm_timeout_s=float(os.getenv("LLM_TIMEOUT_SECONDS", "8")),
    )


settings = load_settings()
