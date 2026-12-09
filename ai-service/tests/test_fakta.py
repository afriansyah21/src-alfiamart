"""Mesin fakta (app/fakta.py) dengan hitungan manual. Angka yang diharapkan ditulis tetap, tidak dihitung ulang dengan
fungsi yang diuji. Data uji 2 dan 3 ada di tests/data_uji.py."""
import asyncio
import logging
import math
import time
from datetime import datetime
from uuid import UUID

import pytest

from app.data_client import DataUnavailable, _baris_perubahan_harga, _item_penjualan
from app.fakta import (
    ambil_fakta_penjualan, ambil_fakta_perubahan_harga, ambil_perbandingan_penjualan, fakta_penjualan,
    fakta_perubahan_harga, perubahan_omzet_cabang, perubahan_qty,
)
from app.periods import WIB
from tests.data_uji import (
    BERAS, GULA, HARGA_8_DES, KOPI, MIE, NOW, PENJUALAN_7_DES, PENJUALAN_7_DES_CABANG, PENJUALAN_8_DES, TELUR, item,
    riwayat,
)

TOLERANSI_S = 0.15


def items(rows):
    return [_item_penjualan(r) for r in rows]


def harga(rows):
    return [_baris_perubahan_harga(r) for r in rows]


# ---------- Penjualan ----------

def test_hitungan_manual_data_uji_2():
    f = fakta_penjualan(items(PENJUALAN_8_DES), items(PENJUALAN_7_DES))
    assert f.transactions == 3
    assert f.total_items == 19
    assert f.revenue == 120000
    assert f.revenue_change_pct == 20.0
    assert f.by_branch["alfiamart1"].revenue == 72500 and f.by_branch["alfiamart1"].total_items == 17
    assert f.by_branch["alfiamart2"].revenue == 47500 and f.by_branch["alfiamart2"].total_items == 2
    assert [(p.name, p.qty) for p in f.top_products] == [
        ("Kopi sachet", 10), ("Mi instan goreng", 5), ("Gula pasir 1 kg", 3), ("Telur ayam 1 kg", 1)]
    assert [p.sku for p in f.top_products] == ["KPI-SCT", "MIE-GRG", "GLA-1KG", "TLR-1KG"]


def test_omzet_pembanding_nol_persen_none():
    assert fakta_penjualan(items(PENJUALAN_8_DES), []).revenue_change_pct is None
    nol = [item(9, "alfiamart1", GULA, 1, 0, 0, tanggal="2026-12-07")]   # ada transaksi, omzet 0
    assert fakta_penjualan(items(PENJUALAN_8_DES), items(nol)).revenue_change_pct is None


def test_pembanding_tidak_ada_persen_none():
    f = fakta_penjualan(items(PENJUALAN_8_DES), None)
    assert f.revenue_change_pct is None and f.revenue == 120000 and f.transactions == 3


def test_persen_turun_dan_nol_negatif_menjadi_nol():
    turun = fakta_penjualan(items(PENJUALAN_7_DES), items(PENJUALAN_8_DES))   # 100.000 dibanding 120.000
    assert turun.revenue_change_pct == -16.7
    hampir_sama = [item(8, "alfiamart1", GULA, 1, 99999, 99999)]             # -0,001% dibulatkan menjadi -0.0
    pct = fakta_penjualan(items(hampir_sama), items(PENJUALAN_7_DES)).revenue_change_pct
    assert pct == 0.0 and math.copysign(1, pct) == 1.0


def test_cabang_tanpa_penjualan_tetap_ada_bernilai_nol():
    f = fakta_penjualan(items([item(1, "alfiamart2", GULA, 1, 17500, 17500)]), None)
    assert f.by_branch["alfiamart1"].revenue == 0 and f.by_branch["alfiamart1"].total_items == 0
    assert f.by_branch["alfiamart2"].revenue == 17500
    kosong = fakta_penjualan([], None)
    assert kosong.transactions == 0 and kosong.top_products == []
    assert set(kosong.by_branch) == {"alfiamart1", "alfiamart2"}


def test_urutan_seri_produk_terlaris():
    """qty sama: omzet lebih besar dulu. qty dan omzet sama: urut nama."""
    rows = [
        item(1, "alfiamart1", KOPI, 3, 2000, 6000),       # qty 3, omzet 6.000
        item(2, "alfiamart1", TELUR, 3, 30000, 90000),    # qty 3, omzet 90.000
        item(3, "alfiamart2", MIE, 2, 3500, 7000, nama="Mi goreng"),
        item(4, "alfiamart2", BERAS, 2, 3500, 7000, nama="Beras curah"),
    ]
    f = fakta_penjualan(items(rows), None)
    assert [p.name for p in f.top_products] == ["Telur ayam 1 kg", "Kopi sachet", "Beras curah", "Mi goreng"]


def test_paling_banyak_lima_produk_terlaris():
    rows = [item(n, "alfiamart1", f"{n:08d}-0000-4000-8000-000000000000", 10 - n, 1000, (10 - n) * 1000)
            for n in range(1, 8)]
    f = fakta_penjualan(items(rows), None)
    assert [p.qty for p in f.top_products] == [9, 8, 7, 6, 5]


def test_nama_produk_berubah_di_tengah_periode_memakai_nama_terbaru():
    rows = [   # sengaja tidak urut waktu: nama tetap dari baris dengan occurred_at terbaru
        item(2, "alfiamart1", KOPI, 4, 2000, 8000, jam="15:00", nama="Kopi sachet 20 g"),
        item(1, "alfiamart1", KOPI, 6, 2000, 12000, jam="08:00", nama="Kopi sachet"),
    ]
    f = fakta_penjualan(items(rows), None)
    assert [(p.name, p.qty) for p in f.top_products] == [("Kopi sachet 20 g", 10)]


# ---------- Perubahan harga ----------

def test_hitungan_manual_data_uji_3():
    f = fakta_perubahan_harga(harga(HARGA_8_DES))
    assert f.changes_count == 2
    assert [(i.name, i.old_price, i.new_price) for i in f.items] == [
        ("Beras 5 kg", None, 68000), ("Gula pasir 1 kg", 17000, 18000)]
    assert f.items[0].changed_at.isoformat() == "2026-12-08T11:00:00+07:00"    # ditulis dalam WIB
    assert f.items[1].changed_at.isoformat() == "2026-12-08T10:00:00+07:00"
    assert f.items[0].changed_at.utcoffset().total_seconds() == 7 * 3600


def test_urutan_baris_dari_waktu_lalu_id_bukan_urutan_masukan():
    rows = list(reversed(HARGA_8_DES))
    assert [(i.name, i.old_price, i.new_price) for i in fakta_perubahan_harga(harga(rows)).items] == [
        ("Beras 5 kg", None, 68000), ("Gula pasir 1 kg", 17000, 18000)]
    # Dua baris dengan waktu sama: id yang lebih kecil dianggap lebih dulu.
    seri = [riwayat(11, GULA, 17500, 19000, "08:00"), riwayat(10, GULA, 17000, 17500, "08:00")]
    [gula] = fakta_perubahan_harga(harga(seri)).items
    assert (gula.old_price, gula.new_price) == (17000, 19000)


def test_lebih_dari_20_produk_dibatasi_20_tetapi_dihitung_semua():
    rows = [riwayat(n, f"{n:08d}-0000-4000-8000-000000000000", 1000, 1500, f"{n // 60 + 8:02d}:{n % 60:02d}")
            for n in range(1, 26)]
    f = fakta_perubahan_harga(harga(rows))
    assert f.changes_count == 25
    assert len(f.items) == 20
    assert f.items[0].name == "Produk 0000" and f.items[0].changed_at.isoformat() == "2026-12-08T08:25:00+07:00"
    assert [i.changed_at for i in f.items] == sorted((i.changed_at for i in f.items), reverse=True)


def test_produk_baru_lalu_diubah_tetap_produk_baru_dengan_harga_terakhir():
    rows = [riwayat(1, BERAS, None, 68000, "08:00"), riwayat(2, BERAS, 68000, 70000, "09:00")]
    [beras] = fakta_perubahan_harga(harga(rows)).items
    assert (beras.old_price, beras.new_price) == (None, 70000)


def test_impor_harga_baru_untuk_produk_lama_tetap_dihitung():
    rows = [riwayat(1, GULA, 17000, 17500, "08:00", source="import")]
    assert fakta_perubahan_harga(harga(rows)).changes_count == 1


# ---------- Ambil data lalu hitung ----------

class SumberTiruan:
    """Sumber data tiruan: item per tanggal awal periode, atau DataUnavailable untuk tanggal yang 'gagal'."""

    def __init__(self, transaksi=None, gagal=(), harga_rows=(), jeda_s=0.0):
        self.transaksi, self.gagal, self.harga_rows, self.jeda_s = transaksi or {}, set(gagal), list(harga_rows), jeda_s
        self.panggilan = []

    async def transactions(self, start, end):
        self.panggilan.append((start, end))
        await asyncio.sleep(self.jeda_s)
        tanggal = start.date().isoformat()
        if tanggal in self.gagal:
            raise DataUnavailable("/export/transactions membalas status 401")
        return items(self.transaksi.get(tanggal, []))

    async def price_changes(self, start, end):
        self.panggilan.append((start, end))
        return harga(self.harga_rows)


def test_ambil_fakta_penjualan_mengambil_periode_utama_dan_pembanding():
    src = SumberTiruan({"2026-12-08": PENJUALAN_8_DES, "2026-12-07": PENJUALAN_7_DES})
    f = asyncio.run(ambil_fakta_penjualan(src, "kemarin", NOW))
    assert f.revenue == 120000 and f.revenue_change_pct == 20.0
    assert [(a.isoformat(timespec="milliseconds"), b.isoformat(timespec="milliseconds")) for a, b in src.panggilan] == [
        ("2026-12-08T00:00:00.000+07:00", "2026-12-08T23:59:59.999+07:00"),
        ("2026-12-07T00:00:00.000+07:00", "2026-12-07T23:59:59.999+07:00"),
    ]


def test_pembanding_gagal_fakta_utama_tetap_ada(caplog):
    caplog.set_level(logging.INFO)
    src = SumberTiruan({"2026-12-08": PENJUALAN_8_DES}, gagal={"2026-12-07"})
    f = asyncio.run(ambil_fakta_penjualan(src, "kemarin", NOW))
    assert f.revenue_change_pct is None
    assert f.transactions == 3 and f.revenue == 120000
    peringatan = [r.getMessage() for r in caplog.records if r.name == "ai-service.fakta" and r.levelno == logging.WARNING]
    assert peringatan == ["fakta penjualan: periode pembanding tidak bisa diambil periode=kemarin "
                          "alasan=/export/transactions membalas status 401"]


def test_periode_utama_gagal_data_tidak_tersedia():
    src = SumberTiruan({"2026-12-07": PENJUALAN_7_DES}, gagal={"2026-12-08"})
    with pytest.raises(DataUnavailable):
        asyncio.run(ambil_fakta_penjualan(src, "kemarin", NOW))


def test_periode_utama_dan_pembanding_diambil_bersamaan():
    """Dua pengambilan masing-masing 0,2 detik selesai dalam sekitar 0,2 detik, bukan 0,4 detik."""
    src = SumberTiruan({"2026-12-08": PENJUALAN_8_DES}, jeda_s=0.2)
    mulai = time.monotonic()
    asyncio.run(ambil_fakta_penjualan(src, "kemarin", NOW))
    assert time.monotonic() - mulai < 0.2 + TOLERANSI_S


def test_log_fakta_hanya_jumlah_baris(caplog):
    caplog.set_level(logging.INFO)
    asyncio.run(ambil_fakta_penjualan(SumberTiruan({"2026-12-08": PENJUALAN_8_DES}), "kemarin", NOW))
    asyncio.run(ambil_fakta_perubahan_harga(SumberTiruan(harga_rows=HARGA_8_DES), "kemarin", NOW))
    pesan = [r.getMessage() for r in caplog.records if r.name == "ai-service.fakta"]
    assert pesan == ["fakta penjualan periode=kemarin baris=5 baris_pembanding=0",
                     "fakta perubahan harga periode=kemarin baris=6"]


def test_ambil_fakta_perubahan_harga_memakai_periode_yang_diminta():
    src = SumberTiruan(harga_rows=HARGA_8_DES)
    f = asyncio.run(ambil_fakta_perubahan_harga(src, "kemarin", NOW))
    assert f.changes_count == 2
    assert src.panggilan == [(datetime(2026, 12, 8, tzinfo=WIB),
                              datetime(2026, 12, 8, 23, 59, 59, 999000, tzinfo=WIB))]


def test_id_produk_disimpan_sebagai_uuid():
    [i] = items([PENJUALAN_8_DES[0]])
    assert i.product_id == UUID(GULA) and isinstance(i.transaction_id, UUID)


# ---------- Perbandingan dua periode (chat penjualan, tugas L6) ----------
# Hitungan manual data uji 4 ada di docstring tests/data_uji.py.

def _qty(daftar):
    return [(q.name, q.qty_lalu, q.qty) for q in daftar]


def test_perbandingan_tanpa_cabang_sama_dengan_fakta_ringkasan():
    src = SumberTiruan({"2026-12-08": PENJUALAN_8_DES, "2026-12-07": PENJUALAN_7_DES_CABANG})
    p = asyncio.run(ambil_perbandingan_penjualan(src, "kemarin", NOW))
    assert p.utama == asyncio.run(ambil_fakta_penjualan(src, "kemarin", NOW))
    assert p.utama.revenue == 120000 and p.utama.revenue_change_pct == 20.0
    assert p.pembanding.revenue == 100000 and p.pembanding.transactions == 2 and p.pembanding.total_items == 16
    assert p.perubahan_cabang == {"alfiamart1": 20.8, "alfiamart2": 18.8}
    assert _qty(p.qty_naik) == [("Kopi sachet", 7, 10), ("Gula pasir 1 kg", 2, 3)]
    assert _qty(p.qty_turun) == [("Mi instan goreng", 6, 5)]           # Telur 1 vs 1: tidak dicantumkan
    assert (p.baris, p.baris_lalu) == (5, 5)
    assert p.periode == (datetime(2026, 12, 8, tzinfo=WIB), datetime(2026, 12, 8, 23, 59, 59, 999000, tzinfo=WIB))
    assert p.periode_lalu == (datetime(2026, 12, 7, tzinfo=WIB),
                              datetime(2026, 12, 7, 23, 59, 59, 999000, tzinfo=WIB))


@pytest.mark.parametrize("cabang, harapan", [
    # (transaksi, item, omzet, persen, omzet pembanding, qty naik, qty turun, baris, baris pembanding)
    ("alfiamart1", (2, 17, 72500, 20.8, 60000, [("Kopi sachet", 2, 10)], [("Mi instan goreng", 6, 5)], 3, 3)),
    ("alfiamart2", (1, 2, 47500, 18.8, 40000, [("Gula pasir 1 kg", 0, 1)], [("Kopi sachet", 5, 0)], 2, 2)),
])
def test_perbandingan_cabang_disaring_di_kedua_periode(cabang, harapan):
    src = SumberTiruan({"2026-12-08": PENJUALAN_8_DES, "2026-12-07": PENJUALAN_7_DES_CABANG})
    p = asyncio.run(ambil_perbandingan_penjualan(src, "kemarin", NOW, cabang))
    trx, jumlah, omzet, pct, omzet_lalu, naik, turun, baris, baris_lalu = harapan
    assert (p.utama.transactions, p.utama.total_items, p.utama.revenue) == (trx, jumlah, omzet)
    assert p.utama.revenue_change_pct == pct and p.pembanding.revenue == omzet_lalu
    assert _qty(p.qty_naik) == naik and _qty(p.qty_turun) == turun
    assert (p.baris, p.baris_lalu) == (baris, baris_lalu)
    lain = "alfiamart2" if cabang == "alfiamart1" else "alfiamart1"
    assert p.utama.by_branch[lain].revenue == 0
    assert p.perubahan_cabang == {cabang: pct, lain: None}             # cabang lain 0 dibanding 0: tidak bisa dihitung


def test_perbandingan_pembanding_gagal(caplog):
    caplog.set_level(logging.INFO)
    src = SumberTiruan({"2026-12-08": PENJUALAN_8_DES}, gagal={"2026-12-07"})
    p = asyncio.run(ambil_perbandingan_penjualan(src, "kemarin", NOW, "alfiamart1"))
    assert p.pembanding is None and p.utama.revenue_change_pct is None and p.utama.revenue == 72500
    assert p.perubahan_cabang == {"alfiamart1": None, "alfiamart2": None}
    assert p.qty_naik == [] and p.qty_turun == [] and p.baris_lalu is None
    pesan = [r.getMessage() for r in caplog.records if r.name == "ai-service.fakta"]
    assert pesan == ["fakta penjualan: periode pembanding tidak bisa diambil periode=kemarin "
                     "alasan=/export/transactions membalas status 401"]   # peringatan sama dengan ringkasan


def test_perbandingan_periode_utama_gagal():
    src = SumberTiruan({"2026-12-07": PENJUALAN_7_DES}, gagal={"2026-12-08"})
    with pytest.raises(DataUnavailable):
        asyncio.run(ambil_perbandingan_penjualan(src, "kemarin", NOW, "alfiamart2"))


def test_perbandingan_kedua_periode_diambil_bersamaan():
    src = SumberTiruan({"2026-12-08": PENJUALAN_8_DES}, jeda_s=0.2)
    mulai = time.monotonic()
    asyncio.run(ambil_perbandingan_penjualan(src, "kemarin", NOW, "alfiamart1"))
    assert time.monotonic() - mulai < 0.2 + TOLERANSI_S
    assert len(src.panggilan) == 2


def test_perbandingan_cabang_tidak_dikenal_ditolak():
    with pytest.raises(ValueError):
        asyncio.run(ambil_perbandingan_penjualan(SumberTiruan(), "kemarin", NOW, "alfiamart3"))


def _produk(n: int) -> str:
    return f"{n:08d}-0000-4000-8000-000000000000"


def test_perubahan_qty_seri_menurut_nama_dan_paling_banyak_dua():
    """Selisih: Beras +4, Arang +4, Cabai +3 | Dodol -3, Fanta -3, Es -2 | Gula 2 vs 2 (tetap).
    Fanta hanya ada di periode pembanding (dihitung 0 di periode utama); Es juga."""
    utama = [item(1, "alfiamart1", _produk(1), 5, 1000, 5000, nama="Beras"),
             item(1, "alfiamart1", _produk(2), 5, 1000, 5000, nama="Arang"),
             item(2, "alfiamart2", _produk(3), 3, 1000, 3000, nama="Cabai"),
             item(2, "alfiamart2", _produk(4), 1, 1000, 1000, nama="Dodol"),
             item(3, "alfiamart1", _produk(7), 2, 1000, 2000, nama="Gula")]
    lalu = [item(4, "alfiamart1", _produk(1), 1, 1000, 1000, tanggal="2026-12-07", nama="Beras"),
            item(4, "alfiamart1", _produk(2), 1, 1000, 1000, tanggal="2026-12-07", nama="Arang"),
            item(5, "alfiamart2", _produk(4), 4, 1000, 4000, tanggal="2026-12-07", nama="Dodol"),
            item(5, "alfiamart2", _produk(5), 2, 1000, 2000, tanggal="2026-12-07", nama="Es"),
            item(6, "alfiamart1", _produk(6), 3, 1000, 3000, tanggal="2026-12-07", nama="Fanta"),
            item(6, "alfiamart1", _produk(7), 2, 1000, 2000, tanggal="2026-12-07", nama="Gula")]
    naik, turun = perubahan_qty(items(utama), items(lalu))
    assert _qty(naik) == [("Arang", 1, 5), ("Beras", 1, 5)]
    assert _qty(turun) == [("Dodol", 4, 1), ("Fanta", 3, 0)]
    assert [q.selisih for q in naik + turun] == [4, 4, -3, -3]


def test_perubahan_qty_kosong_bila_pembanding_tidak_ada():
    assert perubahan_qty(items(PENJUALAN_8_DES), None) == ([], [])


def test_perubahan_qty_nama_dari_baris_terbaru_di_kedua_periode():
    utama = [item(1, "alfiamart1", KOPI, 4, 2000, 8000, jam="15:00", nama="Kopi sachet 20 g")]
    lalu = [item(2, "alfiamart1", KOPI, 1, 2000, 2000, tanggal="2026-12-07", nama="Kopi sachet")]
    [kopi], _ = perubahan_qty(items(utama), items(lalu))
    assert (kopi.name, kopi.sku, kopi.qty_lalu, kopi.qty) == ("Kopi sachet 20 g", "KPI-SCT", 1, 4)


def test_perubahan_omzet_cabang_aturan_sama_dengan_revenue_change_pct():
    utama = fakta_penjualan(items(PENJUALAN_8_DES), None)                     # alfiamart1 72.500, alfiamart2 47.500
    assert perubahan_omzet_cabang(utama, None) == {"alfiamart1": None, "alfiamart2": None}
    hanya_cabang_1 = fakta_penjualan(items([item(9, "alfiamart1", BERAS, 1, 72500, 72500, tanggal="2026-12-07")]), None)
    # alfiamart1 72.500 vs 72.500 = 0,0 (bukan -0,0); alfiamart2 omzet pembanding 0 = None
    hasil = perubahan_omzet_cabang(utama, hanya_cabang_1)
    assert hasil == {"alfiamart1": 0.0, "alfiamart2": None} and math.copysign(1, hasil["alfiamart1"]) == 1.0
    assert perubahan_omzet_cabang(utama, fakta_penjualan(items(PENJUALAN_7_DES), None)) == \
        {"alfiamart1": 6.6, "alfiamart2": 48.4}   # 72.500 vs 68.000 = 6,62; 47.500 vs 32.000 = 48,44
