"""Tes perhitungan periode WIB (sesi 3). Waktu 'sekarang' dibuat tetap supaya hasilnya pasti."""
from datetime import datetime, timedelta, timezone
from typing import get_args

import pytest

from app.periods import WIB, PeriodName, periode_pembanding, resolve_period

# Selasa, 24 November 2026 pukul 06.30 WIB (= 23 November pukul 23.30 UTC)
NOW = datetime(2026, 11, 24, 6, 30, tzinfo=WIB)


def test_kemarin_dihitung_dalam_wib_bukan_utc():
    start, end = resolve_period("kemarin", NOW)
    assert start.isoformat() == "2026-11-23T00:00:00+07:00"
    assert end.isoformat(timespec="milliseconds") == "2026-11-23T23:59:59.999+07:00"


def test_waktu_utc_tetap_dibaca_sebagai_wib():
    now_utc = NOW.astimezone(timezone.utc)  # 23 Nov 23.30 UTC, tapi di WIB sudah 24 Nov
    start, _ = resolve_period("kemarin", now_utc)
    assert start.date().isoformat() == "2026-11-23"


def test_hari_ini_sampai_sekarang():
    start, end = resolve_period("hari_ini", NOW)
    assert start.isoformat() == "2026-11-24T00:00:00+07:00"
    assert end == NOW


def test_7_hari_terakhir_termasuk_hari_ini():
    start, _ = resolve_period("7_hari_terakhir", NOW)
    assert start.date().isoformat() == "2026-11-18"


def test_minggu_dimulai_hari_senin():
    start, _ = resolve_period("minggu_ini", NOW)
    assert start.date().isoformat() == "2026-11-23"  # Senin
    start, end = resolve_period("minggu_lalu", NOW)
    assert start.date().isoformat() == "2026-11-16"
    assert (end + timedelta(milliseconds=1)).date().isoformat() == "2026-11-23"


def test_bulan_lalu_melewati_pergantian_tahun():
    start, end = resolve_period("bulan_lalu", datetime(2027, 1, 10, 12, 0, tzinfo=WIB))
    assert start.isoformat() == "2026-12-01T00:00:00+07:00"
    assert end.date().isoformat() == "2026-12-31"


# ---------- Periode pembanding (persen perubahan omzet) ----------

def _teks(rentang):
    return tuple(w.isoformat(timespec="milliseconds") for w in rentang)


@pytest.mark.parametrize("nama, dari, sampai", [
    # NOW = Selasa 24 November 2026 pukul 06.30 WIB
    ("kemarin", "2026-11-22T00:00:00.000+07:00", "2026-11-22T23:59:59.999+07:00"),
    ("minggu_lalu", "2026-11-09T00:00:00.000+07:00", "2026-11-15T23:59:59.999+07:00"),
    ("bulan_lalu", "2026-09-01T00:00:00.000+07:00", "2026-09-30T23:59:59.999+07:00"),
    ("hari_ini", "2026-11-23T00:00:00.000+07:00", "2026-11-23T06:30:00.000+07:00"),
    ("minggu_ini", "2026-11-16T00:00:00.000+07:00", "2026-11-17T06:30:00.000+07:00"),
    ("7_hari_terakhir", "2026-11-11T00:00:00.000+07:00", "2026-11-17T06:30:00.000+07:00"),
    ("bulan_ini", "2026-10-01T00:00:00.000+07:00", "2026-10-24T06:30:00.000+07:00"),
])
def test_periode_pembanding_ketujuh_periode(nama, dari, sampai):
    assert _teks(periode_pembanding(nama, NOW)) == (dari, sampai)


def test_semua_periode_punya_pembanding_sebelum_periode_utama():
    assert len(get_args(PeriodName)) == 7
    for nama in get_args(PeriodName):
        awal, _ = resolve_period(nama, NOW)
        dari, sampai = periode_pembanding(nama, NOW)
        assert dari < sampai < awal
        assert dari.utcoffset() == sampai.utcoffset() == timedelta(hours=7)


@pytest.mark.parametrize("sekarang, dari, sampai", [
    # 31 Maret: potongan yang sama di Februari dipotong sampai akhir Februari
    (datetime(2027, 3, 31, 10, 0, tzinfo=WIB), "2027-02-01T00:00:00.000+07:00", "2027-02-28T23:59:59.999+07:00"),
    # tahun kabisat: akhir Februari tanggal 29
    (datetime(2028, 3, 31, 10, 0, tzinfo=WIB), "2028-02-01T00:00:00.000+07:00", "2028-02-29T23:59:59.999+07:00"),
    (datetime(2027, 3, 30, 10, 0, tzinfo=WIB), "2027-02-01T00:00:00.000+07:00", "2027-02-28T23:59:59.999+07:00"),
    # 28 Februari dibandingkan dengan 1 sampai 28 Januari pukul yang sama (tidak perlu dipotong)
    (datetime(2027, 2, 28, 10, 0, tzinfo=WIB), "2027-01-01T00:00:00.000+07:00", "2027-01-28T10:00:00.000+07:00"),
    # awal tahun: bulan pembanding Desember tahun lalu
    (datetime(2027, 1, 1, 8, 0, tzinfo=WIB), "2026-12-01T00:00:00.000+07:00", "2026-12-01T08:00:00.000+07:00"),
])
def test_bulan_ini_dibandingkan_dengan_potongan_bulan_lalu(sekarang, dari, sampai):
    assert _teks(periode_pembanding("bulan_ini", sekarang)) == (dari, sampai)


def test_bulan_lalu_pembanding_melewati_pergantian_tahun():
    assert _teks(periode_pembanding("bulan_lalu", datetime(2027, 1, 10, 12, 0, tzinfo=WIB))) == (
        "2026-11-01T00:00:00.000+07:00", "2026-11-30T23:59:59.999+07:00")


def test_pembanding_dihitung_dalam_wib_walau_now_utc():
    assert periode_pembanding("kemarin", NOW.astimezone(timezone.utc)) == periode_pembanding("kemarin", NOW)
