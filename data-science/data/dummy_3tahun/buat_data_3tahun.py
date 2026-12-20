"""Membuat data penjualan SIMULASI 3 tahun (1 Jan 2024 s.d. 21 Des 2026) untuk model rekomendasi tim AE.

Permintaan Rafiq (17 Des 2026), dua model:
  A. Produk yang dibeli bersama (aturan asosiasi / kemiripan antar produk) -> butuh POLA PASANGAN BARANG dalam satu nota.
  B. Persiapan produk menjelang event (Ramadan, Lebaran, Iduladha, Natal-Tahun Baru) -> butuh EFEK EVENT tiap tahun.

Data ini BUKAN penjualan asli. Pasangan barang dan efek event di bawah DIKARANG untuk demo (disetujui tim karena
waktu mepet). Model yang dilatih di data ini pasti "menemukan" pola yang memang dimasukkan di sini, jadi hasilnya
membuktikan alur model berjalan, bukan akurasi di toko sungguhan. Pola yang dimasukkan dicatat di kunci_pola.json
supaya tim AE bisa mengecek apakah modelnya menemukan pola yang benar.

Hanya untuk training di laptop: TIDAK dimuat ke database aplikasi (terlalu besar untuk Neon free tier dan akan
tercampur dengan data demo chatbot). Hasil model yang kecil yang nanti masuk database / dasbor.

Format kolom transaksi sama dengan export aplikasi (GET /export/transactions), sama seperti ../dummy dan ../demo.
Produk: 28 produk data demo (SKU, nama asli, dan harga sama) + 13 produk musiman (nama dari laporan stok asli toko).

Jalankan:  python buat_data_3tahun.py
           python buat_data_3tahun.py --sampai 2026-12-28   (bila tanggal akhir perlu digeser)
Hasilnya selalu sama untuk tanggal yang sama karena memakai seed tetap.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import sys
import uuid
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np

FOLDER = Path(__file__).resolve().parent
sys.path.insert(0, str(FOLDER.parent / "dummy"))
sys.path.insert(0, str(FOLDER.parent / "demo"))
import buat_data_dummy as G  # noqa: E402  (helper, kasir, produk dasar)
from buat_data_demo import NAMA_ASLI  # noqa: E402  (nama dan satuan asli 28 produk demo)

SEED = 2024
MULAI = date(2024, 1, 1)
SELESAI_BAWAAN = date(2026, 12, 21)      # sama dengan data demo (sehari sebelum demo 22 Des 2026)

# Rata-rata nota per hari di awal periode dan pertumbuhan sampai akhir periode (3 tahun)
NOTA = {"alfiamart1": (70, 0.15), "alfiamart2": (45, 0.30)}

# 13 produk musiman. (sku, nama dari laporan stok asli, kategori, satuan, harga, bobot dipilih di hari biasa, qty tambahan)
PRODUK_MUSIMAN = [
    ("SRP-MJN", "SYRUP MARJAN COCOPANDAN 460ML", "Minuman", "PCS", 22000, 0.6, 0.15),
    ("SRP-ABC", "SYRUP ABC SQUASH ORANGE 525 ML", "Minuman", "PCS", 18000, 0.4, 0.1),
    ("BSK-KLG", "KHONG GUAN BISKUIT KLG BULAT 650GR", "Makanan", "PCS", 65000, 0.15, 0.0),
    ("BSK-MKS", "hatari malkist kelapa 260 gr", "Makanan", "PCS", 12000, 0.8, 0.1),
    ("WFR-KLG", "kg wafer classic 350 g", "Makanan", "PCS", 25000, 0.2, 0.0),
    ("KRM-500", "kurma 500g", "Makanan", "PCS", 35000, 0.08, 0.0),
    ("SNT-110", "KARA 110 ML", "Bumbu", "PCS", 3500, 1.2, 0.3),
    ("AGR-SWL", "AGAR SWALLOW PLAIN 7G", "Bumbu", "PCS", 3000, 0.5, 0.4),
    ("MZN-250", "maizenarose brand 250 g", "Sembako", "PCS", 6000, 0.3, 0.1),
    ("MSS-CRS", "ceres coklat", "Makanan", "PCS", 9000, 0.5, 0.0),
    ("SDA-1L", "COCA COLA PET 1 LT", "Minuman", "PCS", 13000, 0.8, 0.1),
    ("SNK-CHT", "CHITATO SAPI PANGGANG 68GR", "Makanan", "PCS", 11000, 1.0, 0.2),
    ("UHT-BB", "BEAR BRAND 189ML", "Minuman", "PCS", 10000, 1.0, 0.4),
]

# Kalender event. Ramadan: (1 Ramadan, 1 Syawal/Idulfitri) versi pemerintah. Iduladha 2026 masih perkiraan.
RAMADAN = {2024: (date(2024, 3, 12), date(2024, 4, 10)),
           2025: (date(2025, 3, 1), date(2025, 3, 31)),
           2026: (date(2026, 2, 19), date(2026, 3, 21))}
IDULADHA = {2024: date(2024, 6, 17), 2025: date(2025, 6, 6), 2026: date(2026, 5, 27)}

# Efek event (DIKARANG untuk demo): pengali jumlah pengunjung dan pengali peluang produk dipilih.
EFEK = {
    "ramadan_awal": {   # 1 Ramadan s.d. H-11 Lebaran: takjil dan berbuka
        "pengunjung": 1.0,
        "produk": {"KRM-500": 6.0, "SRP-MJN": 3.0, "SRP-ABC": 3.0, "AGR-SWL": 3.0, "SNT-110": 1.8, "GLA-1KG": 1.4,
                   "UHT-BB": 1.3, "TEH-BTL": 1.2, "RKK-A": 0.85, "RKK-B": 0.85, "SDA-1L": 0.8}},
    "ramadan_akhir": {  # H-10 s.d. H-1 Lebaran: persiapan kue dan suguhan Lebaran
        "pengunjung": 1.25,
        "produk": {"BSK-KLG": 6.0, "WFR-KLG": 4.0, "BSK-MKS": 3.0, "SRP-MJN": 4.0, "SRP-ABC": 4.0, "KRM-500": 4.0,
                   "MZN-250": 4.0, "TPG-1KG": 2.5, "MRG-200": 2.5, "SNT-110": 2.5, "GLA-1KG": 2.0, "MSS-CRS": 2.0,
                   "TLR-1KG": 1.6, "MNY-1L": 1.5, "MNY-2L": 1.5, "SDA-1L": 1.5, "RKK-A": 0.9, "RKK-B": 0.9}},
    "lebaran": {        # Idulfitri s.d. H+2: banyak warga mudik, toko sepi
        "pengunjung": 0.45,
        "produk": {"SDA-1L": 2.0, "BSK-KLG": 1.5, "SNK-CHT": 1.3}},
    "pasca_lebaran": {  # H+3 s.d. H+7
        "pengunjung": 0.85, "produk": {}},
    "iduladha": {       # H-3 s.d. hari H: masak daging
        "pengunjung": 1.05,
        "produk": {"SNT-110": 2.5, "KCP-BTL": 2.0, "GRM-250": 1.5, "MNY-1L": 1.4, "MNY-2L": 1.4, "SAS-BTL": 1.3}},
    "natal_tahun_baru": {  # 20 Des s.d. 1 Jan: suguhan dan pesta tahun baru
        "pengunjung": 1.1,
        "produk": {"SDA-1L": 2.5, "SNK-CHT": 2.0, "WFR-KLG": 2.0, "BSK-KLG": 1.8, "SRP-MJN": 1.4, "SRP-ABC": 1.4}},
}

# Pasangan barang (DIKARANG untuk demo): bila nota berisi A, peluang B ikut dibeli. Arah A -> B.
PASANGAN = [
    ("KPI-SCT", "GLA-1KG", 0.30), ("MIE-GRG", "TLR-1KG", 0.25), ("MIE-KUA", "TLR-1KG", 0.25),
    ("ROT-TWR", "MRG-200", 0.30), ("ROT-TWR", "MSS-CRS", 0.30), ("TPG-1KG", "TLR-1KG", 0.40),
    ("TPG-1KG", "MRG-200", 0.30), ("TPG-1KG", "GLA-1KG", 0.30), ("MZN-250", "TPG-1KG", 0.35),
    ("BRS-5KG", "MNY-1L", 0.35), ("BRS-5KG", "TLR-1KG", 0.20), ("KRM-500", "SRP-MJN", 0.30),
    ("SRP-MJN", "AGR-SWL", 0.25), ("SRP-ABC", "AGR-SWL", 0.20), ("RKK-A", "KPI-SCT", 0.20),
    ("RKK-B", "AIR-600", 0.15), ("DTG-BBK", "SBN-CAIR", 0.20), ("PST-GG", "SBN-BTG", 0.30),
    ("SHP-SCT", "SBN-BTG", 0.20), ("SNK-CHT", "SDA-1L", 0.30),
]

POLA_JAM_RAMADAN = {6: 2, 7: 4, 8: 5, 9: 4, 10: 3, 11: 3, 12: 3, 13: 3, 14: 4, 15: 6, 16: 9, 17: 10, 18: 6,
                    19: 6, 20: 5, 21: 3}   # ramai menjelang berbuka (ngabuburit)


def fase_event(hari: date) -> str | None:
    """Fase event pada tanggal itu (paling banyak satu)."""
    for awal, lebaran in RAMADAN.values():
        selisih = (hari - lebaran).days
        if 0 <= selisih <= 2:
            return "lebaran"
        if 3 <= selisih <= 7:
            return "pasca_lebaran"
        if awal <= hari < lebaran:
            return "ramadan_akhir" if -10 <= selisih <= -1 else "ramadan_awal"
    for tgl in IDULADHA.values():
        if 0 <= (tgl - hari).days <= 3:
            return "iduladha"
    if (hari.month == 12 and hari.day >= 20) or (hari.month == 1 and hari.day == 1):
        return "natal_tahun_baru"
    return None


def daftar_produk() -> list[tuple]:
    dasar = [(p[0], NAMA_ASLI[p[0]][0], p[2], NAMA_ASLI[p[0]][1], *p[4:]) for p in G.PRODUK]
    return dasar + PRODUK_MUSIMAN


def simulasi(rng: np.random.Generator, selesai: date, produk: list[tuple]):
    sku = [p[0] for p in produk]
    indeks = {s: i for i, s in enumerate(sku)}
    harga = np.array([p[4] for p in produk], dtype=int)
    bobot_dasar = np.array([p[5] for p in produk], dtype=float)
    qty_tambahan = np.array([p[6] for p in produk], dtype=float)
    kategori = [p[2] for p in produk]
    produk_id = [G.uuid_tetap(f"produk:{s}") for s in sku]
    kasir_id = {nama: G.uuid_tetap(f"kasir:{nama}") for daftar in G.KASIR.values() for nama, _ in daftar}
    pengali_besar = np.array([G.PENGALI_BELANJA_BESAR.get(k, 1.0) for k in kategori])
    pasangan = defaultdict(list)
    for a, b, p in PASANGAN:
        pasangan[indeks[a]].append((indeks[b], p))
    jam_biasa = (np.array(list(G.POLA_JAM)), np.array(list(G.POLA_JAM.values()), dtype=float))
    jam_ramadan = (np.array(list(POLA_JAM_RAMADAN)), np.array(list(POLA_JAM_RAMADAN.values()), dtype=float))

    total_hari = (selesai - MULAI).days
    baris: list[list] = []
    hari = MULAI
    while hari <= selesai:
        t = (hari - MULAI).days / total_hari
        fase = fase_event(hari)
        efek = EFEK.get(fase, {"pengunjung": 1.0, "produk": {}})
        bobot = bobot_dasar.copy()
        for s, f in efek["produk"].items():
            bobot[indeks[s]] *= f
        p_qris = 0.10 + 0.25 * t
        jam, p_jam = jam_ramadan if fase in ("ramadan_awal", "ramadan_akhir") else jam_biasa
        p_jam = p_jam / p_jam.sum()

        for kode, (nota_awal, tren) in NOTA.items():
            cfg = G.CABANG[kode]
            b = bobot * [cfg["kategori"].get(k, 1.0) for k in kategori]
            for s, f in cfg.get("sku", {}).items():
                b[indeks[s]] *= f
            p_biasa = b / b.sum()
            p_besar = b * pengali_besar / (b * pengali_besar).sum()
            rata = (nota_awal * (1 + tren * t) * G.POLA_HARI[hari.weekday()] * G.faktor_gajian(hari)
                    * efek["pengunjung"] * rng.lognormal(0, 0.06))
            n_nota = rng.poisson(rata)
            detik = np.sort(rng.choice(jam, n_nota, p=p_jam) * 3600 + rng.integers(0, 3600, n_nota))
            nama_kasir = [k for k, _ in G.KASIR[kode]]
            p_kasir = [p for _, p in G.KASIR[kode]]
            for d in detik:
                besar = rng.random() < G.PELUANG_BELANJA_BESAR * G.faktor_gajian(hari)
                n_item = min(3 + rng.poisson(2.0) if besar else 1 + rng.poisson(0.6), len(sku))
                pilih = list(rng.choice(len(sku), n_item, replace=False, p=p_besar if besar else p_biasa))
                for a in list(pilih):              # pasangan barang: satu putaran, tidak berantai
                    for bb, p in pasangan.get(a, []):
                        if bb not in pilih and rng.random() < p:
                            pilih.append(bb)
                metode = rng.choice(["tunai", "qris", "transfer"], p=[0.96 - p_qris, p_qris, 0.04])
                kasir = rng.choice(nama_kasir, p=p_kasir)
                waktu = datetime(hari.year, hari.month, hari.day, tzinfo=G.WIB) + timedelta(seconds=int(d))
                trx = str(uuid.UUID(bytes=rng.bytes(16), version=4))
                for i in pilih:
                    qty = 1 + int(rng.poisson(qty_tambahan[i]))
                    baris.append([trx, G.waktu_iso(waktu), metode, kasir_id[kasir], kasir, kode, "", "",
                                  produk_id[i], sku[i], produk[i][1], kategori[i], int(harga[i]), qty,
                                  int(harga[i]) * qty])
        hari += timedelta(days=1)
    return baris, produk_id


def tulis(baris: list[list], produk: list[tuple], produk_id: list[str], selesai: date, rng: np.random.Generator):
    kolom = ["transaction_id", "occurred_at", "payment_method", "cashier_id", "cashier_name", "branch",
             "cancelled_at", "cancelled_by", "product_id", "sku", "product_name", "category", "unit_price", "qty",
             "subtotal"]
    with gzip.GzipFile(FOLDER / "transaksi.csv.gz", "wb", compresslevel=9, mtime=0) as gz, \
            io.TextIOWrapper(gz, encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(kolom)
        w.writerows(baris)

    # Stok akhir = rata-rata terjual per hari (28 hari terakhir) x 5-40 hari persediaan, seperti ../dummy
    batas = (selesai - timedelta(days=27)).isoformat()
    terjual = Counter()
    for b in baris:
        if b[1][:10] >= batas:
            terjual[(b[9], b[5])] += b[13]
    diperbarui = G.waktu_iso(datetime(selesai.year, selesai.month, selesai.day, 21, 0, tzinfo=G.WIB))
    with open(FOLDER / "produk.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "sku", "name", "category", "unit", "price", "stock", "stock_alfiamart1", "stock_alfiamart2",
                    "is_active", "updated_at"])
        for p, pid in sorted(zip(produk, produk_id), key=lambda x: x[0][1].lower()):
            stok = [int(round(terjual[(p[0], k)] / 28 * float(np.clip(rng.lognormal(np.log(14), 0.45), 5, 40))))
                    for k in ("alfiamart1", "alfiamart2")]
            w.writerow([pid, p[0], p[1], p[2], p[3], p[4], sum(stok), stok[0], stok[1], "true", diperbarui])

    with open(FOLDER / "kalender_event.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["event", "tahun", "mulai", "selesai", "keterangan"])
        for th, (awal, lebaran) in RAMADAN.items():
            w.writerow(["ramadan_awal", th, awal, lebaran - timedelta(days=11), "1 Ramadan s.d. H-11 Idulfitri"])
            w.writerow(["ramadan_akhir", th, lebaran - timedelta(days=10), lebaran - timedelta(days=1),
                        "H-10 s.d. H-1 Idulfitri"])
            w.writerow(["lebaran", th, lebaran, lebaran + timedelta(days=2), "Idulfitri s.d. H+2"])
            w.writerow(["pasca_lebaran", th, lebaran + timedelta(days=3), lebaran + timedelta(days=7), "H+3 s.d. H+7"])
        for th, tgl in IDULADHA.items():
            w.writerow(["iduladha", th, tgl - timedelta(days=3), tgl,
                        "H-3 s.d. hari H" + (" (tanggal 2026 masih perkiraan)" if th == 2026 else "")])
        for th in (2023, 2024, 2025):   # tahun = tahun Natal
            w.writerow(["natal_tahun_baru", th, date(th, 12, 20), date(th + 1, 1, 1),
                        "20 Des s.d. 1 Jan" + (" (di data hanya 1 Jan 2024)" if th == 2023 else "")])
        if selesai >= date(2026, 12, 20):
            w.writerow(["natal_tahun_baru", 2026, date(2026, 12, 20), selesai, "20 Des s.d. akhir data"])

    nama = {p[0]: p[1] for p in produk}
    kunci = {
        "catatan": "Pola yang SENGAJA dimasukkan ke data simulasi (dikarang untuk demo). Untuk mengecek apakah model "
                   "menemukan pola ini, bukan temuan tentang toko.",
        "pasangan_barang": [{"jika_beli": nama[a], "sku_a": a, "ikut_beli": nama[b], "sku_b": b, "peluang": p}
                            for a, b, p in PASANGAN],
        "efek_event": {fase: {"pengali_pengunjung": e["pengunjung"],
                              "pengali_produk": {f"{nama[s]} ({s})": f for s, f in e["produk"].items()}}
                       for fase, e in EFEK.items()},
        "ramadan": {th: {"mulai": str(a), "idulfitri": str(b)} for th, (a, b) in RAMADAN.items()},
        "iduladha": {th: str(d) for th, d in IDULADHA.items()},
    }
    (FOLDER / "kunci_pola.json").write_text(json.dumps(kunci, ensure_ascii=False, indent=1), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sampai", type=date.fromisoformat, default=SELESAI_BAWAAN, help="tanggal akhir data (YYYY-MM-DD)")
    args = ap.parse_args()

    produk = daftar_produk()
    assert len({p[0] for p in produk}) == len(produk), "SKU ganda"
    rng = np.random.default_rng(SEED)
    baris, produk_id = simulasi(rng, args.sampai, produk)
    tulis(baris, produk, produk_id, args.sampai, rng)

    nota = Counter(b[0] for b in baris)
    hari = (args.sampai - MULAI).days + 1
    print(f"Periode {MULAI} s.d. {args.sampai} ({hari} hari), {len(produk)} produk")
    print(f"{len(baris):,} baris item, {len(nota):,} nota, rata-rata {len(baris) / len(nota):.2f} item per nota")
    for nama in ("transaksi.csv.gz", "produk.csv", "kalender_event.csv", "kunci_pola.json"):
        print(f"  {nama}: {(FOLDER / nama).stat().st_size / 1024:,.0f} KB")


if __name__ == "__main__":
    main()
