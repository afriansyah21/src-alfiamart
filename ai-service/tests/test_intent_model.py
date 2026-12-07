"""Tes pemuatan model intent dan perilaku /v1/chat saat model dipakai."""
import pytest

import app.main
import app.stub
from app.intent_model import INTENT_KONTRAK, load_classifier
from tests.conftest import KEY

SESSION = "3f6c2a10-8b1e-4c7a-9e52-0d4f1a7b9c11"


class ModelTiruan:
    """Pengganti model asli: selalu menebak intent dan confidence yang sama."""

    def __init__(self, intent, confidence):
        self.hasil = (intent, confidence)

    def predict(self, message):
        return self.hasil


@pytest.fixture
def pasang_model(monkeypatch):
    def _pasang(intent, confidence):
        model = ModelTiruan(intent, confidence)
        monkeypatch.setattr(app.stub, "get_classifier", lambda: model)
        monkeypatch.setattr(app.main, "get_classifier", lambda: model)
        return model
    return _pasang


# ---------- Tanpa scikit-learn ----------

def test_path_kosong_berarti_stub():
    assert load_classifier("") is None


def test_file_tidak_ada_berarti_stub(tmp_path):
    assert load_classifier(str(tmp_path / "tidak-ada.joblib")) is None


def test_health_loaded_bila_model_ada(client, pasang_model):
    pasang_model("tanya_produk", 0.95)
    assert client.get("/health").json()["data"]["model_intent"] == "loaded"


def test_confidence_dari_model_diteruskan(client, pasang_model):
    pasang_model("cek_penjualan", 0.83)
    data = client.post("/v1/chat", json={"message": "omzet kemarin", "session_id": SESSION}, headers=KEY).json()["data"]
    assert data["intent"] == "cek_penjualan"
    assert data["confidence"] == pytest.approx(0.83)


def test_model_ragu_bertanya_balik(client, pasang_model):
    pasang_model("ubah_harga", 0.35)   # di bawah ambang 0.6
    data = client.post("/v1/chat", json={"message": "gula 18rb", "session_id": SESSION}, headers=KEY).json()["data"]
    assert data["action"] is None      # tidak boleh menyiapkan usulan harga saat ragu
    assert "belum yakin" in data["reply"]
    assert data["confidence"] == pytest.approx(0.35)


# ---------- Dengan scikit-learn (dilewati bila belum terpasang) ----------

def _latih_model_kecil(label):
    pytest.importorskip("sklearn")
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import Pipeline

    teks = [f"contoh kalimat {i} untuk {lbl}" for lbl in label for i in range(3)]
    y = [lbl for lbl in label for _ in range(3)]
    return Pipeline([("fitur", TfidfVectorizer()), ("klasifikasi", LogisticRegression(max_iter=500))]).fit(teks, y)


def test_model_asli_dimuat_dan_menebak(tmp_path):
    pipeline = _latih_model_kecil(sorted(INTENT_KONTRAK))
    import joblib  # ikut terpasang bersama scikit-learn
    file = tmp_path / "model.joblib"
    joblib.dump({"pipeline": pipeline, "labels": sorted(INTENT_KONTRAK), "info": {}}, file)

    model = load_classifier(str(file))
    intent, confidence = model.predict("contoh kalimat untuk ubah_harga")
    assert intent in INTENT_KONTRAK
    assert 0 <= confidence <= 1


def test_label_beda_dengan_kontrak_ditolak(tmp_path):
    pipeline = _latih_model_kecil(["tanya_produk", "keluhan"])
    import joblib
    file = tmp_path / "model.joblib"
    joblib.dump({"pipeline": pipeline, "labels": [], "info": {}}, file)
    with pytest.raises(RuntimeError, match="tidak sama dengan kontrak"):
        load_classifier(str(file))
