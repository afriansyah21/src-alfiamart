"""Tes pengaman topik (app/domain_guard.py). Tidak butuh model atau library tambahan."""
import pytest

from app.domain_guard import ada_kata_aplikasi, ada_kata_dagang, lolos_topik


@pytest.mark.parametrize("intent, pesan", [
    ("cek_penjualan", "omzet kemarin brp"),
    ("cek_penjualan", "produk terlaris minggu ini apa"),
    ("cek_penjualan", "berapa osmet pekan lalu?"),            # typo satu huruf tetap dikenali
    ("analisis_bisnis", "kenapa untungnya turun bulan ini"),  # akhiran -nya dibuang
    ("analisis_bisnis", "perlu bikin promo apa besok?"),
    ("tanya_panduan", "gimana cara impor csv?"),
    ("tanya_panduan", "status gagal di kasir artinya apa"),
    ("tanya_panduan", "cara ubah harga gimana?"),
    ("tanya_panduan", "kenapa cuma perubahan terakhir yang bisa dibatalin"),
])
def test_pertanyaan_toko_lolos(intent, pesan):
    assert lolos_topik(intent, pesan)


@pytest.mark.parametrize("intent, pesan", [
    ("cek_penjualan", "kapan libur nasional berikutnya?"),
    ("analisis_bisnis", "kenapa langit sore warnanya oranye?"),
    ("tanya_panduan", "gimana cara memperbaiki keran bocor?"),
    ("tanya_panduan", "bantu susun jadwal olahraga mingguan"),
])
def test_pertanyaan_luar_toko_ditolak(intent, pesan):
    assert not lolos_topik(intent, pesan)


@pytest.mark.parametrize("intent", ["ubah_harga", "di_luar_konteks", "tanya_produk"])
def test_intent_lain_tidak_dijaga_di_sini(intent):
    assert lolos_topik(intent, "kalimat tanpa kata khas apa pun")


def test_kata_pendek_tidak_dianggap_typo():
    assert not ada_kata_dagang("jam tujuh")         # "jam" tidak dianggap mirip kata dagang mana pun
    assert ada_kata_aplikasi("aplikaisnya lemot")    # tukar dua huruf + akhiran -nya
