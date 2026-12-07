"""Mengukur ketepatan pengambil entitas (app/entities.py) terhadap label di dataset intent.

Dataset Fadhillah sudah berisi jawaban benar untuk tiap kalimat (kolom produk, harga, periode, cabang).
Skrip ini menjalankan extract_entities() pada setiap kalimat, lalu membandingkan hasilnya dengan label.

Tidak butuh library tambahan. Jalankan dari folder ai-service:
    python training/evaluasi_entitas.py
    python training/evaluasi_entitas.py --tampilkan-salah 10
"""
import argparse
import csv
import sys
from pathlib import Path

AI_SERVICE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AI_SERVICE))  # supaya "from app..." bisa dipakai saat skrip dijalankan langsung

from app.entities import extract_entities  # noqa: E402

DATASET = AI_SERVICE.parent / "data-science" / "intent" / "intent_dataset.csv"
ENTITAS = ["produk", "harga", "periode", "cabang"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dataset", default=str(DATASET))
    ap.add_argument("--tampilkan-salah", type=int, default=5, help="jumlah contoh salah per entitas yang dicetak")
    args = ap.parse_args()

    with open(args.dataset, newline="", encoding="utf-8") as f:
        baris = list(csv.DictReader(f))

    # Di aplikasi, daftar produk berasal dari GET /export/products. Di sini dari kolom produk dataset.
    daftar_produk = sorted({b["produk"] for b in baris if b["produk"]})

    hitung = {e: {"ada": 0, "benar": 0, "salah_tambah": 0} for e in ENTITAS}
    contoh_salah = {e: [] for e in ENTITAS}
    for b in baris:
        hasil = extract_entities(b["text"], daftar_produk)
        for e in ENTITAS:
            label = b[e] or None
            tebakan = getattr(hasil, e)
            tebakan = str(tebakan) if tebakan is not None else None
            if e == "produk" and label:
                label = label.lower()
            if label is not None:
                hitung[e]["ada"] += 1
                if tebakan == label:
                    hitung[e]["benar"] += 1
                else:
                    contoh_salah[e].append((b["text"], label, tebakan))
            elif tebakan is not None:
                # Entitas ditemukan padahal labelnya kosong. Untuk harga, ini penting:
                # angka yang salah dianggap harga bisa menghasilkan usulan harga yang keliru.
                hitung[e]["salah_tambah"] += 1
                contoh_salah[e].append((b["text"], label, tebakan))

    print(f"Dataset: {len(baris)} kalimat, {len(daftar_produk)} nama produk\n")
    print("| Entitas | Kalimat berlabel | Tepat | Ketepatan | Ditemukan padahal label kosong |")
    print("|---|---:|---:|---:|---:|")
    for e in ENTITAS:
        h = hitung[e]
        persen = h["benar"] / h["ada"] if h["ada"] else 0
        print(f"| {e} | {h['ada']} | {h['benar']} | {persen:.1%} | {h['salah_tambah']} |")

    if args.tampilkan_salah:
        for e in ENTITAS:
            if contoh_salah[e]:
                print(f"\nContoh salah ({e}), format: kalimat | label | tebakan")
                for teks, label, tebakan in contoh_salah[e][: args.tampilkan_salah]:
                    print(f"  {teks!r} | {label} | {tebakan}")


if __name__ == "__main__":
    main()
