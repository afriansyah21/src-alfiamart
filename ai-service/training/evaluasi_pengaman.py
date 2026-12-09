"""Mengukur efek samping pengaman topik (app/domain_guard.py) pada kalimat yang BENAR urusan toko.

Pengaman topik menolak pesan yang tidak memuat kata khas intentnya. Risikonya: pertanyaan toko yang sah ikut ditolak.
Skrip ini menjalankan pengaman pada semua kalimat dataset dan challenge set, lalu menghitung berapa kalimat sah yang
akan ikut tertolak bila modelnya menebak benar.

Tidak butuh model atau library tambahan. Jalankan dari folder ai-service:
    python training/evaluasi_pengaman.py
"""
import csv
import sys
from pathlib import Path

AI_SERVICE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AI_SERVICE))

from types import SimpleNamespace  # noqa: E402

from app.domain_guard import ada_kata_dagang, lolos_topik  # noqa: E402
from app.product_match import match_products  # noqa: E402

INTENT_DIR = AI_SERVICE.parent / "data-science" / "intent"
DIJAGA = ["tanya_produk", "cek_penjualan", "analisis_bisnis", "tanya_panduan"]


PRODUK: list = []   # diisi dari kolom produk dataset; di aplikasi daftar ini dari /export/products


def tertolak(intent: str, teks: str) -> bool:
    if intent == "tanya_produk":
        # Di aplikasi, tanya_produk hanya dijaga bila tidak ada produk yang cocok, sama seperti di sini.
        return not match_products(teks, PRODUK) and not ada_kata_dagang(teks)
    return not lolos_topik(intent, teks)


def ukur(nama: str, baris: list[dict]) -> None:
    print(f"\n{nama}")
    print("| Intent | Kalimat | Ikut tertolak |")
    print("|---|---:|---:|")
    contoh = []
    for intent in DIJAGA:
        kelompok = [b for b in baris if b["intent"] == intent]
        salah = [b["text"] for b in kelompok if tertolak(intent, b["text"])]
        print(f"| {intent} | {len(kelompok)} | {len(salah)} |")
        contoh += [(intent, t) for t in salah]
    dlk = [b["text"] for b in baris if b["intent"] == "di_luar_konteks"]
    if dlk:
        tertangkap = sum(not lolos_topik("tanya_panduan", t) for t in dlk)
        print(f"\nKalimat di_luar_konteks yang tertangkap pengaman bila salah ditebak tanya_panduan: "
              f"{tertangkap} dari {len(dlk)}")
    for intent, teks in contoh[:10]:
        print(f"  ikut tertolak ({intent}): {teks!r}")


def main() -> None:
    with open(INTENT_DIR / "intent_dataset.csv", newline="", encoding="utf-8") as f:
        nama_produk = {b["produk"] for b in csv.DictReader(f) if b["produk"]}
    PRODUK.extend(SimpleNamespace(name=n) for n in sorted(nama_produk))
    for nama, file in (("Dataset", "intent_dataset.csv"), ("Challenge set", "challenge_set.csv")):
        path = INTENT_DIR / file
        if path.exists():
            with open(path, newline="", encoding="utf-8") as f:
                ukur(nama, list(csv.DictReader(f)))


if __name__ == "__main__":
    main()
