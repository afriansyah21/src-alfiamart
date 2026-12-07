"""Memuat model intent hasil training (training/train_intent.py) dan memakainya untuk menebak intent.

Alur:
1. Saat layanan menyala, get_classifier() mencoba memuat file model (INTENT_MODEL_PATH di .env).
2. Bila file ada, semua pesan ditebak oleh model. /health menampilkan model_intent: "loaded".
3. Bila file tidak ada, layanan tetap jalan memakai aturan kata kunci sementara (stub_classify di stub.py),
   dan /health menampilkan model_intent: "stub". Jadi Express tidak rusak walaupun model belum dilatih.

File model berisi satu dict:
    {"pipeline": <Pipeline scikit-learn>, "labels": [...], "info": {...metrik dan tanggal training...}}
"""
import logging
from functools import lru_cache
from pathlib import Path
from typing import get_args

from .config import settings
from .schemas import Intent

logger = logging.getLogger("ai-service")

AI_SERVICE_DIR = Path(__file__).resolve().parents[1]
INTENT_KONTRAK = set(get_args(Intent))  # 6 label intent di app/schemas.py


class IntentClassifier:
    def __init__(self, pipeline, info: dict):
        self.pipeline = pipeline
        self.info = info

    def predict(self, message: str) -> tuple[Intent, float]:
        """Mengembalikan (intent, confidence). Confidence = probabilitas tertinggi dari model, 0 sampai 1."""
        proba = self.pipeline.predict_proba([message])[0]
        terbaik = int(proba.argmax())
        return str(self.pipeline.classes_[terbaik]), float(proba[terbaik])


def load_classifier(path: str) -> IntentClassifier | None:
    """Muat model dari file. None bila path kosong atau file belum ada (layanan memakai stub).

    Sengaja GAGAL (RuntimeError) bila file ada tetapi isinya tidak cocok dengan kontrak, karena model
    yang labelnya beda dengan schemas.py akan membuat setiap respons /v1/chat ditolak.
    """
    if not path:
        return None
    file = Path(path)
    if not file.is_absolute():
        file = AI_SERVICE_DIR / file   # relatif terhadap folder ai-service, bukan folder tempat perintah dijalankan
    if not file.exists():
        logger.warning("File model intent tidak ditemukan di %s: memakai aturan kata kunci (stub)", file)
        return None

    try:
        import joblib  # ikut terpasang bersama scikit-learn
    except ImportError as e:
        raise RuntimeError("File model ada, tetapi scikit-learn belum terpasang (pip install -r requirements.txt)") from e

    paket = joblib.load(file)
    pipeline, info = paket["pipeline"], paket.get("info", {})
    label_model = {str(c) for c in pipeline.classes_}
    if label_model != INTENT_KONTRAK:
        raise RuntimeError(
            f"Label model intent tidak sama dengan kontrak di app/schemas.py. "
            f"Hanya di model: {sorted(label_model - INTENT_KONTRAK)}, hanya di kontrak: {sorted(INTENT_KONTRAK - label_model)}"
        )
    logger.info("Model intent dimuat: %s (%s, dilatih %s)", file.name, info.get("model", "?"), info.get("dilatih", "?"))
    return IntentClassifier(pipeline, info)


@lru_cache
def get_classifier() -> IntentClassifier | None:
    """Model dimuat sekali saja, lalu dipakai ulang untuk semua request."""
    return load_classifier(settings.intent_model_path)
