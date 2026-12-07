"""Mencocokkan tulisan owner dengan nama produk di database.

Masalahnya: di database namanya "Gula pasir 1 kg", sedangkan owner menulis "gula", "gula pasir", atau "gula 1kg".
Pencocokan persis tidak cukup.

Aturan yang dipakai:
1. Nama produk dipecah menjadi kata inti ("gula", "pasir") dan ukuran ("1kg").
2. Produk hanya dianggap kandidat bila KATA PERTAMA namanya ada di pesan. "gula" harus ada untuk "Gula pasir 1 kg".
   Ini mencegah "goreng" di "harga mi goreng" ikut mencocokkan "Minyak goreng 1 L".
3. Nilai = jumlah kata inti dan ukuran produk yang muncul di pesan. Produk dengan nilai tertinggi menang.
4. Bila beberapa produk sama-sama bernilai tertinggi, semuanya dikembalikan. Pemanggil yang memutuskan:
   tanya_produk menampilkan semuanya, ubah_harga bertanya balik (tidak boleh menebak produk yang harganya diubah).

Contoh dengan produk "Gula pasir 1 kg" dan "Gula merah 500 g":
    "harga gula"        -> keduanya (nilai 1 dan 1)
    "harga gula pasir"  -> Gula pasir 1 kg (nilai 2 lawan 1)
    "gula 500gr"        -> Gula merah 500 g (nilai 2 lawan 1)
"""
import re
from typing import Protocol, TypeVar


class _BerNama(Protocol):
    name: str


P = TypeVar("P", bound=_BerNama)  # objek apa pun yang punya .name, misalnya data_client.Product

# Satuan ditulis berbeda-beda; disamakan dulu supaya "1 kg", "1kg", dan "1 KG" sama.
_SATUAN = {"kg": "kg", "kilo": "kg", "g": "g", "gr": "g", "gram": "g", "ml": "ml",
           "l": "l", "lt": "l", "ltr": "l", "liter": "l"}
# Tulisan sehari-hari owner yang berbeda dengan nama produk
_ALIAS = {"mie": "mi", "telor": "telur", "minyak2": "minyak"}
_POLA_UKURAN = re.compile(r"(\d+(?:[.,]\d+)?)\s*(" + "|".join(sorted(_SATUAN, key=len, reverse=True)) + r")\b")


def _token(teks: str) -> list[str]:
    teks = teks.lower()
    teks = _POLA_UKURAN.sub(lambda m: f" {m.group(1).replace(',', '.')}{_SATUAN[m.group(2)]} ", teks)
    kata = re.findall(r"[a-z0-9.]+", teks)
    return [_ALIAS.get(k, k) for k in (k.strip(".") for k in kata) if k]


def _bagian(nama: str) -> tuple[list[str], list[str]]:
    """(kata inti, ukuran). Angka tanpa satuan, seperti "12" di "(12 batang)", tidak dipakai."""
    inti, ukuran = [], []
    for k in _token(nama):
        if re.fullmatch(r"\d+(?:\.\d+)?(?:kg|g|ml|l)", k):
            ukuran.append(k)
        elif k.isalpha() and k not in _SATUAN:
            inti.append(k)
    return inti, ukuran


def match_products(message: str, products: list[P]) -> list[P]:
    """Produk yang paling cocok dengan pesan. Kosong bila tidak ada yang cocok."""
    kata_pesan = set(_token(message))
    nilai: list[tuple[int, P]] = []
    for p in products:
        inti, ukuran = _bagian(p.name)
        if not inti or inti[0] not in kata_pesan:
            continue
        nilai.append((sum(k in kata_pesan for k in inti) + sum(u in kata_pesan for u in ukuran), p))
    if not nilai:
        return []
    terbaik = max(n for n, _ in nilai)
    return [p for n, p in nilai if n == terbaik]
