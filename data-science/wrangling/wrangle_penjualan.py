"""
Wrangling laporan penjualan per nota SRC Alfiamart (PDF) menjadi CSV bersih.

Pemakaian:
    python wrangle_penjualan.py "D:/path/ke/101026.pdf"

Keluaran (folder ../data/clean/):
    penjualan_<tanggal>.csv   satu baris per nota, TANPA nama pelanggan
    validasi_<tanggal>.txt    hasil pencocokan dengan baris TOTAL laporan

PDF sumber berisi kolom PELANGGAN (nama orang), jadi file mentah disimpan di luar repo
(repo ini publik) dan hanya CSV tanpa nama yang boleh di-commit.
"""
import re
import sys
from pathlib import Path

import pandas as pd
import pdfplumber

BARIS = re.compile(
    r"^(?P<no>\d+) (?P<tanggal>\d{2}/\d{2}/\d{4}) (?P<faktur>R\d+-\d+)"
    r"(?: (?P<pelanggan>.+?))? (?P<operator>[A-Z]+) "
    r"(?P<subtotal>[\d.]+) (?P<card>\d+) (?P<jumlah>[\d.]+)$"
)
TOTAL = re.compile(r"^TOTAL (?P<subtotal>[\d.]+) (?P<jumlah>[\d.]+)$")


def rupiah(s: str) -> int:
    return int(s.replace(".", ""))


def baca_pdf(path: str):
    baris, total, tak_terbaca = [], None, []
    with pdfplumber.open(path) as pdf:
        for halaman in pdf.pages:
            for line in halaman.extract_text().splitlines():
                m, t = BARIS.match(line), TOTAL.match(line)
                if m:
                    baris.append(m.groupdict())
                elif t:
                    total = {k: rupiah(v) for k, v in t.groupdict().items()}
                elif re.match(r"^\d+ \d{2}/\d{2}/\d{4}", line):
                    tak_terbaca.append(line)
    return baris, total, tak_terbaca


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    baris, total, tak_terbaca = baca_pdf(sys.argv[1])
    df = pd.DataFrame(baris)

    # Pelanggan: hanya penanda ada/tidaknya, nama tidak disimpan
    df["pelanggan_terdaftar"] = df.pelanggan.notna()
    df["tanggal"] = pd.to_datetime(df.tanggal, format="%d/%m/%Y").dt.date
    df["no"] = df.no.astype(int)
    df["subtotal"] = df.subtotal.map(rupiah)
    df["jumlah"] = df.jumlah.map(rupiah)
    df["card"] = df.card.astype(int)
    df["pembulatan"] = df.jumlah - df.subtotal
    df["urut_faktur"] = df.faktur.str[-3:].astype(int)
    bersih = df[["no", "tanggal", "faktur", "urut_faktur", "operator", "subtotal", "jumlah",
                 "pembulatan", "card", "pelanggan_terdaftar"]]

    # ---------- Validasi ----------
    cek = []
    cek.append(("Semua baris nota terbaca (nomor urut 1..N tanpa lompat)",
                list(bersih.no) == list(range(1, len(bersih) + 1)) and not tak_terbaca,
                f"{len(bersih)} nota terbaca, {len(tak_terbaca)} baris gagal"))
    cek.append(("Tidak ada nomor faktur ganda", not bersih.faktur.duplicated().any(),
                f"{bersih.faktur.duplicated().sum()} ganda"))
    cek.append(("Satu tanggal saja", bersih.tanggal.nunique() == 1, f"tanggal: {sorted(set(bersih.tanggal))}"))
    cek.append(("Tidak ada nilai nol/negatif", (bersih.jumlah > 0).all(), f"min jumlah {bersih.jumlah.min():,}"))
    if total:
        cek.append(("Total SUBTOTAL = baris TOTAL laporan", bersih.subtotal.sum() == total["subtotal"],
                    f"hitung {bersih.subtotal.sum():,} vs laporan {total['subtotal']:,}"))
        cek.append(("Total JUMLAH = baris TOTAL laporan", bersih.jumlah.sum() == total["jumlah"],
                    f"hitung {bersih.jumlah.sum():,} vs laporan {total['jumlah']:,}"))

    urut = set(bersih.urut_faktur)
    hilang = sorted(set(range(min(urut), max(urut) + 1)) - urut)
    dibulatkan = bersih[bersih.pembulatan != 0]

    laporan = ["VALIDASI LAPORAN PENJUALAN", "=" * 60]
    laporan += [f"[{'LOLOS' if ok else 'GAGAL'}] {nama}: {rinci}" for nama, ok, rinci in cek]
    laporan += [
        "", "TEMUAN DATA",
        f"- Nomor faktur yang tidak ada di laporan ({len(hilang)}): {', '.join(f'{n:03d}' for n in hilang)}",
        f"- Nota dengan pembulatan ({len(dibulatkan)}): "
        + "; ".join(f"{r.faktur[-3:]}: {r.subtotal:,} -> {r.jumlah:,}" for r in dibulatkan.itertuples()),
        f"- Selisih total akibat pembulatan: {total['jumlah'] - total['subtotal']:,}" if total else "",
        f"- Kolom CARD berisi nol semua: {(bersih.card == 0).all()}",
        f"- Nota dengan pelanggan terdaftar: {bersih.pelanggan_terdaftar.sum()} dari {len(bersih)}",
    ]
    tanggal = str(bersih.tanggal.iloc[0])

    keluar = Path(__file__).resolve().parent.parent / "data" / "clean"
    keluar.mkdir(parents=True, exist_ok=True)
    bersih.to_csv(keluar / f"penjualan_{tanggal}.csv", index=False)
    (keluar / f"validasi_{tanggal}.txt").write_text("\n".join(laporan), encoding="utf-8")
    print("\n".join(laporan))
    print(f"\nTersimpan di {keluar}")


if __name__ == "__main__":
    main()
