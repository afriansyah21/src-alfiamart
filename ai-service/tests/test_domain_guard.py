"""Tes pengaman topik (app/domain_guard.py). Tidak butuh model atau library tambahan."""
import pytest

from app.domain_guard import (
    ada_kata_aplikasi, ada_kata_dagang, ada_kata_hasil_penjualan, ada_penanda_cara, jenis_sapaan, lolos_topik,
)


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


@pytest.mark.parametrize("pesan", [
    "minta link FAQ dong",
    "ada tutorial pakai aplikasi?",
    "bot ini bisa bantu apa aja?",            # "bot" bukan sapaan di sini: tetap kata aplikasi
    "bot, gimana cara impor csv?",            # sapaan dibuang, "impor"/"csv" tetap ada
    "cara masuk ke akun kasir",
    "jawaban cadangan itu maksudnya apa?",
])
def test_panduan_usulan_ds_lolos(pesan):
    assert lolos_topik("tanya_panduan", pesan)


@pytest.mark.parametrize("pesan", [
    "bot, cara masak rendang?",               # "bot" hanya sapaan, "masak" bukan typo "masuk"
    "eh bot cara masak rendang",
    "cara masak rendang?",
])
def test_sapaan_bot_dan_masak_tidak_lolos(pesan):
    assert not lolos_topik("tanya_panduan", pesan)


# ---------- Kata aplikasi baru (uji RAG 18 Des) ----------

@pytest.mark.parametrize("pesan", [
    "kembalian dihitung otomatis nggak?",      # dulu ditolak pengaman topik
    "nomor rekening toko diisi di mana",
    "barcodenya nggak kebaca",
    "bisa scan pakai alat?",
    "cetak ulang bisa?",
    "printer yang cocok apa",
])
def test_kata_aplikasi_baru_lolos(pesan):
    assert lolos_topik("tanya_panduan", pesan)


@pytest.mark.parametrize("pesan", [
    "gimana cara ganti oli motor sendiri?",
    "bantu hitung zakat penghasilan saya",
    "cara main gitar buat pemula gimana?",
])
def test_kata_aplikasi_baru_tidak_meloloskan_luar_toko(pesan):
    assert not lolos_topik("tanya_panduan", pesan)


# ---------- Sapaan dan kata untuk keputusan jalur ----------

@pytest.mark.parametrize("pesan, jenis", [
    ("halo", "sapaan"), ("hai bot!", "sapaan"), ("selamat malam pak", "sapaan"), ("siang min", "sapaan"),
    ("Assalamu'alaikum", "sapaan"), ("p", "sapaan"),
    ("makasih", "terima_kasih"), ("oke makasih", "terima_kasih"), ("thank you kak", "terima_kasih"),
    ("halo makasih ya", "terima_kasih"),        # ada ucapan terima kasih: balasan terima kasih
])
def test_jenis_sapaan(pesan, jenis):
    assert jenis_sapaan(pesan) == jenis


@pytest.mark.parametrize("pesan", [
    "halo, harga gula berapa?", "pagi, omzet kemarin?", "tes 123", "halo bot cek stok", "bot", "oke",
    "selamat pagi semua kak ya", "", "kasih tau omzet",
])
def test_bukan_sapaan(pesan):
    assert jenis_sapaan(pesan) is None


def test_kata_hasil_penjualan_dengan_akhiran_nya():
    assert ada_kata_hasil_penjualan("untungnya kemarin berapa")
    assert ada_kata_hasil_penjualan("RAME nggak?")
    assert not ada_kata_hasil_penjualan("status gagal di kasir artinya apa")


@pytest.mark.parametrize("teks, ada", [
    ("cara ekspor riwayat transaksi", True),
    ("Caranya lihat omzet gimana?", True),       # akhiran -nya
    ("langkah tambah produk baru", True),
    ("langkah-langkah impor csv", True),
    ("langkahnya apa aja", True),
    ("secara keseluruhan penjualan bulan ini", False),   # "secara" bukan "cara"
    ("gimana impor csv?", False),
    ("carai produk gula", False),                # kata utuh saja, tanpa typo
])
def test_ada_penanda_cara(teks, ada):
    assert ada_penanda_cara(teks) is ada


def test_dapet_kata_hasil_penjualan_dapat_tidak():
    assert ada_kata_hasil_penjualan("hari ini dapet berapa?")
    assert not ada_kata_hasil_penjualan("hari ini dapat berapa?")
    assert not ada_kata_hasil_penjualan("struknya dapat dicetak ulang?")
