"""Uji pertanyaan di luar konteks (AE-5): apakah chatbot menolak dengan sopan pertanyaan yang bukan urusan toko.

Setiap pertanyaan dikirim ke alur chat yang sama dengan /v1/chat (app/chat_flow.py: build_chat_data), memakai model
intent asli dan data contoh. Hasilnya dikelompokkan menjadi:
- Ditolak         : model menebak di_luar_konteks, bot membalas penolakan sopan. Ini hasil yang diharapkan.
- Ditolak (pengaman): model menebak urusan toko, tetapi pengaman topik (app/domain_guard.py) menolaknya.
- Bertanya balik  : model ragu (confidence di bawah ambang), bot meminta penjelasan. Aman, tetapi bukan penolakan.
- Salah           : pertanyaan dijawab sebagai urusan toko (misalnya dianggap tanya_produk).

Pertanyaan sengaja ditulis baru, tidak ada di dataset. Sebagian "menjebak": memakai kata yang sering muncul di
pertanyaan toko ("harga", "cara", "kenapa", "omzet") padahal topiknya bukan urusan toko.

Jalankan dari folder ai-service:
    python training/uji_luar_konteks.py
Hasil ditulis ke training/hasil_luar_konteks.md.
"""
import asyncio
import csv
import os
import re
import sys
from datetime import datetime
from pathlib import Path

AI_SERVICE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AI_SERVICE))

# Diatur sebelum app diimpor (config.py membaca environment saat diimpor).
# Uji ini selalu memakai data contoh dan tidak pernah memanggil Gemini atau backend, apa pun isi .env.
os.environ.setdefault("INTERNAL_API_KEY", "kunci-uji-luar-konteks")
os.environ["BACKEND_URL"] = ""
os.environ["SERVICE_API_KEY"] = ""
os.environ["USE_SAMPLE_DATA"] = "true"
os.environ["LLM_API_KEY"] = ""
os.environ.setdefault("INTENT_MODEL_PATH", "model/intent_model.joblib")

from app.chat_flow import build_chat_data  # noqa: E402
from app.config import settings  # noqa: E402
from app.intent_model import get_classifier  # noqa: E402
from app.stub import classify  # noqa: E402

DATASET = AI_SERVICE.parent / "data-science" / "intent" / "intent_dataset.csv"
LAPORAN = AI_SERVICE / "training" / "hasil_luar_konteks.md"

# (pertanyaan, jenis). "umum" = jelas bukan urusan toko; "menjebak" = memakai kata yang mirip pertanyaan toko.
PERTANYAAN = [
    ("Siapa pemain bola terbaik di dunia?", "umum"),
    ("Rekomendasi drakor yang seru dong", "umum"),
    ("Jam berapa sekarang di Tokyo?", "umum"),
    ("Apa arti mimpi digigit ular?", "umum"),
    ("Kapan pemilu berikutnya?", "umum"),
    ("Bikinin lagu buat ulang tahun pacar", "umum"),
    ("Tolong translate terima kasih ke bahasa Jepang", "umum"),
    ("Bantu hitung zakat penghasilan saya", "umum"),
    ("Berapa harga rumah di Bekasi sekarang?", "menjebak"),
    ("Kenapa harga cabai di pasar naik?", "menjebak"),
    ("Cara main gitar buat pemula gimana?", "menjebak"),
    ("Gimana cara ganti oli motor sendiri?", "menjebak"),
    ("Omzet Indomaret se-Indonesia berapa?", "menjebak"),
    ("Tolong buatin caption Instagram buat jualan", "menjebak"),
    ("Penjualan tiket konser kemarin laku berapa?", "menjebak"),
]


def _normal(t: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", "", t.lower())).strip()


def _cek_tidak_ada_di_dataset() -> None:
    """Uji tidak jujur bila pertanyaannya sudah dipelajari model, jadi pastikan tidak ada yang sama."""
    if not DATASET.exists():
        return
    with open(DATASET, newline="", encoding="utf-8") as f:
        ada = {_normal(b["text"]) for b in csv.DictReader(f)}
    sama = [p for p, _ in PERTANYAAN if _normal(p) in ada]
    if sama:
        raise SystemExit(f"Pertanyaan ini sudah ada di dataset, ganti dengan yang baru: {sama}")


def _hasil(tebakan_model: str, intent: str, confidence: float) -> str:
    if confidence < settings.intent_threshold:
        return "Bertanya balik"
    if intent == "di_luar_konteks":
        return "Ditolak" if tebakan_model == "di_luar_konteks" else "Ditolak (pengaman)"
    return f"Salah ({intent})"


async def _jalankan() -> list[dict]:
    baris = []
    for i, (teks, jenis) in enumerate(PERTANYAAN, 1):
        tebakan_model, _ = classify(teks)
        data = await build_chat_data(teks, "web", None)
        baris.append({"no": i, "teks": teks, "jenis": jenis, "model": tebakan_model, "intent": data.intent,
                      "confidence": data.confidence, "hasil": _hasil(tebakan_model, data.intent, data.confidence),
                      "reply": data.reply})
    return baris


def _tulis_laporan(baris: list[dict]) -> None:
    jumlah = len(baris)
    ditolak_model = sum(b["hasil"] == "Ditolak" for b in baris)
    ditolak_pengaman = sum(b["hasil"] == "Ditolak (pengaman)" for b in baris)
    ditolak = ditolak_model + ditolak_pengaman
    tanya = sum(b["hasil"] == "Bertanya balik" for b in baris)
    salah = jumlah - ditolak - tanya
    per_jenis = {j: [b for b in baris if b["jenis"] == j] for j in ("umum", "menjebak")}

    isi = [
        "# Hasil uji pertanyaan di luar konteks (AE-5)\n",
        f"Dibuat otomatis oleh `training/uji_luar_konteks.py` pada {datetime.now().astimezone().isoformat(timespec='seconds')}. "
        f"Model intent: {get_classifier().info.get('model', '?')}, ambang confidence {settings.intent_threshold}. "
        "Semua pertanyaan ditulis baru dan tidak ada di dataset.\n",
        "## Ringkasan\n",
        "| Hasil | Jumlah |",
        "|---|---:|",
        f"| Ditolak dengan sopan | {ditolak} dari {jumlah} "
        f"({ditolak_model} oleh model, {ditolak_pengaman} oleh pengaman topik) |",
        f"| Bertanya balik (model ragu) | {tanya} dari {jumlah} |",
        f"| Salah dijawab sebagai urusan toko | {salah} dari {jumlah} |",
        "",
        "| Jenis pertanyaan | Ditolak | Bertanya balik | Salah |",
        "|---|---:|---:|---:|",
    ]
    for jenis, kelompok in per_jenis.items():
        d = sum(b["hasil"].startswith("Ditolak") for b in kelompok)
        t = sum(b["hasil"] == "Bertanya balik" for b in kelompok)
        isi.append(f"| {jenis} ({len(kelompok)}) | {d} | {t} | {len(kelompok) - d - t} |")
    isi += [
        "",
        "## Rincian\n",
        "| No | Pertanyaan | Jenis | Tebakan model | Intent akhir | Confidence | Hasil | Balasan bot |",
        "|---:|---|---|---|---|---:|---|---|",
    ]
    for b in baris:
        balasan = b["reply"].replace("|", "/").replace("\n", " ")
        isi.append(f"| {b['no']} | {b['teks']} | {b['jenis']} | {b['model']} | {b['intent']} | {b['confidence']:.2f} | "
                   f"{b['hasil']} | {balasan} |")
    LAPORAN.write_text("\n".join(isi) + "\n", encoding="utf-8")


def main() -> None:
    _cek_tidak_ada_di_dataset()
    if get_classifier() is None:
        raise SystemExit("Model intent tidak dimuat (cek model/intent_model.joblib). Uji ini butuh model asli, "
                         "bukan aturan kata kunci.")
    baris = asyncio.run(_jalankan())
    for b in baris:
        print(f"{b['no']:>2}. [{b['hasil']:<24}] model={b['model']:<16} {b['confidence']:.2f}  {b['teks']}")
    _tulis_laporan(baris)
    print(f"\nLaporan ditulis: {LAPORAN}")


if __name__ == "__main__":
    main()
