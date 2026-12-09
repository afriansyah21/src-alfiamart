"""Membuat data penjualan SIMULASI untuk notebook analisis dan dasbor Streamlit SRC Alfiamart.

Data ini BUKAN penjualan asli. Semua pola di dalamnya (hari ramai, efek gajian, tren, efek kenaikan harga)
sengaja dimasukkan lewat parameter di bawah. Analisis atas data ini hanya membuktikan bahwa cara hitungnya benar,
bukan menghasilkan temuan tentang toko.

Format kolom sama persis dengan endpoint export backend (backend/src/routes/exports.js), jadi dasbor bisa
langsung memakai data asli tanpa mengubah kode:
- produk.csv          = GET /export/products
- transaksi.csv.gz    = GET /export/transactions (satu baris per item; transaksi batal tidak ikut)
- riwayat_harga.csv   = GET /export/price-history

Kalibrasi ke laporan kasir asli 9 Oktober 2026 (data/clean/penjualan_2026-10-09.csv):
sekitar 216 nota per hari, rata-rata Rp31.500 per nota, median sekitar Rp21.000.

Jalankan dari folder mana saja:  python buat_data_dummy.py
Hasilnya selalu sama karena memakai seed tetap.
"""
from __future__ import annotations

import csv
import gzip
import io
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np

FOLDER = Path(__file__).resolve().parent
WIB = timezone(timedelta(hours=7))
SEED = 2026
MULAI, SELESAI = date(2026, 6, 1), date(2026, 11, 30)
RUANG_NAMA = uuid.UUID("7d3c5a52-1d0e-4c55-9a8a-5a1f0a1c2026")   # agar UUID produk dan kasir selalu sama

# (sku, nama, kategori, satuan, harga awal, bobot dipilih, rata-rata qty tambahan di atas 1)
PRODUK = [
    # 10 produk dari seed aplikasi (backend/scripts/seed.js): SKU, nama, dan harga sama persis
    ("BRS-5KG", "Beras 5 kg", "Sembako", "karung", 68000, 2.2, 0.05),
    ("MNY-1L", "Minyak goreng 1 L", "Sembako", "botol", 18000, 6.0, 0.25),
    ("GLA-1KG", "Gula pasir 1 kg", "Sembako", "kg", 17500, 5.0, 0.25),
    ("TLR-1KG", "Telur ayam 1 kg", "Sembako", "kg", 29000, 5.0, 0.15),
    ("MIE-GRG", "Mi instan goreng", "Makanan", "pcs", 3500, 12.0, 1.0),
    ("KPI-SCT", "Kopi sachet", "Minuman", "pcs", 2000, 14.0, 1.5),
    ("TEH-BTL", "Teh botol 450 ml", "Minuman", "botol", 5000, 7.0, 0.3),
    ("SBN-BTG", "Sabun mandi batang", "Kebersihan", "pcs", 4500, 3.0, 0.5),
    ("RKK-A", "Rokok contoh A (12 batang)", "Rokok", "bungkus", 24000, 9.0, 0.15),
    ("RKK-B", "Rokok contoh B (16 batang)", "Rokok", "bungkus", 32000, 6.0, 0.1),
    # 2 produk dari contoh impor aplikasi (frontend/public/contoh-impor.csv)
    ("SGR-250", "Susu kental manis 250 g", "Minuman", "kaleng", 12500, 2.5, 0.3),
    ("SBN-CAIR", "Sabun cuci piring 800 ml", "Kebersihan", "pouch", 16500, 1.5, 0.05),
    # Produk tambahan dari daftar produk dataset intent, nama dibuat generik tanpa merek
    ("MIE-KUA", "Mi instan kuah", "Makanan", "pcs", 3200, 7.0, 0.9),
    ("AIR-600", "Air mineral 600 ml", "Minuman", "botol", 4000, 8.0, 0.6),
    ("SHP-SCT", "Sampo sachet", "Kebersihan", "pcs", 1000, 6.0, 1.2),
    ("MNY-2L", "Minyak goreng 2 L", "Sembako", "pouch", 35500, 2.5, 0.05),
    ("GAS-3KG", "Gas elpiji 3 kg", "Rumah Tangga", "tabung", 22000, 3.0, 0.05),
    ("GLN-19L", "Isi ulang air galon 19 L", "Minuman", "galon", 22000, 3.0, 0.1),
    ("DTG-BBK", "Deterjen bubuk 250 g", "Kebersihan", "bungkus", 5000, 3.5, 0.3),
    ("PST-GG", "Pasta gigi 120 g", "Kebersihan", "pcs", 12000, 1.5, 0.05),
    ("SSU-400", "Susu bubuk 400 g", "Minuman", "kotak", 45000, 0.5, 0.0),
    ("TPG-1KG", "Tepung terigu 1 kg", "Sembako", "kg", 13000, 2.0, 0.2),
    ("GRM-250", "Garam 250 g", "Bumbu", "bungkus", 4000, 1.5, 0.05),
    ("KCP-BTL", "Kecap manis 520 ml", "Bumbu", "botol", 10000, 1.5, 0.05),
    ("SAS-BTL", "Saus sambal 340 ml", "Bumbu", "botol", 9000, 0.6, 0.0),
    ("ROT-TWR", "Roti tawar", "Makanan", "bungkus", 16000, 1.5, 0.05),
    ("MRG-200", "Margarin 200 g", "Sembako", "bungkus", 9000, 0.4, 0.0),
    ("BSK-PCS", "Biskuit kemasan", "Makanan", "bungkus", 8000, 3.0, 0.3),
]

# Perubahan harga manual oleh owner: (tanggal, sku, harga baru, elastisitas permintaan).
# Elastisitas -1,2 artinya harga naik 1% -> jumlah terjual turun sekitar 1,2% (pembeli pindah ke toko lain).
PERUBAHAN_HARGA = [
    (date(2026, 7, 20), "MNY-1L", 19000, -1.4),
    (date(2026, 9, 1), "TLR-1KG", 31000, -1.2),
    (date(2026, 9, 15), "GLA-1KG", 18000, -0.8),
    (date(2026, 10, 12), "RKK-A", 25000, -0.3),
    (date(2026, 11, 2), "BRS-5KG", 70000, -0.6),
    (date(2026, 11, 2), "TLR-1KG", 30000, -1.2),
    (date(2026, 11, 9), "KPI-SCT", 2500, -0.9),
]

CABANG = {
    # rata-rata nota per hari di awal periode, tambahan tren sampai akhir periode, pengali bobot per kategori
    "alfiamart1": dict(nota=200, tren=0.06, kategori={"Sembako": 1.1}),
    "alfiamart2": dict(nota=135, tren=0.18, kategori={"Rokok": 1.4, "Sembako": 0.85}, sku={"KPI-SCT": 1.2}),
}
KASIR = {"alfiamart1": [("Kasir Alfiamart 1", 0.85), ("Kasir Contoh", 0.15)],
         "alfiamart2": [("Kasir Alfiamart 2", 1.0)]}
OWNER = "Owner Contoh"

POLA_HARI = [0.95, 0.92, 0.94, 0.97, 1.03, 1.13, 1.08]     # Senin..Minggu
POLA_JAM = {6: 2, 7: 6, 8: 7, 9: 5, 10: 4, 11: 4, 12: 5, 13: 5, 14: 4, 15: 4, 16: 5, 17: 7, 18: 8, 19: 7,
            20: 5, 21: 2}
# Hari persediaan yang sengaja dibuat hampir habis / berlebih (produk lain diacak 5-40 hari)
STOK_DIPAKSA = {("TLR-1KG", "alfiamart1"): 1.5, ("GAS-3KG", "alfiamart1"): 0.0, ("KPI-SCT", "alfiamart1"): 2.5,
                ("MNY-1L", "alfiamart2"): 2.0, ("RKK-B", "alfiamart2"): 0.8, ("MIE-GRG", "alfiamart2"): 5.0,
                ("SSU-400", "alfiamart1"): 75.0, ("SSU-400", "alfiamart2"): 80.0, ("MRG-200", "alfiamart1"): 90.0,
                ("SAS-BTL", "alfiamart2"): 70.0}
PELUANG_BELANJA_BESAR = 0.07       # belanja bulanan: banyak sembako sekaligus
PENGALI_BELANJA_BESAR = {"Sembako": 5.0, "Kebersihan": 2.0, "Bumbu": 2.0}


def faktor_gajian(hari: date) -> float:
    """Tanggal muda (25 sampai 2) lebih ramai, tanggal 15-20 sedikit sepi."""
    if hari.day >= 25 or hari.day <= 2:
        return 1.12
    if 15 <= hari.day <= 20:
        return 0.95
    return 1.0


def uuid_tetap(nama: str) -> str:
    return str(uuid.uuid5(RUANG_NAMA, nama))


def waktu_iso(t: datetime) -> str:
    return t.isoformat(timespec="seconds")


def simulasi(rng: np.random.Generator):
    sku = [p[0] for p in PRODUK]
    harga_awal = np.array([p[4] for p in PRODUK], dtype=float)
    bobot_dasar = np.array([p[5] for p in PRODUK], dtype=float)
    qty_tambahan = np.array([p[6] for p in PRODUK], dtype=float)
    kategori = [p[2] for p in PRODUK]
    indeks = {s: i for i, s in enumerate(sku)}
    produk_id = [uuid_tetap(f"produk:{s}") for s in sku]
    kasir_id = {nama: uuid_tetap(f"kasir:{nama}") for daftar in KASIR.values() for nama, _ in daftar}

    jam = np.array(list(POLA_JAM))
    p_jam = np.array(list(POLA_JAM.values()), dtype=float)
    p_jam /= p_jam.sum()
    pengali_besar = np.array([PENGALI_BELANJA_BESAR.get(k, 1.0) for k in kategori])

    total_hari = (SELESAI - MULAI).days
    baris: list[list] = []
    hari = MULAI
    while hari <= SELESAI:
        t = (hari - MULAI).days / total_hari
        harga = harga_awal.copy()
        elastis = np.zeros(len(sku))
        for tgl, s, baru, e in PERUBAHAN_HARGA:
            if tgl <= hari:
                harga[indeks[s]] = baru
                elastis[indeks[s]] = e
        faktor_harga = (harga / harga_awal) ** elastis
        p_qris = 0.22 + 0.10 * t

        for kode, cfg in CABANG.items():
            bobot = bobot_dasar * faktor_harga
            bobot *= [cfg["kategori"].get(k, 1.0) for k in kategori]
            for s, f in cfg.get("sku", {}).items():
                bobot[indeks[s]] *= f
            p_biasa = bobot / bobot.sum()
            p_besar = bobot * pengali_besar / (bobot * pengali_besar).sum()

            rata = (cfg["nota"] * (1 + cfg["tren"] * t) * POLA_HARI[hari.weekday()] * faktor_gajian(hari)
                    * rng.lognormal(0, 0.06))
            n_nota = rng.poisson(rata)
            detik = np.sort(rng.choice(jam, n_nota, p=p_jam) * 3600 + rng.integers(0, 3600, n_nota))
            nama_kasir = [k for k, _ in KASIR[kode]]
            p_kasir = [p for _, p in KASIR[kode]]
            for d in detik:
                besar = rng.random() < PELUANG_BELANJA_BESAR * faktor_gajian(hari)
                n_item = 3 + rng.poisson(2.0) if besar else 1 + rng.poisson(0.55)
                n_item = min(n_item, len(sku))
                pilih = rng.choice(len(sku), n_item, replace=False, p=p_besar if besar else p_biasa)
                metode = rng.choice(["tunai", "qris", "transfer"], p=[0.96 - p_qris, p_qris, 0.04])
                kasir = rng.choice(nama_kasir, p=p_kasir)
                waktu = datetime(hari.year, hari.month, hari.day, tzinfo=WIB) + timedelta(seconds=int(d))
                trx = str(uuid.UUID(bytes=rng.bytes(16), version=4))
                for i in pilih:
                    qty = 1 + int(rng.poisson(qty_tambahan[i]))
                    baris.append([trx, waktu_iso(waktu), metode, kasir_id[kasir], kasir, kode, "", "",
                                  produk_id[i], sku[i], PRODUK[i][1], kategori[i], int(harga[i]), qty,
                                  int(harga[i]) * qty])
        hari += timedelta(days=1)
    return baris, produk_id


def stok_akhir(baris: list[list], rng: np.random.Generator) -> dict[tuple[str, str], int]:
    """Posisi stok saat ini = rata-rata terjual per hari (28 hari terakhir) x hari persediaan.

    Aplikasi tidak menyimpan riwayat stok, jadi yang dibuat hanya posisi stok terakhir seperti /export/products.
    Beberapa produk sengaja dibuat hampir habis atau berlebih (STOK_DIPAKSA) supaya halaman stok punya contoh.
    """
    batas = (SELESAI - timedelta(days=27)).isoformat()
    terjual: dict[tuple[str, str], int] = {}
    for b in baris:
        if b[1][:10] >= batas:
            terjual[(b[9], b[5])] = terjual.get((b[9], b[5]), 0) + b[13]
    stok = {}
    for p in PRODUK:
        for kode in CABANG:
            per_hari = terjual.get((p[0], kode), 0) / 28
            hari_persediaan = STOK_DIPAKSA.get((p[0], kode), float(np.clip(rng.lognormal(np.log(14), 0.45), 5, 40)))
            stok[(p[0], kode)] = int(round(per_hari * hari_persediaan))
    return stok


def tulis(baris: list[list], produk_id: list[str], stok: dict, folder: Path) -> None:
    kolom_trx = ["transaction_id", "occurred_at", "payment_method", "cashier_id", "cashier_name", "branch",
                 "cancelled_at", "cancelled_by", "product_id", "sku", "product_name", "category", "unit_price",
                 "qty", "subtotal"]
    # mtime=0 supaya isi file gzip identik setiap kali dibuat ulang (git tidak melihatnya sebagai perubahan)
    with gzip.GzipFile(folder / "transaksi.csv.gz", "wb", compresslevel=9, mtime=0) as gz,             io.TextIOWrapper(gz, encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(kolom_trx)
        w.writerows(baris)

    harga_kini = {p[0]: p[4] for p in PRODUK}
    for _, s, baru, _ in PERUBAHAN_HARGA:
        harga_kini[s] = baru
    diperbarui = waktu_iso(datetime(SELESAI.year, SELESAI.month, SELESAI.day, 21, 0, tzinfo=WIB))
    with open(folder / "produk.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "sku", "name", "category", "unit", "price", "stock", "stock_alfiamart1",
                    "stock_alfiamart2", "is_active", "updated_at"])
        for p, pid in sorted(zip(PRODUK, produk_id), key=lambda x: x[0][1]):   # export diurutkan menurut nama
            s1, s2 = stok[(p[0], "alfiamart1")], stok[(p[0], "alfiamart2")]
            w.writerow([pid, p[0], p[1], p[2], p[3], harga_kini[p[0]], s1 + s2, s1, s2, "true", diperbarui])

    pid = dict(zip([p[0] for p in PRODUK], produk_id))
    nama = {p[0]: p[1] for p in PRODUK}
    owner_id = uuid_tetap(f"owner:{OWNER}")
    riwayat = []
    impor = waktu_iso(datetime(2026, 5, 31, 20, 0, tzinfo=WIB))
    for p in PRODUK:   # baris pembuatan produk lewat impor, seperti hasil seed
        riwayat.append([p[0], "", p[4], "import", "false", "", impor])
    harga = {p[0]: p[4] for p in PRODUK}
    for tgl, s, baru, _ in PERUBAHAN_HARGA:
        # diubah malam sebelumnya pukul 21.30, jadi harga baru berlaku sejak toko buka di tanggal `tgl`
        waktu = waktu_iso(datetime(tgl.year, tgl.month, tgl.day, tzinfo=WIB) - timedelta(hours=2, minutes=30))
        riwayat.append([s, harga[s], baru, "manual", "false", owner_id, waktu])
        harga[s] = baru
    with open(folder / "riwayat_harga.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "product_id", "sku", "name", "old_price", "new_price", "source", "reverted",
                    "changed_by", "changed_at"])
        for i, (s, lama, baru, sumber, batal, oleh, waktu) in enumerate(riwayat, start=1):
            w.writerow([i, pid[s], s, nama[s], lama, baru, sumber, batal, oleh, waktu])


def main() -> None:
    rng = np.random.default_rng(SEED)
    baris, produk_id = simulasi(rng)
    stok = stok_akhir(baris, rng)
    tulis(baris, produk_id, stok, FOLDER)

    nota: dict[str, list] = {}
    for b in baris:
        n = nota.setdefault(b[0], [b[1][:10], b[5], 0])
        n[2] += b[14]
    total = np.array([n[2] for n in nota.values()])
    hari = (SELESAI - MULAI).days + 1
    print(f"Periode {MULAI} s.d. {SELESAI} ({hari} hari), {len(PRODUK)} produk")
    print(f"{len(baris):,} baris item, {len(nota):,} nota")
    for kode in CABANG:
        n = sum(1 for v in nota.values() if v[1] == kode)
        print(f"  {kode}: rata-rata {n / hari:.0f} nota per hari")
    print(f"Per nota: rata-rata Rp{total.mean():,.0f}, median Rp{np.median(total):,.0f}, "
          f"persentil 90 Rp{np.percentile(total, 90):,.0f}  (asli 9 Okt: Rp31.541 / Rp21.000 / Rp71.750)")
    for nama in ("transaksi.csv.gz", "produk.csv", "riwayat_harga.csv"):
        print(f"  {nama}: {(FOLDER / nama).stat().st_size / 1024:,.0f} KB")


if __name__ == "__main__":
    main()
