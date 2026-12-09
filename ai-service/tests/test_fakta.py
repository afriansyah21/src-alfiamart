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
    ambil_fakta_penjualan, ambil_fakta_perubahan_harga, fakta_penjualan, fakta_perubahan_harga,
)
from app.periods import WIB
from tests.data_uji import (
    BERAS, GULA, HARGA_8_DES, KOPI, MIE, NOW, PENJUALAN_7_DES, PENJUALAN_8_DES, TELUR, item, riwayat,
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
