"""Jawaban chat cek_penjualan dan analisis_bisnis dari data asli (app/jawab_penjualan.py, tugas L6).

Tanpa jaringan dan tanpa Gemini: BackendData memakai httpx.MockTransport (handler_rentang di tests/data_uji.py), dan
LLM memakai tiruan. Waktu "sekarang" tetap 9 Desember 2026 pukul 10.00 WIB (data_uji.NOW): "kemarin" = 8 Desember
(data uji 2), pembandingnya 7 Desember (data uji 4 atau PENJUALAN_7_DES). Angka harapan ditulis tetap dari hitungan
manual di docstring tests/data_uji.py, tidak dihitung ulang dengan fungsi yang diuji.

LLM tiruan dipasang dengan monkeypatch jawab_penjualan.get_llm: chat tidak memakai Depends(get_llm), jadi
app.dependency_overrides (fixture pasang_llm di conftest.py) tidak berlaku untuk jawaban penjualan.
"""
import asyncio
import json
import logging
import re
from pathlib import Path

import httpx
import pytest

import app.chat_flow as chat_flow
import app.jawab_penjualan as jawab
import app.llm_client as llm_client
import app.routers.summaries as summaries
from app.data_client import BackendData, UnavailableData
from app.fakta import ambil_fakta_penjualan, ambil_perbandingan_penjualan
from app.guard import angka_asing
from app.jawab_penjualan import PREDIKSI_REPLY, Bacaan, baca_pesan
from app.llm_client import LLMResult
from app.stub import FALLBACK_NOTE, NO_DATA_REPLY, sample_reply_penjualan
from tests.conftest import KEY, EchoLLM
from tests.data_uji import (
    GULA, KOPI, MIE, NOW, PENJUALAN_7_DES, PENJUALAN_7_DES_CABANG, PENJUALAN_7_DES_TURUN_CABANG_1,
    PENJUALAN_7_DES_TURUN_CABANG_2, PENJUALAN_8_DES, TELUR, handler_rentang, item,
)
from tests.test_ringkasan_backend import _komponen_terpakai

SESSION = "5b1d7e20-3c4f-4a6b-8d9e-0f1a2b3c4d5e"
LLM_GAGAL = LLMResult(None, "kuota", 0.1)
GAGAL_401 = httpx.Response(401, json={"success": False})

DATA_2 = PENJUALAN_8_DES + PENJUALAN_7_DES                 # pembanding 100.000, semua di alfiamart1 dan alfiamart2
DATA_CABANG = PENJUALAN_8_DES + PENJUALAN_7_DES_CABANG     # pembanding alfiamart1 60.000, alfiamart2 40.000

# ---------- Harapan (hitungan manual) ----------

TEMPLATE_KEMARIN = ("Kemarin (8 Desember 2026) ada 3 transaksi dengan 19 item terjual, omzet Rp120.000, naik 20,0% "
                    "dibanding periode sebelumnya. Alfiamart 1 Rp72.500 dan Alfiamart 2 Rp47.500. "
                    "Terlaris: Kopi sachet (10 terjual).")
TEMPLATE_CABANG_2 = ("Kemarin (8 Desember 2026) di Alfiamart 2 ada 1 transaksi dengan 2 item terjual, omzet Rp47.500, "
                     "naik 18,8% dibanding periode sebelumnya. Terlaris: Telur ayam 1 kg (1 terjual) dan "
                     "Gula pasir 1 kg (1 terjual).")
TEMPLATE_ANALISIS = ("Kemarin (8 Desember 2026) ada 3 transaksi dengan 19 item terjual, omzet Rp120.000, naik 20,0% "
                     "dibanding periode sebelumnya. Periode sebelumnya (7 Desember 2026) omzetnya Rp100.000. "
                     "Alfiamart 1 Rp72.500 (naik 20,8%) dan Alfiamart 2 Rp47.500 (naik 18,8%). "
                     "Terlaris: Kopi sachet (10 terjual), Mi instan goreng (5 terjual), dan Gula pasir 1 kg "
                     "(3 terjual). Paling naik: Kopi sachet (7 menjadi 10 terjual) dan Gula pasir 1 kg "
                     "(2 menjadi 3 terjual). Paling turun: Mi instan goreng (6 menjadi 5 terjual). "
                     "Jaga ketersediaan stok Kopi sachet, produk terlaris di periode ini.")
# 7 hari terakhir pada 9 Des 10.00 = 3 Des 00.00 sampai 9 Des 10.00: data uji 2 + data uji 4 (5 transaksi, 35 item,
# omzet 220.000; alfiamart1 132.500, alfiamart2 87.500). Pembanding 26 Nov sampai 2 Des: tanpa transaksi, jadi tanpa
# omzet pembanding, perubahan per cabang, dan perubahan qty.
TEMPLATE_PREDIKSI = ("Prediksi penjualan belum tersedia. Sebagai gambaran, 7 hari terakhir (3 Desember 2026 sampai "
                     "9 Desember 2026) ada 5 transaksi dengan 35 item terjual, omzet Rp220.000. Periode sebelumnya "
                     "(26 November 2026 sampai 2 Desember 2026) belum ada transaksi, jadi belum bisa dibandingkan. "
                     "Alfiamart 1 Rp132.500 dan Alfiamart 2 Rp87.500. Terlaris: Kopi sachet (17 terjual), Mi instan "
                     "goreng (11 terjual), dan Gula pasir 1 kg (5 terjual). Jaga ketersediaan stok Kopi sachet, "
                     "produk terlaris di periode ini.")
# Analisis kemarin dengan 7 Desember kosong (hanya data uji 2).
TEMPLATE_ANALISIS_PEMBANDING_KOSONG = (
    "Kemarin (8 Desember 2026) ada 3 transaksi dengan 19 item terjual, omzet Rp120.000. Periode sebelumnya "
    "(7 Desember 2026) belum ada transaksi, jadi belum bisa dibandingkan. Alfiamart 1 Rp72.500 dan Alfiamart 2 "
    "Rp47.500. Terlaris: Kopi sachet (10 terjual), Mi instan goreng (5 terjual), dan Gula pasir 1 kg (3 terjual). "
    "Jaga ketersediaan stok Kopi sachet, produk terlaris di periode ini.")
DATA_ANALISIS_PEMBANDING_KOSONG = {
    "periode": "kemarin, 8 Desember 2026",
    "jumlah_transaksi": "3",
    "item_terjual": "19",
    "omzet": "Rp120.000",
    "produk_terlaris": ["Kopi sachet (10 terjual)", "Mi instan goreng (5 terjual)", "Gula pasir 1 kg (3 terjual)"],
    "per_cabang": {"Alfiamart 1": "Rp72.500 dari 17 item", "Alfiamart 2": "Rp47.500 dari 2 item"},
    "pembanding": "periode sebelumnya (7 Desember 2026) belum ada transaksi, jadi belum bisa dibandingkan",
    "saran": "Jaga ketersediaan stok Kopi sachet, produk terlaris di periode ini.",
}
# Kunci perbandingan yang tidak boleh ada bila pembanding tanpa transaksi.
KUNCI_PERBANDINGAN = {"perubahan_omzet", "periode_pembanding", "omzet_periode_pembanding", "perubahan_omzet_cabang",
                      "produk_naik", "produk_turun"}
DATA_ANALISIS = {
    "periode": "kemarin, 8 Desember 2026",
    "jumlah_transaksi": "3",
    "item_terjual": "19",
    "omzet": "Rp120.000",
    "perubahan_omzet": "naik 20,0% dibanding periode sebelumnya",
    "produk_terlaris": ["Kopi sachet (10 terjual)", "Mi instan goreng (5 terjual)", "Gula pasir 1 kg (3 terjual)"],
    "per_cabang": {"Alfiamart 1": "Rp72.500 dari 17 item", "Alfiamart 2": "Rp47.500 dari 2 item"},
    "periode_pembanding": "7 Desember 2026",
    "omzet_periode_pembanding": "Rp100.000",
    "perubahan_omzet_cabang": {"Alfiamart 1": "naik 20,8%", "Alfiamart 2": "naik 18,8%"},
    "produk_naik": ["Kopi sachet: 7 menjadi 10 terjual", "Gula pasir 1 kg: 2 menjadi 3 terjual"],
    "produk_turun": ["Mi instan goreng: 6 menjadi 5 terjual"],
    "saran": "Jaga ketersediaan stok Kopi sachet, produk terlaris di periode ini.",
}


# ---------- Alat bantu ----------

class RekamLLM:
    """LLM tiruan yang mencatat semua argumen panggilan. Tanpa `hasil`, menulis seperti EchoLLM (lolos penjaga)."""

    enabled = True

    def __init__(self, hasil: LLMResult | None = None):
        self.hasil = hasil
        self.panggilan: list[tuple[str, str, dict]] = []

    @property
    def calls(self) -> int:
        return len(self.panggilan)

    async def write(self, system_instruction, content, **kwargs):
        self.panggilan.append((system_instruction, content, kwargs))
        if self.hasil is not None:
            return self.hasil
        return await EchoLLM().write(system_instruction, content)

    def data(self, i: int = -1) -> dict:
        """Isi DATA (JSON) yang dikirim pada panggilan ke-i."""
        return json.loads(self.panggilan[i][1].split("DATA:\n", 1)[1].split("\n\n", 1)[0])

    def sumber(self, i: int = -1) -> str:
        return self.panggilan[i][1].split("DATA:\n", 1)[1].split("\n\n", 1)[0]


@pytest.fixture
def pasang(monkeypatch):
    """BackendData + MockTransport sebagai sumber data chat, waktu tetap NOW, dan LLM tiruan (bawaan RekamLLM)."""
    def _pasang(transaksi=(), gangguan=None, llm=None):
        handler, diterima = handler_rentang(list(transaksi), gangguan)
        sumber = BackendData("http://backend.test/api/v1", "kunci-layanan", 5, transport=httpx.MockTransport(handler))
        llm = RekamLLM() if llm is None else llm
        monkeypatch.setattr(chat_flow, "get_data_source", lambda: sumber)
        monkeypatch.setattr(jawab, "now_wib", lambda: NOW)
        monkeypatch.setattr(jawab, "get_llm", lambda: llm)
        return llm, diterima
    return _pasang


def kirim(client, pesan, **headers):
    res = client.post("/v1/chat", json={"message": pesan, "session_id": SESSION}, headers={**KEY, **headers})
    assert res.status_code == 200
    return res.json()["data"]


def _rentang(diterima) -> list[str]:
    return sorted(r.url.params["from"] for r in diterima)


# ---------- 1. Membaca pesan (kode, bukan LLM) ----------

@pytest.mark.parametrize("intent, pesan, harapan", [
    ("cek_penjualan", "omzet berapa?", Bacaan("biasa", "hari_ini", None)),
    ("analisis_bisnis", "kenapa omzet turun?", Bacaan("analisis", "7_hari_terakhir", None)),
    ("cek_penjualan", "omzet cabang 2 kemarin berapa?", Bacaan("biasa", "kemarin", "alfiamart2")),
    ("analisis_bisnis", "kenapa penjualan alfiamart 1 bulan lalu turun?",
     Bacaan("analisis", "bulan_lalu", "alfiamart1")),
    ("analisis_bisnis", "prediksi omzet minggu depan?", Bacaan("prediksi", "7_hari_terakhir", None)),
    ("analisis_bisnis", "perkiraan omzet bulan depan berapa?", Bacaan("prediksi", "bulan_ini", None)),
    ("analisis_bisnis", "prediksi penjualan dong", Bacaan("prediksi", "7_hari_terakhir", None)),
    ("cek_penjualan", "omzet besok kira-kira berapa?", Bacaan("prediksi", "7_hari_terakhir", None)),
    ("cek_penjualan", "omzet bsk gimana?", Bacaan("prediksi", "7_hari_terakhir", None)),      # singkatan besok
    ("cek_penjualan", "omzet lusa gimana?", Bacaan("prediksi", "7_hari_terakhir", None)),
    ("analisis_bisnis", "perkiraan omzet bulan ini", Bacaan("prediksi", "bulan_ini", None)),  # periode tetap
    ("cek_penjualan", "estimasi omzet cabang 1 minggu ini", Bacaan("prediksi", "minggu_ini", "alfiamart1")),
    ("analisis_bisnis", "bisa memprediksi penjualan toko 2?", Bacaan("prediksi", "7_hari_terakhir", "alfiamart2")),
])
def test_baca_pesan_periode_cabang_dan_mode(intent, pesan, harapan):
    assert baca_pesan(intent, pesan) == harapan


def test_baca_pesan_hanya_untuk_intent_penjualan():
    with pytest.raises(ValueError):
        baca_pesan("tanya_produk", "harga gula berapa?")


# ---------- 2. Jawaban biasa ----------

def test_omzet_kemarin_llm_berhasil(client, pasang):
    llm, diterima = pasang(DATA_2)
    data = kirim(client, "omzet kemarin berapa?")
    assert data["intent"] == "cek_penjualan"
    assert data["fallback"] is False and data["sources"] == [] and data["action"] is None
    assert llm.calls == 1
    fakta = llm.data()
    assert fakta["omzet"] == "Rp120.000"
    assert fakta["jumlah_transaksi"] == "3"
    assert fakta["item_terjual"] == "19"
    assert fakta["perubahan_omzet"] == "naik 20,0% dibanding periode sebelumnya"
    assert fakta["periode"] == "kemarin, 8 Desember 2026"
    assert "Rp120.000" in data["reply"] and FALLBACK_NOTE not in data["reply"]
    assert _rentang(diterima) == ["2026-12-07T00:00:00.000+07:00", "2026-12-08T00:00:00.000+07:00"]


# ---------- 3. Fokus cabang ----------

def test_omzet_cabang_2_kemarin(client, pasang):
    llm, _ = pasang(DATA_CABANG)
    data = kirim(client, "omzet cabang 2 kemarin berapa?")
    assert data["intent"] == "cek_penjualan" and data["fallback"] is False
    fakta = llm.data()
    assert fakta["cabang"] == "Alfiamart 2"
    assert (fakta["jumlah_transaksi"], fakta["item_terjual"], fakta["omzet"]) == ("1", "2", "Rp47.500")
    assert fakta["perubahan_omzet"] == "naik 18,8% dibanding periode sebelumnya"   # 47.500 dibanding 40.000
    assert fakta["produk_terlaris"] == ["Telur ayam 1 kg (1 terjual)", "Gula pasir 1 kg (1 terjual)"]
    assert "per_cabang" not in fakta and "Alfiamart 1" not in llm.sumber()
    tugas = llm.panggilan[-1][1].split("\n\n", 1)[1]
    assert tugas.endswith("jadi sebut nama cabangnya.")   # tugas meminta nama cabang (dari DATA) disebut


def test_omzet_cabang_2_kemarin_template(client, pasang):
    pasang(DATA_CABANG, llm=RekamLLM(LLM_GAGAL))
    data = kirim(client, "omzet cabang 2 kemarin berapa?")
    assert data["fallback"] is True
    assert data["reply"] == TEMPLATE_CABANG_2


def test_persen_per_cabang_dan_total(client, pasang):
    """Cabang 2 naik 18,8% (47.500 vs 40.000), cabang 1 naik 20,8% (72.500 vs 60.000), total naik 20,0%."""
    llm, _ = pasang(DATA_CABANG)
    kirim(client, "omzet cabang 1 kemarin berapa?")
    assert llm.data()["perubahan_omzet"] == "naik 20,8% dibanding periode sebelumnya"
    kirim(client, "omzet cabang 2 kemarin berapa?")
    assert llm.data()["perubahan_omzet"] == "naik 18,8% dibanding periode sebelumnya"
    kirim(client, "omzet kemarin berapa?")
    assert llm.data()["perubahan_omzet"] == "naik 20,0% dibanding periode sebelumnya"


def test_cabang_tanpa_transaksi_disebut_nama_cabangnya(client, pasang):
    llm, _ = pasang([r for r in DATA_CABANG if r["branch"] == "alfiamart1"])
    data = kirim(client, "omzet cabang 2 kemarin berapa?")
    assert data["reply"] == "Belum ada transaksi di Alfiamart 2 untuk kemarin, 8 Desember 2026."
    assert data["fallback"] is False and llm.calls == 0


# ---------- 4. Analisis ----------

def test_analisis_kenapa_omzet_kemarin_naik(client, pasang):
    llm, _ = pasang(DATA_CABANG)
    data = kirim(client, "kenapa omzet kemarin naik?")
    assert data["intent"] == "analisis_bisnis" and data["fallback"] is False
    assert llm.data() == DATA_ANALISIS


def test_analisis_template(client, pasang):
    pasang(DATA_CABANG, llm=RekamLLM(LLM_GAGAL))
    data = kirim(client, "kenapa omzet kemarin naik?")
    assert data["fallback"] is True and data["reply"] == TEMPLATE_ANALISIS


@pytest.mark.parametrize("pembanding, perubahan, total, saran", [
    (PENJUALAN_7_DES_TURUN_CABANG_2, {"Alfiamart 1": "turun 9,4%", "Alfiamart 2": "turun 50,0%"}, "turun 31,4%",
     "Coba cek kondisi penjualan di Alfiamart 2, cabang dengan penurunan omzet terbesar."),
    (PENJUALAN_7_DES_TURUN_CABANG_1, {"Alfiamart 1": "turun 37,5%", "Alfiamart 2": "turun 5,0%"}, "turun 27,7%",
     "Coba cek kondisi penjualan di Alfiamart 1, cabang dengan penurunan omzet terbesar."),
])
def test_analisis_cabang_turun_saran_cabang_penurunan_terbesar(client, pasang, pembanding, perubahan, total, saran):
    llm, _ = pasang(PENJUALAN_8_DES + pembanding)
    kirim(client, "kenapa omzet kemarin turun?")
    fakta = llm.data()
    assert fakta["perubahan_omzet_cabang"] == perubahan
    assert fakta["perubahan_omzet"] == f"{total} dibanding periode sebelumnya"
    assert fakta["saran"] == saran
    assert angka_asing(saran, llm.sumber()) == set()   # saran tidak memuat angka baru


def test_analisis_fokus_cabang_yang_turun(client, pasang):
    """Hanya alfiamart2: 47.500 vs 95.000 turun 50,0%. Qty: Gula 2 -> 1 dan Telur 2 -> 1 (seri, urut nama)."""
    llm, _ = pasang(PENJUALAN_8_DES + PENJUALAN_7_DES_TURUN_CABANG_2, llm=RekamLLM(LLM_GAGAL))
    data = kirim(client, "kenapa omzet cabang 2 kemarin turun?")
    fakta = llm.data()
    assert fakta["cabang"] == "Alfiamart 2" and "perubahan_omzet_cabang" not in fakta and "per_cabang" not in fakta
    assert fakta["omzet_periode_pembanding"] == "Rp95.000"
    assert fakta["produk_turun"] == ["Gula pasir 1 kg: 2 menjadi 1 terjual", "Telur ayam 1 kg: 2 menjadi 1 terjual"]
    assert "produk_naik" not in fakta
    assert fakta["saran"] == ("Coba cek kondisi penjualan di Alfiamart 2, yang omzetnya turun dibanding periode "
                              "sebelumnya.")
    assert data["reply"].startswith("Kemarin (8 Desember 2026) di Alfiamart 2 ada 1 transaksi dengan 2 item terjual, "
                                    "omzet Rp47.500, turun 50,0% dibanding periode sebelumnya. Periode sebelumnya "
                                    "(7 Desember 2026) omzetnya Rp95.000. Terlaris:")


# ---------- 4b. Pembanding tanpa transaksi (L6b) ----------

def test_analisis_pembanding_tanpa_transaksi_tanpa_perbandingan(client, pasang):
    """7 Desember berhasil diambil tetapi kosong: tanpa "Rp0" dan "0 menjadi N", saran kembali ke stok terlaris."""
    llm, _ = pasang(PENJUALAN_8_DES, llm=RekamLLM(LLM_GAGAL))
    data = kirim(client, "kenapa omzet kemarin naik?")
    assert llm.data() == DATA_ANALISIS_PEMBANDING_KOSONG
    assert data["fallback"] is True and data["reply"] == TEMPLATE_ANALISIS_PEMBANDING_KOSONG
    assert "Rp0" not in data["reply"] and "0 menjadi" not in data["reply"]


def test_analisis_pembanding_tanpa_transaksi_tulisan_llm_lolos_penjaga(client, pasang):
    llm, _ = pasang(PENJUALAN_8_DES)   # RekamLLM tanpa hasil: menulis seperti EchoLLM
    data = kirim(client, "kenapa omzet kemarin naik?")
    assert data["fallback"] is False
    assert "belum ada transaksi, jadi belum bisa dibandingkan" in data["reply"]
    assert "Rp0" not in data["reply"] and "0 menjadi" not in data["reply"]


def test_analisis_fokus_cabang_pembanding_tanpa_transaksi_di_cabang_itu(client, pasang):
    """7 Desember hanya punya transaksi di alfiamart1 (Beras). Untuk cabang 2, pembandingnya kosong."""
    llm, _ = pasang(PENJUALAN_8_DES + PENJUALAN_7_DES[:1], llm=RekamLLM(LLM_GAGAL))
    data = kirim(client, "kenapa omzet cabang 2 kemarin naik?")
    fakta = llm.data()
    assert fakta["pembanding"] == ("periode sebelumnya (7 Desember 2026) belum ada transaksi di Alfiamart 2, jadi "
                                   "belum bisa dibandingkan")
    assert not KUNCI_PERBANDINGAN & set(fakta)
    assert fakta["saran"] == "Jaga ketersediaan stok Telur ayam 1 kg, produk terlaris di periode ini."
    assert data["reply"] == ("Kemarin (8 Desember 2026) di Alfiamart 2 ada 1 transaksi dengan 2 item terjual, omzet "
                             "Rp47.500. Periode sebelumnya (7 Desember 2026) belum ada transaksi di Alfiamart 2, jadi "
                             "belum bisa dibandingkan. Terlaris: Telur ayam 1 kg (1 terjual) dan Gula pasir 1 kg "
                             "(1 terjual). Jaga ketersediaan stok Telur ayam 1 kg, produk terlaris di periode ini.")


def test_produk_baru_tetap_0_menjadi_n_bila_pembanding_punya_transaksi_lain(client, pasang):
    """7 Desember: Beras 1 dan Gula 2. Kopi (0 -> 10) dan Mie (0 -> 5) baru terjual kemarin, tetap boleh tampil."""
    llm, _ = pasang(DATA_2, llm=RekamLLM(LLM_GAGAL))
    data = kirim(client, "kenapa omzet kemarin naik?")
    fakta = llm.data()
    assert "pembanding" not in fakta and fakta["omzet_periode_pembanding"] == "Rp100.000"
    assert fakta["produk_naik"] == ["Kopi sachet: 0 menjadi 10 terjual", "Mi instan goreng: 0 menjadi 5 terjual"]
    assert fakta["produk_turun"] == ["Beras 5 kg: 1 menjadi 0 terjual"]
    assert ("Paling naik: Kopi sachet (0 menjadi 10 terjual) dan Mi instan goreng (0 menjadi 5 terjual)."
            in data["reply"])


# ---------- 5. Prediksi ----------

@pytest.mark.parametrize("hasil", [None, LLM_GAGAL])   # None = LLM berhasil (tulisan seperti EchoLLM)
def test_prediksi_kalimat_pertama_dari_kode(client, pasang, hasil):
    llm, diterima = pasang(DATA_CABANG, llm=RekamLLM(hasil))
    data = kirim(client, "prediksi omzet minggu depan?")
    assert data["intent"] == "analisis_bisnis"
    assert data["reply"].startswith(PREDIKSI_REPLY + " Sebagai gambaran, ")
    assert re.split(r"(?<=\.) ", data["reply"])[0] == "Prediksi penjualan belum tersedia."
    assert data["fallback"] is (hasil is not None)
    # Periode data: 7_hari_terakhir (3 Des 00.00 sampai 9 Des 10.00), pembanding mundur 7 hari.
    assert _rentang(diterima) == ["2026-11-26T00:00:00.000+07:00", "2026-12-03T00:00:00.000+07:00"]
    assert llm.data()["periode"] == "7 hari terakhir, 3 Desember 2026 sampai 9 Desember 2026"
    assert "Prediksi penjualan" not in llm.sumber()   # kalimat prediksi bukan bagian DATA


def test_prediksi_template_lengkap(client, pasang):
    pasang(DATA_CABANG, llm=RekamLLM(LLM_GAGAL))
    assert kirim(client, "prediksi omzet minggu depan?")["reply"] == TEMPLATE_PREDIKSI


def test_prediksi_pembanding_tanpa_transaksi_tanpa_perbandingan(client, pasang):
    """Pembanding 26 Nov sampai 2 Des kosong: DATA tanpa omzet pembanding, per cabang, dan qty; saran stok terlaris."""
    llm, _ = pasang(DATA_CABANG, llm=RekamLLM(LLM_GAGAL))
    data = kirim(client, "prediksi omzet minggu depan?")
    fakta = llm.data()
    assert fakta["pembanding"] == ("periode sebelumnya (26 November 2026 sampai 2 Desember 2026) belum ada transaksi, "
                                   "jadi belum bisa dibandingkan")
    assert not KUNCI_PERBANDINGAN & set(fakta)
    assert fakta["saran"] == "Jaga ketersediaan stok Kopi sachet, produk terlaris di periode ini."
    assert "Rp0" not in data["reply"] and "0 menjadi" not in data["reply"]


def test_prediksi_tulisan_llm_yang_sudah_diawali_penanda_tidak_digandakan(client, pasang):
    tulisan = "Sebagai gambaran, 7 hari terakhir ada 5 transaksi dengan omzet Rp220.000."
    pasang(DATA_CABANG, llm=RekamLLM(LLMResult(tulisan, "ok", 0.1)))
    data = kirim(client, "prediksi omzet minggu depan?")
    assert data["fallback"] is False
    assert data["reply"] == f"{PREDIKSI_REPLY} {tulisan}"


def test_prediksi_tulisan_llm_tanpa_penanda_diberi_penanda_tren(client, pasang):
    tulisan = "Selama 7 hari terakhir ada 5 transaksi dengan omzet Rp220.000."
    pasang(DATA_CABANG, llm=RekamLLM(LLMResult(tulisan, "ok", 0.1)))
    data = kirim(client, "prediksi omzet minggu depan?")
    assert data["reply"] == f"{PREDIKSI_REPLY} Sebagai gambaran, berikut tren terakhir. {tulisan}"


def test_prediksi_kalimat_prediksi_dari_llm_tidak_digandakan(client, pasang):
    tulisan = "Sebagai gambaran, 7 hari terakhir ada 5 transaksi dengan omzet Rp220.000."
    pasang(DATA_CABANG, llm=RekamLLM(LLMResult(f"{PREDIKSI_REPLY} {tulisan}", "ok", 0.1)))
    data = kirim(client, "prediksi omzet minggu depan?")
    assert data["reply"] == f"{PREDIKSI_REPLY} {tulisan}" and data["fallback"] is False


def test_prediksi_bulan_depan_memakai_bulan_ini(client, pasang):
    llm, diterima = pasang(DATA_CABANG)
    kirim(client, "perkiraan omzet bulan depan berapa?")
    assert _rentang(diterima) == ["2026-11-01T00:00:00.000+07:00", "2026-12-01T00:00:00.000+07:00"]
    assert llm.data()["periode"] == "bulan ini, 1 Desember 2026 sampai 9 Desember 2026"


# ---------- 6. LLM gagal atau ditolak penjaga ----------

def test_llm_gagal_memakai_template(client, pasang):
    llm, _ = pasang(DATA_2, llm=RekamLLM(LLM_GAGAL))
    data = kirim(client, "omzet kemarin berapa?")
    assert llm.calls == 1
    assert data["fallback"] is True and data["reply"] == TEMPLATE_KEMARIN
    assert FALLBACK_NOTE not in data["reply"]   # label "Jawaban cadangan" sudah dari UI


def test_llm_nonaktif_memakai_template(client, pasang, monkeypatch):
    """Tanpa LLM tiruan: get_llm() asli dengan LLM_API_KEY kosong (conftest.py) = LLM nonaktif."""
    pasang(DATA_2)
    monkeypatch.setattr(jawab, "get_llm", llm_client.get_llm)
    assert jawab.get_llm().enabled is False
    data = kirim(client, "omzet kemarin berapa?")
    assert data["fallback"] is True and data["reply"] == TEMPLATE_KEMARIN


def test_angka_asing_ditolak_penjaga(client, pasang, caplog):
    llm, _ = pasang(DATA_2, llm=RekamLLM(LLMResult("Omzet kemarin sekitar 3,1 juta dari 3 transaksi.", "ok", 0.1)))
    data = kirim(client, "omzet kemarin berapa?")
    assert data["fallback"] is True and data["reply"] == TEMPLATE_KEMARIN
    baris = [r.getMessage() for r in caplog.records
             if r.name == "ai-service.penjualan" and r.levelno == logging.WARNING]
    assert baris == ["jawaban penjualan ditolak penjaga mode=biasa angka_asing=1 angka_hilang=2"]
    assert "3,1" not in caplog.text


def test_angka_wajib_hilang_ditolak_penjaga(client, pasang):
    pasang(DATA_CABANG, llm=RekamLLM(LLMResult("Penjualan kemarin bagus di kedua cabang.", "ok", 0.1)))
    data = kirim(client, "kenapa omzet kemarin naik?")
    assert data["fallback"] is True and data["reply"] == TEMPLATE_ANALISIS


def test_markdown_dari_llm_dibuang(client, pasang):
    tulisan = "**Kemarin** omzet Rp120.000 dari 3 transaksi, naik 20,0%."
    pasang(DATA_2, llm=RekamLLM(LLMResult(tulisan, "ok", 0.1)))
    data = kirim(client, "omzet kemarin berapa?")
    assert data["fallback"] is False and data["reply"] == "Kemarin omzet Rp120.000 dari 3 transaksi, naik 20,0%."


# ---------- 7. Periode tanpa transaksi ----------

@pytest.mark.parametrize("pesan, reply", [
    ("omzet hari ini berapa?", "Belum ada transaksi untuk hari ini, 9 Desember 2026."),
    ("kenapa omzet cabang 1 hari ini sepi?", "Belum ada transaksi di Alfiamart 1 untuk hari ini, 9 Desember 2026."),
])
def test_periode_tanpa_transaksi_tanpa_llm(client, pasang, pesan, reply):
    llm, _ = pasang(DATA_2)   # 8 Desember punya transaksi (pembanding hari_ini), 9 Desember belum
    data = kirim(client, pesan)
    assert data["reply"] == reply
    assert data["fallback"] is False and llm.calls == 0


def test_prediksi_tanpa_transaksi_kalimat_prediksi_tetap_didahulukan(client, pasang):
    llm, _ = pasang([])
    data = kirim(client, "prediksi omzet minggu depan?")
    assert data["reply"] == ("Prediksi penjualan belum tersedia. Belum ada transaksi untuk 7 hari terakhir, "
                             "3 Desember 2026 sampai 9 Desember 2026.")
    assert data["fallback"] is False and llm.calls == 0


# ---------- 8. Data gagal diambil ----------

@pytest.mark.parametrize("pesan", ["omzet kemarin berapa?", "kenapa omzet kemarin naik?", "omzet cabang 2 kemarin?"])
def test_periode_utama_gagal_no_data_tanpa_llm(client, pasang, pesan):
    llm, _ = pasang(DATA_2, gangguan={"2026-12-08": GAGAL_401})
    data = kirim(client, pesan)
    assert data["reply"] == NO_DATA_REPLY and data["fallback"] is True
    assert llm.calls == 0


def test_hanya_pembanding_gagal_jawaban_tetap_ada_tanpa_persen(client, pasang):
    llm, _ = pasang(DATA_2, gangguan={"2026-12-07": GAGAL_401}, llm=RekamLLM(LLM_GAGAL))
    data = kirim(client, "omzet kemarin berapa?")
    assert data["reply"] == ("Kemarin (8 Desember 2026) ada 3 transaksi dengan 19 item terjual, omzet Rp120.000. "
                             "Alfiamart 1 Rp72.500 dan Alfiamart 2 Rp47.500. Terlaris: Kopi sachet (10 terjual).")
    assert "%" not in data["reply"] and "%" not in llm.sumber()
    assert "perubahan_omzet" not in llm.data()


def test_analisis_pembanding_gagal_menyebut_data_pembanding_belum_tersedia(client, pasang):
    llm, _ = pasang(DATA_2, gangguan={"2026-12-07": GAGAL_401}, llm=RekamLLM(LLM_GAGAL))
    data = kirim(client, "kenapa omzet kemarin naik?")
    fakta = llm.data()
    assert fakta["pembanding"] == "data periode sebelumnya belum tersedia"
    assert not {"omzet_periode_pembanding", "perubahan_omzet_cabang", "produk_naik", "produk_turun"} & set(fakta)
    assert fakta["saran"] == "Jaga ketersediaan stok Kopi sachet, produk terlaris di periode ini."
    assert "Data periode sebelumnya belum tersedia" in data["reply"] and "%" not in data["reply"]


# ---------- 9. Privasi dan log ----------

@pytest.mark.parametrize("pesan", ["omzet kemarin berapa? PENANDARAHASIA",
                                   "kenapa omzet cabang 2 kemarin naik? PENANDARAHASIA"])
def test_pesan_owner_tidak_dikirim_ke_llm_dan_tidak_dicatat(client, pasang, caplog, pesan):
    caplog.set_level(logging.INFO)
    llm, _ = pasang(DATA_CABANG)
    kirim(client, pesan)
    assert llm.calls == 1
    argumen = repr(llm.panggilan)
    assert "PENANDARAHASIA" not in argumen and "berapa?" not in argumen and "naik?" not in argumen
    assert "PENANDARAHASIA" not in caplog.text
    for angka in ("120000", "120.000", "72.500", "47.500", "100.000", "20,0", "18,8", "Kopi", "Gula", "Telur"):
        assert angka not in caplog.text


def test_log_satu_baris_per_jawaban(client, pasang, caplog):
    caplog.set_level(logging.INFO)
    pasang(DATA_CABANG, llm=RekamLLM(LLM_GAGAL))
    kirim(client, "omzet cabang 2 kemarin berapa?")
    kirim(client, "omzet hari ini berapa?")
    baris = [r.getMessage() for r in caplog.records if r.name == "ai-service.penjualan"]
    assert baris == [
        "jawaban penjualan intent=cek_penjualan mode=biasa periode=kemarin cabang=alfiamart2 baris=2 "
        "baris_pembanding=2 llm=kuota fallback=True",
        "jawaban penjualan intent=cek_penjualan mode=biasa periode=hari_ini cabang=- baris=0 "
        "baris_pembanding=2 llm=tidak_dipanggil fallback=False",
    ]
    assert all(r.trace == SESSION for r in caplog.records if r.name == "ai-service.penjualan")


# ---------- 10. Angka chat sama dengan kartu ringkasan ----------

@pytest.mark.parametrize("periode", ["hari_ini", "kemarin", "7_hari_terakhir", "minggu_ini", "minggu_lalu",
                                     "bulan_ini", "bulan_lalu"])
def test_fakta_chat_sama_dengan_fakta_kartu(periode):
    data = DATA_CABANG + [item(20, "alfiamart2", KOPI, 3, 2000, 6000, tanggal="2026-12-01", jam="11:00"),
                          item(21, "alfiamart1", MIE, 2, 3500, 7000, tanggal="2026-11-20", jam="11:00"),
                          item(22, "alfiamart1", GULA, 1, 17500, 17500, tanggal="2026-12-09", jam="08:00")]
    handler, _ = handler_rentang(data)
    sumber = BackendData("http://backend.test/api/v1", "kunci-layanan", 5, transport=httpx.MockTransport(handler))
    chat = asyncio.run(ambil_perbandingan_penjualan(sumber, periode, NOW)).utama
    kartu = asyncio.run(ambil_fakta_penjualan(sumber, periode, NOW))
    assert chat == kartu


def test_data_llm_dan_template_chat_sama_dengan_kartu(client, pasang, pasang_llm, monkeypatch):
    llm_chat, _ = pasang(DATA_2)
    handler, _ = handler_rentang(DATA_2)
    sumber = BackendData("http://backend.test/api/v1", "kunci-layanan", 5, transport=httpx.MockTransport(handler))
    monkeypatch.setattr(summaries, "get_data_source", lambda: sumber)
    monkeypatch.setattr(summaries, "now_wib", lambda: NOW)
    llm_kartu = pasang_llm(RekamLLM())

    kirim(client, "omzet kemarin berapa?")
    res = client.get("/v1/summaries", params={"type": "sales", "period": "kemarin"}, headers=KEY)
    assert res.status_code == 200
    assert llm_chat.data() == llm_kartu.data()   # DATA yang ditulis LLM identik

    pasang_llm(RekamLLM(LLM_GAGAL))
    llm_chat.hasil = LLM_GAGAL
    kartu = client.get("/v1/summaries", params={"type": "sales", "period": "kemarin"}, headers=KEY).json()["data"]
    assert kirim(client, "omzet kemarin berapa?")["reply"] == kartu["text"] == TEMPLATE_KEMARIN


# ---------- 11. Sumber data lain ----------

@pytest.mark.parametrize("pesan, intent", [("omzet kemarin berapa?", "cek_penjualan"),
                                           ("kenapa omzet turun?", "analisis_bisnis")])
def test_data_contoh_tetap_jawaban_contoh(client, monkeypatch, pesan, intent):
    llm = RekamLLM()
    monkeypatch.setattr(jawab, "get_llm", lambda: llm)
    data = kirim(client, pesan)   # conftest.py: tanpa backend, USE_SAMPLE_DATA=true = SampleData
    assert data["intent"] == intent
    assert data["reply"] == sample_reply_penjualan(intent) and data["fallback"] is False
    assert llm.calls == 0


def test_data_tidak_tersedia_no_data_tanpa_llm(client, monkeypatch):
    llm = RekamLLM()
    monkeypatch.setattr(jawab, "get_llm", lambda: llm)
    monkeypatch.setattr(chat_flow, "get_data_source", UnavailableData)
    data = kirim(client, "omzet kemarin berapa?")
    assert data["reply"] == NO_DATA_REPLY and data["fallback"] is True and llm.calls == 0


# ---------- Sambungan di chat_flow: skenario uji ----------

def test_skenario_fallback_menambah_catatan_dan_fallback_true(client, pasang):
    pasang(DATA_2)
    data = kirim(client, "omzet kemarin berapa?", **{"X-Stub-Scenario": "fallback"})
    assert data["fallback"] is True and data["reply"].endswith(FALLBACK_NOTE)


def test_skenario_no_data_tidak_memanggil_backend_dan_llm(client, pasang):
    llm, diterima = pasang(DATA_2)
    data = kirim(client, "omzet kemarin berapa?", **{"X-Stub-Scenario": "no_data"})
    assert data["reply"] == NO_DATA_REPLY and data["fallback"] is True
    assert diterima == [] and llm.calls == 0


# ---------- 12. Kontrak /v1/chat tidak berubah ----------

def test_skema_openapi_chat_sama_dengan_sebelum_l6(client):
    """Potret diambil sebelum tugas L6 (tests/snapshot_openapi_chat.json): path /v1/chat beserta semua skema yang
    dirujuknya (ChatRequest, ChatResponse, ChatData, PriceProposal, PriceRevert, Source, ErrorResponse, ...).
    Diperbarui L9 (15 Des): hanya keterangan (description) yang berubah."""
    sebelum = json.loads((Path(__file__).parent / "snapshot_openapi_chat.json").read_text(encoding="utf-8"))
    sekarang = _komponen_terpakai(client.get("/openapi.json").json(), "/v1/chat")
    assert "ChatResponse" in sekarang["components"]
    assert sekarang == sebelum


# ---------- 13. Template: panjang, tanpa markdown, hanya angka dari DATA ----------

_PESAN_SEMUA_MODE = [
    "omzet kemarin berapa?", "omzet cabang 1 kemarin berapa?", "omzet cabang 2 kemarin berapa?",
    "kenapa omzet kemarin naik?", "kenapa omzet cabang 1 kemarin naik?", "kenapa omzet cabang 2 kemarin naik?",
    "prediksi omzet minggu depan?", "prediksi omzet cabang 2 minggu depan?", "perkiraan omzet bulan depan?",
]
_MARKDOWN = re.compile(r"[*_#`]|^\s*[-•]\s", re.MULTILINE)


@pytest.mark.parametrize("gangguan", [None, {"2026-12-07": GAGAL_401, "2026-11-26": GAGAL_401,
                                             "2026-11-01": GAGAL_401}])
@pytest.mark.parametrize("pesan", _PESAN_SEMUA_MODE)
def test_template_pendek_tanpa_markdown_dan_angka_dari_data(client, pasang, pesan, gangguan):
    llm, _ = pasang(DATA_CABANG, gangguan=gangguan, llm=RekamLLM(LLM_GAGAL))
    data = kirim(client, pesan)
    assert data["fallback"] is True
    teks = data["reply"]
    assert 0 < len(teks) <= 1000 and not _MARKDOWN.search(teks)
    assert angka_asing(teks, llm.sumber()) == set()   # template lolos penjaga yang sama dengan tulisan LLM


@pytest.mark.parametrize("pesan", _PESAN_SEMUA_MODE)
def test_template_nama_produk_sangat_panjang_tetap_maksimal_1000(client, pasang, pesan):
    panjang = [item(30 + n, cabang, f"{n:08d}-0000-4000-8000-000000000000", n + 1, 1000, (n + 1) * 1000,
                    tanggal=tanggal, nama=f"Produk {n} " + "dengan nama yang sangat panjang sekali " * 5)
               for n in range(8) for cabang, tanggal in (("alfiamart1", "2026-12-08"), ("alfiamart2", "2026-12-07"))]
    pasang(panjang + [item(50, "alfiamart2", TELUR, 1, 30000, 30000)], llm=RekamLLM(LLM_GAGAL))
    teks = kirim(client, pesan)["reply"]
    assert 0 < len(teks) <= 1000 and not _MARKDOWN.search(teks)
