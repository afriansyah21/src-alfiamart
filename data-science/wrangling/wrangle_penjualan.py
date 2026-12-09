"""
Wrangling laporan penjualan per nota SRC Alfiamart (PDF) menjadi CSV bersih.
Bisa untuk laporan 1 hari maupun banyak hari (mis. satu bulan).

Pemakaian:
    python wrangle_penjualan.py "D:/path/ke/laporan.pdf" [--cabang alfiamart1]

Keluaran (folder ../data/clean/):
    penjualan_<tanggal>.csv atau penjualan_<awal>_sd_<akhir>.csv   satu baris per nota, TANPA nama pelanggan
    validasi_<...>.txt                                               hasil pencocokan dengan baris TOTAL laporan

PDF sumber berisi kolom PELANGGAN (nama orang), jadi file mentah disimpan di data/raw/ (di-gitignore) atau di luar
repo (repo ini publik), dan hanya CSV tanpa nama yang boleh di-commit.

--cabang menambah kolom `cabang` (alfiamart1/alfiamart2) bila diketahui laporan itu dari cabang mana.
"""
import argparse
import re
from datetime import datetime
from pathlib import Path

import pandas as pd
import pdfplumber

ANGKA = r"[\d.]+(?:,\d+)?"          # 43.000 atau 20.999,5 (titik = ribuan, koma = desimal)
BARIS = re.compile(
    r"^(?P<no>\d+) (?P<tanggal>\d{2}/\d{2}/\d{4}) (?P<faktur>R\d+-\d+)"
    r"(?: (?P<pelanggan>.+?))? (?P<operator>[A-Z]+) "
    rf"(?P<subtotal>{ANGKA}) (?P<card>\d+) (?P<jumlah>{ANGKA})$"
)
TOTAL = re.compile(rf"^TOTAL (?P<subtotal>{ANGKA}) (?P<jumlah>{ANGKA})$")
PERIODE = re.compile(r"^PERIODE : (\d{2}/\d{2}/\d{4}) S/D (\d{2}/\d{2}/\d{4})")


def angka(s: str) -> float:
    return float(s.replace(".", "").replace(",", "."))


def bulat_bila_bisa(seri: pd.Series) -> pd.Series:
    """Kolom rupiah tanpa pecahan disimpan sebagai bilangan bulat (format CSV lama tetap sama)."""
    return seri.astype(int) if (seri == seri.round()).all() else seri.round(2)


def baca_pdf(path: str):
    baris, total, periode, tak_terbaca = [], None, None, []
    with pdfplumber.open(path) as pdf:
        for halaman in pdf.pages:
            for line in halaman.extract_text().splitlines():
                m, t, p = BARIS.match(line), TOTAL.match(line), PERIODE.match(line)
                if m:
                    baris.append(m.groupdict())
                elif t:
                    total = {k: angka(v) for k, v in t.groupdict().items()}
                elif p and periode is None:
                    periode = tuple(datetime.strptime(x, "%d/%m/%Y").date() for x in p.groups())
                elif re.match(r"^\d+ \d{2}/\d{2}/\d{4}", line):
                    tak_terbaca.append(line)
    return baris, total, periode, tak_terbaca


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pdf")
    ap.add_argument("--cabang", choices=["alfiamart1", "alfiamart2"])
    args = ap.parse_args()

    baris, total, periode, tak_terbaca = baca_pdf(args.pdf)
    df = pd.DataFrame(baris)

    # Pelanggan: hanya penanda ada/tidaknya, nama tidak disimpan
    df["pelanggan_terdaftar"] = df.pelanggan.notna()
    df["tanggal"] = pd.to_datetime(df.tanggal, format="%d/%m/%Y").dt.date
    df["no"] = df.no.astype(int)
    df["subtotal"] = bulat_bila_bisa(df.subtotal.map(angka))
    df["jumlah"] = bulat_bila_bisa(df.jumlah.map(angka))
    df["card"] = df.card.astype(int)
    df["pembulatan"] = bulat_bila_bisa((df.jumlah - df.subtotal).round(2))
    df["urut_faktur"] = df.faktur.str[-3:].astype(int)
    kolom = ["no", "tanggal", "faktur", "urut_faktur", "operator", "subtotal", "jumlah", "pembulatan", "card",
             "pelanggan_terdaftar"]
    if args.cabang:
        df["cabang"] = args.cabang
        kolom.append("cabang")
    bersih = df[kolom]

    # ---------- Validasi ----------
    awal, akhir = min(bersih.tanggal), max(bersih.tanggal)
    hari_ada = set(bersih.tanggal)
    cek = []
    cek.append(("Semua baris nota terbaca (nomor urut 1..N tanpa lompat)",
                list(bersih.no) == list(range(1, len(bersih) + 1)) and not tak_terbaca,
                f"{len(bersih)} nota terbaca, {len(tak_terbaca)} baris gagal"))
    cek.append(("Tidak ada nomor faktur ganda", not bersih.faktur.duplicated().any(),
                f"{bersih.faktur.duplicated().sum()} ganda"))
    if periode:
        semua_hari = set(pd.date_range(*periode).date)
        cek.append(("Semua tanggal di dalam PERIODE laporan", hari_ada <= semua_hari,
                    f"periode {periode[0]} s.d. {periode[1]}"))
        cek.append(("Setiap hari dalam periode punya transaksi", hari_ada == semua_hari,
                    f"{len(hari_ada)} dari {len(semua_hari)} hari"))
    kode_tgl = bersih.faktur.str[4:10] == pd.to_datetime(bersih.tanggal).dt.strftime("%d%m%y")
    cek.append(("Tanggal di nomor faktur = kolom tanggal", kode_tgl.all(), f"{(~kode_tgl).sum()} tidak cocok"))
    cek.append(("Tidak ada nilai nol/negatif", (bersih.jumlah > 0).all(), f"min jumlah {bersih.jumlah.min():,}"))
    if total:
        cek.append(("Total SUBTOTAL = baris TOTAL laporan", abs(bersih.subtotal.sum() - total["subtotal"]) < 0.5,
                    f"hitung {bersih.subtotal.sum():,.0f} vs laporan {total['subtotal']:,.0f}"))
        cek.append(("Total JUMLAH = baris TOTAL laporan", abs(bersih.jumlah.sum() - total["jumlah"]) < 0.5,
                    f"hitung {bersih.jumlah.sum():,.0f} vs laporan {total['jumlah']:,.0f}"))

    # Nomor faktur yang tidak muncul (per hari, karena nomor urut mulai dari 1 lagi setiap hari)
    hilang = {}
    for tgl, grup in bersih.groupby("tanggal"):
        urut = set(grup.urut_faktur)
        hilang[tgl] = sorted(set(range(min(urut), max(urut) + 1)) - urut)
    n_hilang = sum(len(v) for v in hilang.values())
    dibulatkan = bersih[bersih.pembulatan != 0]

    laporan = ["VALIDASI LAPORAN PENJUALAN", "=" * 60]
    laporan += [f"[{'LOLOS' if ok else 'GAGAL'}] {nama}: {rinci}" for nama, ok, rinci in cek]
    laporan += ["", "TEMUAN DATA"]
    if len(hari_ada) == 1:
        laporan.append(f"- Nomor faktur yang tidak ada di laporan ({n_hilang}): "
                       + ", ".join(f"{n:03d}" for n in hilang[awal]))
        laporan.append(f"- Nota dengan pembulatan ({len(dibulatkan)}): "
                       + "; ".join(f"{r.faktur[-3:]}: {r.subtotal:,} -> {r.jumlah:,}" for r in dibulatkan.itertuples()))
    else:
        per_hari = bersih.groupby("tanggal").agg(nota=("no", "size"), omzet=("jumlah", "sum"))
        laporan.append(f"- Nomor faktur yang tidak ada di laporan: {n_hilang} dari "
                       f"{n_hilang + len(bersih)} nomor ({n_hilang / (n_hilang + len(bersih)):.1%}); "
                       f"terbanyak {max(len(v) for v in hilang.values())} dalam sehari")
        laporan.append(f"- Nota dengan pembulatan: {len(dibulatkan)}")
        laporan.append(f"- Nota per hari: {per_hari.nota.min()} s.d. {per_hari.nota.max()} "
                       f"(rata-rata {per_hari.nota.mean():.0f})")
        laporan.append(f"- Omzet per hari: {per_hari.omzet.min():,.0f} s.d. {per_hari.omzet.max():,.0f} "
                       f"(rata-rata {per_hari.omzet.mean():,.0f})")
    laporan += [
        f"- Selisih total akibat pembulatan: {total['jumlah'] - total['subtotal']:,.0f}" if total else "",
        f"- Kolom CARD berisi nol semua: {(bersih.card == 0).all()}",
        f"- Nota dengan pelanggan terdaftar: {bersih.pelanggan_terdaftar.sum()} dari {len(bersih)}",
    ]
    nama = str(awal) if awal == akhir else f"{awal}_sd_{akhir}"

    keluar = Path(__file__).resolve().parent.parent / "data" / "clean"
    keluar.mkdir(parents=True, exist_ok=True)
    bersih.to_csv(keluar / f"penjualan_{nama}.csv", index=False)
    (keluar / f"validasi_{nama}.txt").write_text("\n".join(laporan), encoding="utf-8")
    print("\n".join(laporan))
    print(f"\nTersimpan di {keluar}")


if __name__ == "__main__":
    main()
