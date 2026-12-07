"""Tes pencocokan nama produk (app/product_match.py) dengan nama produk seperti di backend/scripts/seed.js."""
from types import SimpleNamespace

import pytest

from app.product_match import match_products

NAMA = ["Beras 5 kg", "Minyak goreng 1 L", "Gula pasir 1 kg", "Telur ayam 1 kg", "Mi instan goreng", "Kopi sachet",
        "Teh botol 450 ml", "Sabun mandi batang", "Rokok contoh A (12 batang)", "Rokok contoh B (16 batang)",
        "Gula merah 500 gr"]
PRODUK = [SimpleNamespace(name=n) for n in NAMA]


def cocok(pesan):
    return [p.name for p in match_products(pesan, PRODUK)]


@pytest.mark.parametrize("pesan, hasil", [
    ("harga gula pasir", ["Gula pasir 1 kg"]),
    ("gula 500gr", ["Gula merah 500 gr"]),             # ukuran membedakan dua produk gula
    ("minyak goreng 1L brp", ["Minyak goreng 1 L"]),
    ("harga mie goreng", ["Mi instan goreng"]),        # alias "mie" -> "mi"; "goreng" tidak ikut mencocokkan minyak
    ("stok telor", ["Telur ayam 1 kg"]),               # alias "telor" -> "telur"
    ("beras 5kg", ["Beras 5 kg"]),
    ("BERAS 5 KG", ["Beras 5 kg"]),
    ("teh botol", ["Teh botol 450 ml"]),
])
def test_satu_produk(pesan, hasil):
    assert cocok(pesan) == hasil


def test_beberapa_produk_sama_kuat_dikembalikan_semua():
    assert cocok("harga gula berapa") == ["Gula pasir 1 kg", "Gula merah 500 gr"]
    assert cocok("harga rokok") == ["Rokok contoh A (12 batang)", "Rokok contoh B (16 batang)"]


def test_kata_pertama_nama_produk_wajib_ada():
    assert cocok("harga goreng") == []      # "goreng" bukan kata pertama nama produk mana pun
    assert cocok("pasir 1 kg") == []


def test_produk_tidak_ada():
    assert cocok("harga emas hari ini") == []
    assert match_products("harga gula", []) == []
