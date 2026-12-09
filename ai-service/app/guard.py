"""Penjaga output LLM: jangan percaya jawaban LLM begitu saja.

Pemeriksaan otomatis hanya menangkap kesalahan yang sudah kita bayangkan (angka karangan, format, panjang).
Klaim sebab-akibat karangan ("omzet naik karena gula") tidak tertangkap di sini; itu dicegah lewat aturan prompt
dan tetap perlu dibaca manusia saat menguji.
"""
import re

POLA_ANGKA = re.compile(r"\d+(?:[.,]\d+)*")
_MARKDOWN = re.compile(r"[*_#`]+")


def angka_di(teks: str) -> set[str]:
    """Semua angka dalam teks, apa adanya. 'Rp3.100.000' menjadi '3.100.000', '8,2%' menjadi '8,2'."""
    return set(POLA_ANGKA.findall(teks))


def angka_asing(teks: str, sumber: str) -> set[str]:
    """Angka yang muncul di teks tetapi tidak ada di sumber (misalnya '3,1' dari '3,1 juta')."""
    return angka_di(teks) - angka_di(sumber)


def angka_hilang(teks: str, wajib: set[str]) -> set[str]:
    """Angka wajib yang tidak disebut di teks."""
    return wajib - angka_di(teks)


def potong(teks: str, batas: int = 1000) -> str:
    """Potong teks sampai `batas` karakter (kontrak: reply <= 1000). Teks yang sudah cukup pendek tidak diubah.

    Dipakai juga oleh validator ChatData.reply sebagai jaring pengaman, jadi modul ini tidak boleh meng-import
    app.schemas (supaya tidak terjadi import melingkar).
    """
    if len(teks) <= batas:
        return teks
    potongan = teks[:batas]
    titik = potongan.rfind(". ")
    # Potong di akhir kalimat bila masih menyisakan minimal separuh teks; kalau tidak, potong keras.
    return potongan[: titik + 1] if titik >= batas // 2 else potongan.rstrip()


def rapikan(teks: str, batas: int = 1000) -> str:
    """Buang tanda format markdown, rapikan spasi, dan potong sampai `batas` karakter (kontrak: reply <= 1000)."""
    teks = _MARKDOWN.sub("", teks)
    teks = re.sub(r"[ \t]+", " ", teks)
    teks = re.sub(r"\n{3,}", "\n\n", teks).strip()
    return potong(teks, batas)
