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
    intent_model_path: str
    intent_threshold: float
    backend_url: str
    service_api_key: str
    use_sample_data: bool
    data_timeout_s: float
    faq_url: str
    rag_enabled: bool
    embedding_model: str
    embedding_dim: int
    rag_min_score: float
    llm_model_cadangan: str = ""
    llm_hedge_s: float = 3.5
    rag_template_min_score: float = 0.75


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
    threshold = float(os.getenv("INTENT_THRESHOLD", "0.6"))
    if not 0 <= threshold <= 1:
        raise RuntimeError('"INTENT_THRESHOLD" harus di antara 0 dan 1')
    rag_min_score = float(os.getenv("RAG_MIN_SCORE", "0.7"))
    if not 0 <= rag_min_score <= 1:
        raise RuntimeError('"RAG_MIN_SCORE" harus di antara 0 dan 1')
    rag_template_min_score = float(os.getenv("RAG_TEMPLATE_MIN_SCORE", "0.75"))
    if not 0 <= rag_template_min_score <= 1:
        raise RuntimeError('"RAG_TEMPLATE_MIN_SCORE" harus di antara 0 dan 1')
    llm_timeout_s = float(os.getenv("LLM_TIMEOUT_SECONDS", "8"))
    llm_hedge_s = float(os.getenv("LLM_HEDGE_SECONDS", "3.5"))
    if not (llm_hedge_s == 0 or 0 < llm_hedge_s < llm_timeout_s):
        raise RuntimeError('"LLM_HEDGE_SECONDS" harus 0 (hedging mati), atau lebih dari 0 dan lebih kecil dari '
                           '"LLM_TIMEOUT_SECONDS"')
    return Settings(
        internal_api_key=key,
        # Bawaan MATI (fail-closed): skenario uji hanya menyala bila sengaja diisi true.
        stub_scenarios=_flag("STUB_SCENARIOS", "false"),
        # Boleh kosong. Layanan tetap jalan, ringkasan dan jawaban chat penjualan memakai template (fallback: true).
        # Berbeda dengan INTERNAL_API_KEY: tanpa LLM layanan masih aman dan berguna, tanpa kunci internal tidak.
        llm_api_key=os.getenv("LLM_API_KEY", "").strip(),
        llm_model=os.getenv("LLM_MODEL", "gemini-3.5-flash-lite").strip(),
        llm_thinking=os.getenv("LLM_THINKING", "minimal").strip(),
        llm_timeout_s=llm_timeout_s,
        # Model untuk percobaan kedua, lihat app/llm_client.py. Boleh kosong: percobaan kedua (hanya untuk error server
        # Gemini 5xx) memakai LLM_MODEL lagi. Bila diisi dan berbeda dari LLM_MODEL, percobaan kedua juga dipakai untuk
        # kuota habis (429, kuota dihitung per model) dan hedging.
        llm_model_cadangan=os.getenv("LLM_MODEL_CADANGAN", "").strip(),
        # Hedging: bila percobaan pertama belum selesai setelah sekian detik, percobaan kedua dikirim bersamaan dan
        # jawaban berhasil yang lebih dulu dipakai. Batas total tetap LLM_TIMEOUT_SECONDS. 0 = mati. Hanya berjalan
        # bila LLM_MODEL_CADANGAN diisi dan berbeda dari LLM_MODEL.
        llm_hedge_s=llm_hedge_s,
        # Lokasi file model hasil training/train_intent.py, relatif terhadap folder ai-service.
        # Kosong atau file belum ada = memakai aturan kata kunci sementara (stub).
        intent_model_path=os.getenv("INTENT_MODEL_PATH", "model/intent_model.joblib").strip(),
        # Di bawah nilai ini, bot bertanya balik alih-alih menebak (usulan DS: 0,6).
        intent_threshold=threshold,
        # Alamat API Express, mis. http://localhost:3000/api/v1. Kosong = data contoh atau data tidak tersedia,
        # tergantung USE_SAMPLE_DATA (lihat app/data_client.py: get_data_source).
        backend_url=os.getenv("BACKEND_URL", "").strip().rstrip("/"),
        # Sama dengan SERVICE_API_KEY di .env backend (header X-Service-Key untuk /export/*).
        service_api_key=os.getenv("SERVICE_API_KEY", "").strip(),
        # Bawaan MATI (fail-closed): tanpa backend, layanan menjawab "data belum bisa diambil" alih-alih
        # menampilkan angka contoh seolah-olah data toko. Isi true hanya di laptop bila backend tidak dijalankan.
        use_sample_data=_flag("USE_SAMPLE_DATA", "false"),
        # Batas TOTAL ambil data dari Express dalam satu permintaan, termasuk percobaan ulang
        # (kontrak: 5 detik, karena Express hanya menunggu 15 detik).
        data_timeout_s=float(os.getenv("DATA_TIMEOUT_SECONDS", "5")),
        # Tautan dokumen FAQ untuk intent tanya_panduan. Boleh kosong.
        faq_url=os.getenv("FAQ_URL", "").strip(),
        # RAG FAQ untuk intent tanya_panduan (app/rag.py). Bawaan MATI: tanya_panduan tetap membalas tautan FAQ
        # sampai sengaja dinyalakan. Saat menyala, pertanyaan tanya_panduan dikirim ke Gemini (pengecualian privasi
        # yang disepakati tim; intent lain tetap tidak mengirim pesan owner).
        rag_enabled=_flag("RAG_ENABLED", "false"),
        # ID model embedding Gemini. Harus sama dengan model yang dipakai training/bangun_index_faq.py.
        embedding_model=os.getenv("EMBEDDING_MODEL", "gemini-embedding-2").strip(),
        # Panjang vektor embedding (model mendukung pemendekan/MRL). Harus sama dengan index.
        embedding_dim=int(os.getenv("EMBEDDING_DIM", "768")),
        # Skor kemiripan minimum (0 sampai 1). Di bawahnya, bot membalas tautan FAQ, bukan jawaban RAG.
        # 0,7 dipilih dari training/hasil_rag.md: semua pertanyaan FAQ uji tetap dijawab.
        rag_min_score=rag_min_score,
        # Bila LLM gagal atau jawabannya ditolak penjaga, isi potongan teratas dikirim apa adanya HANYA bila skornya
        # minimal nilai ini; di bawahnya bot membalas tautan FAQ (fallback true). Potongan yang skornya pas di atas
        # RAG_MIN_SCORE sering hanya mirip topiknya, jadi tanpa LLM yang menyaring, isinya bisa tidak menjawab pertanyaan.
        # Nilai yang dipakai tidak pernah di bawah RAG_MIN_SCORE.
        rag_template_min_score=max(rag_template_min_score, rag_min_score),
    )


settings = load_settings()
