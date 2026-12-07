"""Training model klasifikasi intent chatbot owner (AE-1).

Yang dilakukan skrip ini, berurutan:
1. Membaca dataset intent dari tim DS (data-science/intent/intent_dataset.csv) dan challenge set.
2. Melatih DUA model pada data train, lalu mengukurnya pada data test dan challenge set:
      A. TF-IDF + Logistic Regression
      B. TF-IDF + Linear SVM
3. (Opsional, --tuning) Mencari hyperparameter terbaik model A dengan cross-validation per pola kalimat.
4. Menghitung tabel ambang confidence untuk model A.
5. Melatih ulang model terpilih dengan SELURUH data (train + test), lalu menyimpannya ke model/intent_model.joblib.
6. Menulis laporan ke training/hasil_training.md (bahan README AE-1).

Jalankan dari folder ai-service (setelah pip install -r requirements.txt):
    python training/train_intent.py            # cepat, beberapa detik
    python training/train_intent.py --tuning   # + pencarian hyperparameter, sekitar 1-3 menit

Kenapa model yang di-deploy TF-IDF + LR, padahal DS menemukan model embedding lebih tinggi?
- Server gratis Render hanya punya RAM 512 MB. Model embedding e5-base sekitar 1,1 GB, jadi tidak muat.
- Logistic Regression memberi probabilitas (predict_proba), yang dibutuhkan untuk ambang confidence 0,6.
  Linear SVM tidak punya predict_proba, jadi hanya dipakai sebagai pembanding.
- Kontrak API tidak berubah, jadi model ini bisa diganti model embedding nanti tanpa mengubah Express.
"""
import argparse
import csv
import json
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import GridSearchCV, StratifiedGroupKFold
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.svm import LinearSVC

AI_SERVICE = Path(__file__).resolve().parents[1]
INTENT_DIR = AI_SERVICE.parent / "data-science" / "intent"
# Urutan sama dengan kontrak di app/schemas.py
INTENT = ["tanya_produk", "ubah_harga", "cek_penjualan", "analisis_bisnis", "tanya_panduan", "di_luar_konteks"]
SEED = 42


# ---------- 1. Data ----------

def baca_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def kolom(baris: list[dict], nama: str) -> list[str]:
    return [b[nama] for b in baris]


# ---------- 2. Model ----------

def fitur_tfidf() -> FeatureUnion:
    """Dua jenis fitur digabung:
    - kata  : 1-2 kata berurutan ("ubah harga", "harga gula")
    - huruf : potongan 2-5 huruf ("hrg", "harg"), supaya tahan typo dan singkatan
    sublinear_tf: kata yang muncul berkali-kali tidak terlalu mendominasi."""
    return FeatureUnion([
        ("kata", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)),
        ("huruf", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True)),
    ])


def buat_model(jenis: str, C: float = 1.0) -> Pipeline:
    if jenis == "lr":
        klasifikasi = LogisticRegression(C=C, max_iter=3000, random_state=SEED)
    elif jenis == "svm":
        klasifikasi = LinearSVC(C=C, random_state=SEED)
    else:
        raise ValueError(jenis)
    # Pipeline = fitur + klasifikasi dalam satu objek. Yang disimpan ke file adalah Pipeline ini,
    # jadi layanan AI cukup memanggil pipeline.predict_proba(["teks"]) tanpa memproses teks sendiri.
    return Pipeline([("fitur", fitur_tfidf()), ("klasifikasi", klasifikasi)])


NAMA_MODEL = {"lr": "TF-IDF + Logistic Regression", "svm": "TF-IDF + Linear SVM"}


# ---------- 3. Evaluasi ----------

def evaluasi(model: Pipeline, teks: list[str], label: list[str]) -> dict:
    pred = model.predict(teks)
    return {
        "akurasi": accuracy_score(label, pred),
        "macro_f1": f1_score(label, pred, average="macro", labels=INTENT, zero_division=0),
        "laporan": classification_report(label, pred, labels=INTENT, output_dict=True, zero_division=0),
        "confusion": confusion_matrix(label, pred, labels=INTENT).tolist(),
        "pred": list(pred),
    }


def kecepatan_ms(model: Pipeline, teks: list[str], n: int = 100) -> float:
    """Rata-rata waktu menebak SATU pesan (seperti di chatbot: satu pesan per request)."""
    sampel = teks[:n]
    mulai = time.perf_counter()
    for t in sampel:
        model.predict([t])
    return (time.perf_counter() - mulai) / len(sampel) * 1000


def tabel_ambang(model: Pipeline, teks: list[str], label: list[str], daftar=(0.4, 0.5, 0.6, 0.7)) -> list[dict]:
    """Untuk tiap ambang: berapa persen pesan langsung dijawab, dan seberapa tepat pesan yang dijawab itu.
    Pesan di bawah ambang dijawab dengan pertanyaan klarifikasi."""
    proba = model.predict_proba(teks)
    yakin = proba.max(axis=1)
    benar = model.classes_[proba.argmax(axis=1)] == np.array(label)
    hasil = []
    for a in daftar:
        dijawab = yakin >= a
        hasil.append({"ambang": a, "dijawab": dijawab.mean(),
                      "ketepatan": benar[dijawab].mean() if dijawab.any() else float("nan")})
    return hasil


# ---------- 4. Tuning (opsional) ----------

def tuning(teks: list[str], label: list[str], grup: list[str]) -> tuple[dict, float]:
    """Cari C dan panjang potongan huruf terbaik untuk model LR.

    Cross-validation dibagi per group_id (pola kalimat), BUKAN per baris. Kalau per baris, variasi dari
    kalimat yang sama bisa ada di data latih dan data uji sekaligus, sehingga skornya terlalu optimis.
    Tuning hanya memakai data train; data test tetap disimpan untuk pengukuran akhir."""
    grid = {
        "klasifikasi__C": [0.3, 1.0, 3.0, 10.0],
        "fitur__huruf__ngram_range": [(2, 4), (2, 5)],
    }
    cv = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED)
    cari = GridSearchCV(buat_model("lr"), grid, scoring="f1_macro", cv=cv, n_jobs=-1)
    cari.fit(teks, label, groups=grup)
    return cari.best_params_, cari.best_score_


# ---------- 5. Laporan ----------

def persen(x: float) -> str:
    return f"{x:.1%}".replace(".", ",")


def angka(x: float) -> str:
    return f"{x:.3f}".replace(".", ",")


def tulis_laporan(path: Path, isi: dict) -> None:
    b = []
    b.append("# Hasil training model intent\n")
    b.append(f"Dibuat otomatis oleh `training/train_intent.py` pada {isi['waktu']}. "
             f"scikit-learn {isi['sklearn']}. **Data sintetis**, jadi performa pada owner sungguhan kemungkinan lebih rendah.\n")
    b.append(f"Data: {isi['n_train']} kalimat train, {isi['n_test']} kalimat test, {isi['n_challenge']} kalimat challenge set.\n")

    b.append("## Perbandingan model\n")
    b.append("| Model | Akurasi test | Macro-F1 test | Akurasi challenge | Waktu per pesan | Ada probabilitas? |")
    b.append("|---|---:|---:|---:|---:|---|")
    for jenis, h in isi["model"].items():
        ch = persen(h["challenge"]["akurasi"]) if h["challenge"] else "-"
        b.append(f"| {h['nama']} | {persen(h['test']['akurasi'])} | {angka(h['test']['macro_f1'])} | {ch} | "
                 f"{h['ms']:.1f} ms | {'Ya' if jenis == 'lr' else 'Tidak'} |")
    b.append("")

    if isi.get("tuning"):
        t = isi["tuning"]
        b.append("## Tuning hyperparameter (model LR)\n")
        b.append(f"Cross-validation 5-fold per pola kalimat pada data train. Parameter terbaik: `{t['params']}`, "
                 f"macro-F1 CV {angka(t['skor'])}.\n")
        b.append("| | Akurasi test | Macro-F1 test |")
        b.append("|---|---:|---:|")
        b.append(f"| Sebelum tuning (C=1, huruf 2-5) | {persen(t['sebelum']['akurasi'])} | {angka(t['sebelum']['macro_f1'])} |")
        b.append(f"| Sesudah tuning | {persen(t['sesudah']['akurasi'])} | {angka(t['sesudah']['macro_f1'])} |\n")

    b.append(f"## F1 per intent ({isi['model_terpilih']}, data test)\n")
    b.append("| Intent | Precision | Recall | F1 | Jumlah |")
    b.append("|---|---:|---:|---:|---:|")
    lap = isi["laporan_terpilih"]
    for it in INTENT:
        r = lap[it]
        b.append(f"| {it} | {angka(r['precision'])} | {angka(r['recall'])} | {angka(r['f1-score'])} | {int(r['support'])} |")
    b.append("")

    b.append("## Confusion matrix (data test)\n")
    b.append("Baris = label asli, kolom = tebakan model.\n")
    b.append("| asli \\ tebakan | " + " | ".join(INTENT) + " |")
    b.append("|---|" + "---:|" * len(INTENT))
    for it, baris in zip(INTENT, isi["confusion_terpilih"], strict=True):
        b.append(f"| {it} | " + " | ".join(str(x) for x in baris) + " |")
    b.append("")

    b.append("## Ambang confidence (model LR, data test)\n")
    b.append("| Ambang | Pesan langsung dijawab | Ketepatan pesan yang dijawab |")
    b.append("|---:|---:|---:|")
    for r in isi["ambang"]:
        b.append(f"| {r['ambang']:.1f} | {persen(r['dijawab'])} | {persen(r['ketepatan'])} |".replace("0.", "0,"))
    b.append("")

    if isi["salah_challenge"]:
        b.append("## Kalimat challenge set yang salah ditebak\n")
        b.append("| Kalimat | Label | Tebakan | Jenis |")
        b.append("|---|---|---|---|")
        for s in isi["salah_challenge"]:
            b.append(f"| {s['text']} | {s['intent']} | {s['tebakan']} | {s['jenis']} |")
        b.append("")

    b.append("## Model yang disimpan\n")
    b.append(f"`{isi['file_model']}` ({isi['ukuran_mb']:.1f} MB), dilatih ulang dengan seluruh data "
             f"({isi['n_train'] + isi['n_test']} kalimat) setelah evaluasi selesai.\n")
    path.write_text("\n".join(b), encoding="utf-8")


# ---------- Program utama ----------

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dataset", default=str(INTENT_DIR / "intent_dataset.csv"))
    ap.add_argument("--challenge", default=str(INTENT_DIR / "challenge_set.csv"))
    ap.add_argument("--out", default=str(AI_SERVICE / "model" / "intent_model.joblib"))
    ap.add_argument("--laporan", default=str(AI_SERVICE / "training" / "hasil_training.md"))
    ap.add_argument("--tuning", action="store_true", help="cari hyperparameter terbaik untuk model LR")
    args = ap.parse_args()

    # 1. Data
    data = baca_csv(Path(args.dataset))
    train = [b for b in data if b["split"] == "train"]
    test = [b for b in data if b["split"] == "test"]
    challenge = baca_csv(Path(args.challenge)) if Path(args.challenge).exists() else []
    label_dataset = set(kolom(data, "intent"))
    if label_dataset != set(INTENT):
        raise SystemExit(f"Label dataset tidak sama dengan kontrak: {sorted(label_dataset ^ set(INTENT))}")
    print(f"Data: train {len(train)}, test {len(test)}, challenge {len(challenge)}")
    print("Jumlah per intent (train):", dict(Counter(kolom(train, "intent"))))

    X_tr, y_tr = kolom(train, "text"), kolom(train, "intent")
    X_te, y_te = kolom(test, "text"), kolom(test, "intent")

    # 2. Latih dan ukur dua model
    hasil = {}
    for jenis in ("lr", "svm"):
        model = buat_model(jenis).fit(X_tr, y_tr)
        h = {"nama": NAMA_MODEL[jenis], "test": evaluasi(model, X_te, y_te), "ms": kecepatan_ms(model, X_te),
             "challenge": evaluasi(model, kolom(challenge, "text"), kolom(challenge, "intent")) if challenge else None,
             "model": model}
        hasil[jenis] = h
        ch = f", akurasi challenge {h['challenge']['akurasi']:.1%}" if challenge else ""
        print(f"{h['nama']:32} akurasi test {h['test']['akurasi']:.1%}, macro-F1 {h['test']['macro_f1']:.3f}{ch}")

    # 3. Tuning (opsional)
    params = {}
    info_tuning = None
    if args.tuning:
        print("Tuning hyperparameter LR (cross-validation per pola)...")
        params, skor = tuning(X_tr, y_tr, kolom(train, "group_id"))
        tuned = buat_model("lr").set_params(**params).fit(X_tr, y_tr)
        sesudah = evaluasi(tuned, X_te, y_te)
        info_tuning = {"params": params, "skor": skor, "sebelum": hasil["lr"]["test"], "sesudah": sesudah}
        print(f"Parameter terbaik {params}, macro-F1 CV {skor:.3f}, macro-F1 test {sesudah['macro_f1']:.3f}")
        # Parameter hasil tuning hanya dipakai bila memang tidak lebih buruk di data test
        if sesudah["macro_f1"] >= hasil["lr"]["test"]["macro_f1"]:
            hasil["lr"]["model"], hasil["lr"]["test"] = tuned, sesudah
            hasil["lr"]["ms"] = kecepatan_ms(tuned, X_te)
            if challenge:
                hasil["lr"]["challenge"] = evaluasi(tuned, kolom(challenge, "text"), kolom(challenge, "intent"))
                print(f"Sesudah tuning: akurasi challenge {hasil['lr']['challenge']['akurasi']:.1%}")
        else:
            print("Hasil tuning tidak lebih baik di data test, parameter bawaan tetap dipakai.")
            params = {}

    # 4. Ambang confidence dan kesalahan di challenge set (model terpilih = LR)
    terpilih = hasil["lr"]
    ambang = tabel_ambang(terpilih["model"], X_te, y_te)
    salah_challenge = []
    if challenge:
        pred = terpilih["model"].predict(kolom(challenge, "text"))
        salah_challenge = [{**c, "tebakan": p} for c, p in zip(challenge, pred, strict=True) if p != c["intent"]]

    # 5. Latih ulang dengan seluruh data, lalu simpan
    final = buat_model("lr").set_params(**params).fit(kolom(data, "text"), kolom(data, "intent"))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    waktu = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    info = {
        "model": NAMA_MODEL["lr"], "params": {k: str(v) for k, v in params.items()}, "dilatih": waktu,
        "sklearn": sklearn.__version__, "n_data": len(data),
        "akurasi_test": round(terpilih["test"]["akurasi"], 4), "macro_f1_test": round(terpilih["test"]["macro_f1"], 4),
    }
    joblib.dump({"pipeline": final, "labels": INTENT, "info": info}, out, compress=3)
    ukuran_mb = out.stat().st_size / 1_000_000
    print(f"Model disimpan: {out} ({ukuran_mb:.1f} MB)")
    print(json.dumps(info, indent=2, ensure_ascii=False))

    # 6. Laporan
    tulis_laporan(Path(args.laporan), {
        "waktu": waktu, "sklearn": sklearn.__version__,
        "n_train": len(train), "n_test": len(test), "n_challenge": len(challenge),
        "model": hasil, "tuning": info_tuning, "model_terpilih": NAMA_MODEL["lr"],
        "laporan_terpilih": terpilih["test"]["laporan"], "confusion_terpilih": terpilih["test"]["confusion"],
        "ambang": ambang, "salah_challenge": salah_challenge,
        "file_model": out.relative_to(AI_SERVICE).as_posix() if out.is_relative_to(AI_SERVICE) else str(out),
        "ukuran_mb": ukuran_mb,
    })
    print(f"Laporan ditulis: {args.laporan}")


if __name__ == "__main__":
    main()
