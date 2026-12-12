"""Membuat data SIMULASI untuk demo aplikasi (kartu ringkasan dan chat penjualan).

Versi kecil dari ../dummy/buat_data_dummy.py. Produk, SKU, harga awal, kasir, pola hari, pola jam, efek gajian, dan stok
yang sengaja dibuat menipis diambil langsung dari script itu, jadi SKU dijamin sama. Yang berbeda:

- Periode: 1 Oktober 2026 sampai sehari sebelum demo (bawaan 21 Desember 2026, demo 22 Desember 2026), supaya
  "minggu ini" dan "bulan ini" terisi saat demo. "Hari ini" terisi oleh transaksi yang dibuat saat demo.
- Volume sekitar seperempatnya (50 dan 35 nota per hari), jadi satu bulan sekitar 5.000 baris item. Layanan AI
  mengambil /export/transactions per halaman 5.000 baris dengan anggaran total 5 detik.
- Perubahan harga digeser ke 7 hari terakhir sebelum demo. Perubahan yang sama dimasukkan lewat dasbor aplikasi,
  supaya kartu perubahan harga terisi dan harga katalog cocok dengan transaksi terbaru.
- Nama dan satuan produk mengikuti laporan stok asli toko (NAMA_ASLI di bawah, permintaan Septian 12 Des 2026).
  SKU, kategori, harga, dan pola penjualan tetap dari data analisis, jadi semua angka sama dengan sebelumnya.

Data analisis di ../dummy/ tidak berubah: hasil script ini ditulis ke folder ini sendiri.

Jalankan:  python buat_data_demo.py                      (sampai 21 Desember 2026)
           python buat_data_demo.py --sampai 2026-12-28  (bila tanggal demo bergeser)
Hasilnya selalu sama untuk tanggal yang sama karena memakai seed tetap.
"""
from __future__ import annotations

import argparse
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np

FOLDER = Path(__file__).resolve().parent
sys.path.insert(0, str(FOLDER.parent / "dummy"))
import buat_data_dummy as G  # noqa: E402

MULAI = date(2026, 10, 1)
SELESAI = date(2026, 12, 21)        # sehari sebelum demo 22 Desember 2026
BATAS_BARIS_PER_HALAMAN = 5000      # ai-service/app/data_client.py: BATAS_PER_HALAMAN

# Nota per hari di awal periode dan tambahan tren sampai akhir periode. Tren dikecilkan sebanding dengan periode yang
# lebih pendek (12 minggu, bukan 26 minggu). Pengali kategori dan SKU per cabang tetap dari data analisis.
NOTA_TREN = {"alfiamart1": (50, 0.03), "alfiamart2": (35, 0.08)}

# Perubahan harga yang sama dengan data analisis (SKU, harga baru, elastisitas), tetapi tanggal berlakunya dihitung
# mundur dari hari terakhir data: 0 = hari terakhir, -7 = seminggu sebelumnya. Harga baru berlaku sejak toko buka di
# tanggal itu; di riwayat_harga.csv tercatat diubah owner malam sebelumnya pukul 21.30.
PERUBAHAN_HARGA_MUNDUR = [
    (-7, "MNY-1L", 19000, -1.4),
    (-5, "TLR-1KG", 31000, -1.2),
    (-4, "GLA-1KG", 18000, -0.8),
    (-3, "RKK-A", 25000, -0.3),
    (-2, "BRS-5KG", 70000, -0.6),
    (-1, "TLR-1KG", 30000, -1.2),
    (0, "KPI-SCT", 2500, -0.9),
]


# Nama dan satuan produk persis seperti di laporan stok asli toko (cetakan 9 Des 2026), dipilih yang ukurannya cocok
# dengan produk simulasi. Yang diambil hanya nama dan satuan: harga beli, stok, dan angka penjualan asli tidak dipakai
# (data asli tetap di laptop, lihat data-science/.gitignore). Kategori tetap buatan sendiri karena kolom kategori di
# laporan asli isinya sama semua ("ACS"). Harga jual tetap harga simulasi, karena laporan asli tidak memuat harga jual.
NAMA_ASLI = {
    "BRS-5KG": ("BERAS SANIA 5KG", "PCS"),
    "MNY-1L": ("MINYAK GORENG MITRA 1L", "PCS"),
    "GLA-1KG": ("GULA PASIR KUNING", "PCS"),
    "TLR-1KG": ("TELOR", "PCS"),
    "MIE-GRG": ("Indomie Goreng", "PCS"),
    "KPI-SCT": ("Indocafe Coffeemix", "PCS"),
    "TEH-BTL": ("Teh Botol Sosro Original 350ml", "PCS"),
    "SBN-BTG": ("LIFEBUOY LEMON FRESH 110GR", "PCS"),
    "RKK-A": ("Magnum Filter Black 12", "PCS"),
    "RKK-B": ("Sampoerna Mild 16", "PCS"),
    "SGR-250": ("Bendera Coklat KLG", "PCS"),
    "SBN-CAIR": ("MAMA LEMON 920 ML", "PCS"),
    "MIE-KUA": ("INDOMIE SOTO MIE 70G", "PCS"),
    "AIR-600": ("LE MINERALE 600ML", "PCS"),
    "SHP-SCT": ("clear mentol 9 ml", "PCS"),
    "MNY-2L": ("SUNCO MINYAK GORENG 2L", "PCS"),
    "GAS-3KG": ("GAS MELON 3 KG", "PCS"),
    "GLN-19L": ("PURELIFE GALON 15L", "PCS"),
    "DTG-BBK": ("DAIA LEMON 190GR", "PCS"),
    "PST-GG": ("PEPSODENT WHITE 115GR", "PCS"),
    "SSU-400": ("SGM Ananda 0-6bln 400gr", "PCS"),
    "TPG-1KG": ("segitigabiru terigu 1kg", "PCS"),
    "GRM-250": ("GARAM REFINA 250 GR", "PCS"),
    "KCP-BTL": ("KECAP BANGO 210ML PCH", "PCS"),
    "SAS-BTL": ("INDOFOOD SAMBAL PEDAS 140 ML", "PCS"),
    "ROT-TWR": ("ROTI BURGER 6s", "PCS"),
    "MRG-200": ("BLUE BAND SERBAGUNA 200GR", "PCS"),
    "BSK-PCS": ("Crispy Crackers 225g", "PCS"),
}


def pasang_parameter(mulai: date, selesai: date) -> list[tuple]:
    """Mengganti parameter modul data analisis untuk run ini saja (tidak mengubah file-nya).

    Fungsi simulasi, stok_akhir, dan tulis di buat_data_dummy.py membaca variabel modul itu saat dipanggil.
    """
    assert set(NAMA_ASLI) == {p[0] for p in G.PRODUK}, "NAMA_ASLI harus memuat tepat semua SKU di daftar produk"
    # (sku, nama, kategori, satuan, harga awal, bobot, qty tambahan): hanya nama dan satuan yang diganti
    G.PRODUK = [(p[0], NAMA_ASLI[p[0]][0], p[2], NAMA_ASLI[p[0]][1], *p[4:]) for p in G.PRODUK]
    sku_ada = {p[0] for p in G.PRODUK}
    perubahan = [(selesai + timedelta(days=h), s, baru, e) for h, s, baru, e in PERUBAHAN_HARGA_MUNDUR]
    assert all(s in sku_ada for _, s, _, _ in perubahan), "SKU perubahan harga tidak ada di daftar produk"
    assert mulai < perubahan[0][0], "periode terlalu pendek untuk perubahan harga"
    G.MULAI, G.SELESAI = mulai, selesai
    G.PERUBAHAN_HARGA = perubahan
    G.CABANG = {kode: {**cfg, "nota": NOTA_TREN[kode][0], "tren": NOTA_TREN[kode][1]} for kode, cfg in G.CABANG.items()}
    return perubahan


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--mulai", type=date.fromisoformat, default=MULAI, help="tanggal pertama (YYYY-MM-DD)")
    parser.add_argument("--sampai", type=date.fromisoformat, default=SELESAI,
                        help="tanggal terakhir, biasanya sehari sebelum demo (YYYY-MM-DD)")
    arg = parser.parse_args()

    perubahan = pasang_parameter(arg.mulai, arg.sampai)
    rng = np.random.default_rng(G.SEED)
    baris, produk_id = G.simulasi(rng)
    stok = G.stok_akhir(baris, rng)
    G.tulis(baris, produk_id, stok, FOLDER)

    hari = (arg.sampai - arg.mulai).days + 1
    nota: dict[str, list] = {}
    per_bulan: dict[str, int] = {}
    for b in baris:
        n = nota.setdefault(b[0], [b[5], 0])
        n[1] += b[14]
        per_bulan[b[1][:7]] = per_bulan.get(b[1][:7], 0) + 1
    total = np.array([n[1] for n in nota.values()])
    print(f"Periode {arg.mulai} s.d. {arg.sampai} ({hari} hari), {len(G.PRODUK)} produk")
    print(f"{len(baris):,} baris item, {len(nota):,} nota, rata-rata {len(baris) / hari:.0f} baris per hari")
    for kode in G.CABANG:
        print(f"  {kode}: rata-rata {sum(1 for v in nota.values() if v[0] == kode) / hari:.0f} nota per hari")
    print(f"Per nota: rata-rata Rp{total.mean():,.0f}, median Rp{np.median(total):,.0f}")
    print("Baris item per bulan:")
    for bulan, n in sorted(per_bulan.items()):
        tanda = "" if n <= BATAS_BARIS_PER_HALAMAN else f"  <- lebih dari {BATAS_BARIS_PER_HALAMAN} (2 halaman)"
        print(f"  {bulan}: {n:,}{tanda}")
    print("Perubahan harga (masukkan juga lewat dasbor aplikasi):")
    harga = {p[0]: p[4] for p in G.PRODUK}
    nama = {p[0]: p[1] for p in G.PRODUK}
    for tgl, s, baru, _ in perubahan:
        print(f"  berlaku {tgl}  {s:<8} {nama[s]:<24} Rp{harga[s]:,} -> Rp{baru:,}")
        harga[s] = baru


if __name__ == "__main__":
    main()
