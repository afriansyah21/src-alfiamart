"""Tes pengambil entitas (app/entities.py). Tidak butuh model atau library tambahan."""
import pytest

from app.entities import ada_nominal_harga, extract_entities, terbilang_ke_angka

PRODUK = ["gula", "gula pasir", "beras", "beras 5 kg", "aqua 600ml", "telur ayam", "minyak goreng 2 liter"]


@pytest.mark.parametrize("pesan, harga", [
    ("ganti hrg gula jd 18rb", 18000),
    ("ubah harga gula jadi Rp18.000", 18000),
    ("ubah harga gula jadi rp 18.000", 18000),
    ("ubah harga gula jadi 18.000", 18000),
    ("ubah harga gula jadi 18000", 18000),
    ("ubah harga gula jadi 18 ribu", 18000),
    ("ubah harga gula jadi 18k", 18000),
    ("ubah harga gula jadi 18,5rb", 18500),
    ("ubah harga gula jadi 18.5rb", 18500),
    ("ganti harga gula ke 500", 500),
    ("mulai sekarang gula dijual delapan belas ribu lima ratus", 18500),
    ("revisi harga telur ayam menjadi 32 ribu", 32000),       # dulu salah terbaca 1000
    ("gula naik jd 5000, tlg ubah", 5000),                     # angka diikuti koma
    ("harga gula dari 17rb jadi 18rb", 18000),                 # harga baru = yang terakhir
])
def test_harga(pesan, harga):
    assert extract_entities(pesan, PRODUK).harga == harga


@pytest.mark.parametrize("pesan", [
    "5 produk terlaris minggu ini apa aja",    # angka pendek tanpa rb/Rp bukan harga
    "lima produk terlaris apa",                # kata bilangan tanpa ratus/ribu bukan harga
    "harga beras 5 kg berapa",                 # angka di nama produk bukan harga
    "stok aqua 600ml di cabang 2 sisa brp",
    "omzet 7 hari terakhir brp",
])
def test_bukan_harga(pesan):
    assert extract_entities(pesan, PRODUK).harga is None


@pytest.mark.parametrize("pesan", [
    "ubah harga gula jadi Rp18,500",            # dulu terbaca Rp18; sekarang sama dengan "18,500" (tidak dikenali)
    "ubah harga gula jadi rp 18,500",
    "ubah harga gula jadi 18,500",
    "ubah harga gula jadi Rp18,5",
    "ubah harga gula jadi Rp18.000,00",         # dulu ValueError (error 500)
    "harga gula dari Rp17.000 jadi Rp18,500",   # harga terakhir tidak dikenali: bukan harga lama Rp17.000
])
def test_harga_rp_dengan_koma_tidak_dikenali(pesan):
    assert extract_entities(pesan, PRODUK).harga is None


@pytest.mark.parametrize("pesan, harga", [
    ("ubah harga gula jadi Rp18,5rb", 18500),   # koma desimal diikuti rb, sama dengan "18,5rb"
    ("ubah harga gula jadi rp18rb", 18000),      # dulu terbaca Rp18
    ("ubah harga gula jadi Rp1,5jt", 1500000),
    ("ubah harga gula jadi Rp18.500", 18500),
    ("ubah harga gula jadi Rp 1.250.000", 1250000),
    ("ubah harga gula jadi Rp18.000,-", 18000),
    ("harga gula dari Rp18,500 jadi 19rb", 19000),
])
def test_harga_rp(pesan, harga):
    assert extract_entities(pesan, PRODUK).harga == harga


@pytest.mark.parametrize("pesan", [
    "dari 17.000 jadi 18,500",                   # dulu terbaca 17000 (harga lama)
    "harga gula dari 17.000 menjadi 18,500",
    "ganti harga gula dari 17rb jd 18,5",
    "harga gula dijadikan 18,500",
    "dari 17.000 jadi 18",                       # angka pendek tanpa rb/ribu bukan harga
    "dari 17.000 jadi 18.000,00",
])
def test_harga_tujuan_tanpa_rp_tidak_dikenali(pesan):
    """Sama dengan versi Rp: harga tujuan setelah "jadi"/"menjadi" yang tidak dikenali = None, bukan harga lama."""
    assert extract_entities(pesan, PRODUK).harga is None


@pytest.mark.parametrize("pesan, harga", [
    ("dari 17.000 jadi 18.500", 18500),
    ("dari 17.000 jadi 18.000,-", 18000),
    ("ganti hrg gula jd 18rb", 18000),
    ("ubah harga gula jadi 18 ribu", 18000),
    ("harga gula jadi 500", 500),
    ("dari 17rb jadi delapan belas ribu", 18000),
    ("harga gula 17.000 jadi 18,500 eh maksudnya 18.500", 18500),   # yang terakhir dikenali
    ("ganti harga gula di cabang 2 jadi 18rb", 18000),
])
def test_harga_tujuan_tetap_dikenali(pesan, harga):
    assert extract_entities(pesan, PRODUK).harga == harga


@pytest.mark.parametrize("pesan, ada", [
    ("cara naikin harga telor jadi 30rb", True),
    ("cara ubah harga gula jadi Rp18,500", True),   # nominal yang tidak dikenali tetap dihitung
    ("dari 17.000 jadi 18,500", True),
    ("ubah harga gula 18.000", True),
    ("cara naikin harga telor", False),
    ("omzet 7 hari terakhir", False),               # angka periode bukan harga
    ("stok gula di cabang 2", False),                # angka cabang bukan harga
    ("5 produk terlaris", False),
])
def test_ada_nominal_harga(pesan, ada):
    assert ada_nominal_harga(pesan) is ada


def test_produk_terpanjang_dicocokkan_dulu():
    assert extract_entities("harga gula pasir berapa", PRODUK).produk == "gula pasir"
    assert extract_entities("harga beras 5 kg berapa", PRODUK).produk == "beras 5 kg"


def test_produk_tidak_dikenal():
    assert extract_entities("harga mie sedaap berapa", PRODUK).produk is None


@pytest.mark.parametrize("pesan, periode", [
    ("omzet kemarin brp", "kemarin"),
    ("omzet kmrn brp", "kemarin"),
    ("omzet bln kmrn brp", "bulan_lalu"),       # "bulan kemarin" disingkat, bukan "kemarin"
    ("omzet minggu lalu", "minggu_lalu"),
    ("omzet 7 hari terakhir", "7_hari_terakhir"),
    ("prediksi penjualan mgg depan", "minggu_depan"),
])
def test_periode(pesan, periode):
    assert extract_entities(pesan, PRODUK).periode == periode


@pytest.mark.parametrize("pesan, cabang", [
    ("stok gula di cabang 2", "alfiamart2"),
    ("stok gula di cab 1", "alfiamart1"),
    ("omzet alfiamart 1 kemarin", "alfiamart1"),
    ("omzet toko 2", "alfiamart2"),
])
def test_cabang(pesan, cabang):
    hasil = extract_entities(pesan, PRODUK)
    assert hasil.cabang == cabang
    assert hasil.harga is None   # angka cabang tidak boleh terbaca sebagai harga


def test_semua_entitas_sekaligus():
    hasil = extract_entities("ganti harga gula pasir di cabang 1 jadi 18rb mulai hari ini", PRODUK)
    assert (hasil.produk, hasil.harga, hasil.cabang, hasil.periode) == ("gula pasir", 18000, "alfiamart1", "hari_ini")


@pytest.mark.parametrize("kata, angka", [
    ("sepuluh ribu", 10000),
    ("seribu lima ratus", 1500),
    ("dua puluh lima ribu", 25000),
    ("seratus dua puluh ribu", 120000),
    ("tujuh ratus lima puluh", 750),
    ("satu juta dua ratus ribu", 1200000),
])
def test_terbilang(kata, angka):
    assert terbilang_ke_angka(kata.split()) == angka
