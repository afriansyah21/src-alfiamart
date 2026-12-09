"""
Wrangling laporan stok SRC Alfiamart (PDF dari program kasir) menjadi CSV bersih.

Pemakaian:
    python wrangle_stok.py "D:/path/ke/laporan_stok.pdf" [--cabang alfiamart1]

Keluaran (folder ../data/clean/):
    stok_<tanggal cetak>.csv      satu baris per produk (kode barang 5 digit: baca sebagai teks)
    validasi_stok_<...>.txt       hasil pencocokan dengan baris TOTAL laporan

Laporan stok adalah POSISI stok pada tanggal cetak (bukan pergerakan stok selama periode). Kolomnya:
NO, KODE BARANG, NAMA BARANG, STOKSAT (stok dalam satuan terkecil, mis. "23PCS"), CONVERSI (mis. "2 RTG 3 PCS"),
HARGA BELI, SALDO (= stok x harga beli).

Nama produk bisa mengandung angka+satuan (mis. "kmsn 500G"), jadi baris dibaca dari KANAN: saldo, harga beli,
pasangan konversi, lalu token STOKSAT. Setiap baris dicek dengan stok x harga beli = saldo. Beberapa baris yang
teksnya rusak di PDF (mis. "-,5PCS") dihitung ulang dari saldo / harga beli dan ditandai baca_kasar=True.
"""
import argparse
import math
import re
from datetime import datetime
from pathlib import Path

import pandas as pd
import pdfplumber

ANGKA = re.compile(r"^-?[\d.]*\d(?:,\d*)?$|^-?[\d.]+,$")
SATUAN = re.compile(r"^[A-Za-z]+$")
STOKSAT = re.compile(r"^(-?[\d.]*\d(?:,\d+)?)([A-Za-z]+)$")
AWAL_ANGKA = re.compile(r"^-?[\d.,]*\d")
CETAK = re.compile(r"TANGGAL CETAK\s*:\s*(\d{2}/\d{2}/\d{4})")


def angka(s: str) -> float:
    return float(s.replace(".", "").replace(",", ".") or 0)


def urai(t: list[str]) -> dict:
    """Satu baris produk (sudah dipecah per spasi) -> dict. t[0] = NO, t[1] = KODE."""
    harga = saldo = None
    akhir = len(t)
    if ANGKA.match(t[-1]) and ANGKA.match(t[-2]):
        harga, saldo, akhir = angka(t[-2]), angka(t[-1]), len(t) - 2
    elif ANGKA.match(t[-1]) and SATUAN.match(t[-2]):            # "PCS 800": stok kosong, hanya harga beli
        return dict(nama=" ".join(t[2:-2]), stok=0.0, satuan=t[-2], harga_beli=angka(t[-1]), nilai_stok=0.0,
                    konversi="", baca_kasar=True)

    i, konversi = akhir - 1, []
    while i > 3 and SATUAN.match(t[i]) and ANGKA.match(t[i - 1]):
        konversi.insert(0, f"{t[i - 1]} {t[i]}")
        i -= 2
    m = STOKSAT.match(t[i]) if i > 1 else None
    if m:
        stok = angka(m.group(1))
        if harga is None or abs(stok * harga - saldo) <= 1:
            return dict(nama=" ".join(t[2:i]), stok=stok, satuan=m.group(2), harga_beli=harga,
                        nilai_stok=saldo if saldo is not None else 0.0, konversi=" ".join(konversi), baca_kasar=False)

    # Teks rusak: stok dihitung dari saldo / harga beli, nama = token sebelum angka pertama
    if not harga:
        raise ValueError("baris tanpa harga beli dan tanpa STOKSAT yang terbaca")
    j = next(k for k in range(2, len(t)) if AWAL_ANGKA.match(t[k]))
    satuan = next((x for x in reversed(t[j:akhir]) if SATUAN.match(x)), None)
    return dict(nama=" ".join(t[2:j]), stok=round(saldo / harga, 3), satuan=satuan, harga_beli=harga,
                nilai_stok=saldo, konversi="", baca_kasar=True)


def baca_pdf(path: str):
    baris, total, cetak, kategori, gagal = [], None, None, None, []
    with pdfplumber.open(path) as pdf:
        for halaman in pdf.pages:
            for line in halaman.extract_text().splitlines():
                if cetak is None and (c := CETAK.search(line)):
                    cetak = datetime.strptime(c.group(1), "%d/%m/%Y").date()
                if line.startswith("KATEGORI"):
                    kategori = line.split(":", 1)[1].strip()
                    continue
                if line.startswith("TOTAL "):
                    t = line.split()
                    total = dict(stok=angka(t[1]), nilai_stok=angka(t[2]))
                    continue
                t = line.split()
                if len(t) >= 4 and t[0].isdigit() and re.fullmatch(r"\d{5}", t[1]):
                    try:
                        baris.append(dict(no=int(t[0]), kode=t[1], kategori=kategori, **urai(t)))
                    except (ValueError, StopIteration):
                        gagal.append(line)
    return baris, total, cetak, gagal


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pdf")
    ap.add_argument("--cabang", choices=["alfiamart1", "alfiamart2"])
    args = ap.parse_args()

    baris, total, cetak, gagal = baca_pdf(args.pdf)
    df = pd.DataFrame(baris)
    df.insert(1, "tanggal_cetak", cetak)
    if args.cabang:
        df["cabang"] = args.cabang

    cek = [
        ("Semua baris produk terbaca (nomor urut 1..N tanpa lompat)",
         list(df.no) == list(range(1, len(df) + 1)) and not gagal, f"{len(df)} produk, {len(gagal)} baris gagal"),
        ("Tidak ada kode barang ganda", not df.kode.duplicated().any(), f"{df.kode.duplicated().sum()} ganda"),
        ("Stok x harga beli = saldo di setiap baris",
         bool(((df.stok * df.harga_beli.fillna(0) - df.nilai_stok).abs() <= 1).all()),
         f"{df.baca_kasar.sum()} baris dihitung ulang dari saldo / harga beli"),
    ]
    if total:
        cek.append(("Total SALDO = baris TOTAL laporan", abs(df.nilai_stok.sum() - total["nilai_stok"]) < 1,
                    f"hitung {df.nilai_stok.sum():,.1f} vs laporan {total['nilai_stok']:,.1f}"))
        cek.append(("Total STOK = baris TOTAL laporan (laporan membulatkan ke bawah)",
                    math.floor(df.stok.sum()) == total["stok"],
                    f"hitung {df.stok.sum():,.2f} vs laporan {total['stok']:,.0f}"))

    minus = df[df.stok < 0]
    positif = df[df.stok > 0]
    laporan = ["VALIDASI LAPORAN STOK", "=" * 60, f"Tanggal cetak (posisi stok): {cetak}"]
    laporan += [f"[{'LOLOS' if ok else 'GAGAL'}] {nama}: {rinci}" for nama, ok, rinci in cek]
    laporan += [
        "", "TEMUAN DATA",
        f"- Kategori di laporan: {', '.join(sorted(df.kategori.dropna().unique()))}",
        f"- Satuan dasar: {df.satuan.value_counts().head(6).to_dict()}",
        f"- Produk dengan stok MINUS: {len(minus)} dari {len(df)} ({len(minus) / len(df):.1%}), "
        f"nilai {minus.nilai_stok.sum():,.0f}",
        f"- Nilai stok positif (modal tertahan): {positif.nilai_stok.sum():,.0f}",
        f"- Produk tanpa harga beli: {df.harga_beli.isna().sum()}",
    ]
    for g in gagal:
        laporan.append(f"- GAGAL dibaca: {g}")

    keluar = Path(__file__).resolve().parent.parent / "data" / "clean"
    keluar.mkdir(parents=True, exist_ok=True)
    df.to_csv(keluar / f"stok_{cetak}.csv", index=False)
    (keluar / f"validasi_stok_{cetak}.txt").write_text("\n".join(laporan), encoding="utf-8")
    print("\n".join(laporan))
    print(f"\nTersimpan di {keluar}")


if __name__ == "__main__":
    main()
