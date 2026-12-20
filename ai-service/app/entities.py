"""Pengambil entitas dari pesan owner: produk, harga, periode, dan cabang.

Model intent hanya menjawab "apa maksud pesannya". Untuk menjalankan perintah, sistem juga perlu tahu
"produk apa", "harga berapa", "kapan", dan "cabang mana". Bagian itu dikerjakan file ini dengan aturan
sederhana (kamus + regex), tanpa model dan tanpa library tambahan.

Urutan pengambilan penting:
1. produk   dulu, karena nama produk bisa berisi angka ("beras 5 kg", "aqua 600ml")
2. periode  sebelum harga, karena "7 hari terakhir" berisi angka
3. cabang   sebelum harga, karena "cabang 2" berisi angka
4. harga    terakhir, dari sisa teks yang sudah dibersihkan

Nilai periode dan cabang memakai nama yang sama dengan dataset (data-science/intent) dan kontrak API.

Contoh:
    >>> extract_entities("ganti hrg gula jd 18rb", ["gula", "gula pasir"])
    Entities(produk='gula', harga=18000, periode=None, cabang=None)
"""
import itertools
import re
from dataclasses import dataclass

# ---------- Kamus (disalin dari data-science/intent/build_intent_dataset.py) ----------
# Layanan AI di-deploy terpisah dari folder data-science, jadi kamusnya disalin, bukan di-import.
# Bila Fadhillah mengubah kamus di generator, ubah juga di sini.

PERIODE = {
    "hari_ini": ["hari ini", "hr ini"],
    "kemarin": ["kemarin", "kmrn", "kemaren"],
    "7_hari_terakhir": ["7 hari terakhir", "seminggu terakhir", "tujuh hari terakhir"],
    "minggu_ini": ["minggu ini", "mgg ini", "pekan ini"],
    "minggu_lalu": ["minggu lalu", "minggu kemarin", "pekan lalu"],
    "bulan_ini": ["bulan ini", "bln ini"],
    "bulan_lalu": ["bulan lalu", "bulan kemarin", "bln lalu"],
    # Periode masa depan (untuk intent analisis_bisnis, misalnya "prediksi minggu depan")
    "besok": ["besok", "bsk"],
    "minggu_depan": ["minggu depan", "mgg depan", "pekan depan"],
    "bulan_depan": ["bulan depan", "bln depan"],
}

CABANG = {
    "alfiamart1": ["cabang 1", "cabang satu", "toko 1", "alfiamart 1", "cab 1"],
    "alfiamart2": ["cabang 2", "cabang dua", "toko 2", "alfiamart 2", "cab 2"],
}

# Singkatan yang dipakai owner saat chat. Dipakai untuk membuat semua variasi tulisan periode dan cabang.
SINGKATAN = {
    "minggu": ["mgg"], "bulan": ["bln"], "hari": ["hr"], "kemarin": ["kmrn", "kemaren"], "cabang": ["cab"],
}


@dataclass(frozen=True)
class Entities:
    produk: str | None = None    # nama produk persis seperti di daftar produk
    harga: int | None = None     # harga BARU dalam rupiah (bilangan bulat)
    periode: str | None = None   # mis. "kemarin", "minggu_ini"
    cabang: str | None = None    # "alfiamart1" atau "alfiamart2"


# ---------- Pencocokan frasa (produk, periode, cabang) ----------

def _variasi(frasa: str) -> set[str]:
    """Semua cara menulis frasa bila tiap kata boleh lengkap atau disingkat.
    Contoh: "bulan kemarin" -> {"bulan kemarin", "bln kemarin", "bulan kmrn", "bln kmrn", ...}"""
    pilihan = [[kata] + SINGKATAN.get(kata, []) for kata in frasa.split()]
    return {" ".join(kombinasi) for kombinasi in itertools.product(*pilihan)}


def _pola_kamus(kamus: dict[str, list[str]]) -> list[tuple[re.Pattern, str]]:
    """Ubah kamus menjadi daftar (regex, nilai). Frasa terpanjang dicocokkan dulu,
    supaya "minggu lalu" tidak terpotong menjadi "minggu"."""
    pasangan = {(v, kunci) for kunci, frasa in kamus.items() for f in frasa for v in _variasi(f)}
    urut = sorted(pasangan, key=lambda p: len(p[0]), reverse=True)
    return [(re.compile(rf"(?<!\w){re.escape(teks)}(?!\w)"), kunci) for teks, kunci in urut]


_POLA_PERIODE = _pola_kamus(PERIODE)
_POLA_CABANG = _pola_kamus(CABANG)


def _ambil_frasa(teks: str, daftar_pola: list[tuple[re.Pattern, str]]) -> tuple[str | None, str]:
    """Cari frasa pertama yang cocok. Mengembalikan (nilai, teks tanpa frasa itu)."""
    for pola, nilai in daftar_pola:
        if pola.search(teks):
            return nilai, pola.sub(" ", teks, count=1)
    return None, teks


def _ambil_produk(teks: str, nama_produk: list[str]) -> tuple[str | None, str]:
    """Cocokkan nama produk dari daftar, yang terpanjang dulu ("gula pasir" sebelum "gula")."""
    for nama in sorted({n.strip().lower() for n in nama_produk if n.strip()}, key=len, reverse=True):
        pola = re.compile(rf"(?<!\w){re.escape(nama)}(?!\w)")
        if pola.search(teks):
            return nama, pola.sub(" ", teks, count=1)
    return None, teks


# ---------- Harga ----------

_SATUAN = {"satu": 1, "dua": 2, "tiga": 3, "empat": 4, "lima": 5, "enam": 6, "tujuh": 7, "delapan": 8, "sembilan": 9}
_KATA_ANGKA = set(_SATUAN) | {"sepuluh", "sebelas", "belas", "puluh", "ratus", "seratus", "ribu", "seribu", "juta", "sejuta"}
_KATA_SKALA = {"ratus", "seratus", "ribu", "seribu", "juta", "sejuta"}


def terbilang_ke_angka(kata: list[str]) -> int:
    """Kata bilangan bahasa Indonesia menjadi angka.
    Contoh: ["delapan", "belas", "ribu", "lima", "ratus"] -> 18500"""
    total = 0      # bagian yang sudah dikalikan ribu/juta
    sekarang = 0   # bagian di bawah seribu yang sedang dihitung
    terakhir = 0   # angka satuan terakhir, untuk "dua puluh", "tiga ratus"
    for k in kata:
        if k in _SATUAN:
            terakhir = _SATUAN[k]
            sekarang += terakhir
            continue
        if k == "sepuluh":
            sekarang += 10
        elif k == "sebelas":
            sekarang += 11
        elif k == "belas":       # "delapan belas" = 8 + 10
            sekarang += 10
        elif k == "puluh":       # "dua puluh" = 2 x 10
            sekarang += terakhir * 9
        elif k == "ratus":       # "tiga ratus" = 3 x 100
            sekarang += terakhir * 99
        elif k == "seratus":
            sekarang += 100
        elif k == "seribu":
            total += 1000
        elif k == "ribu":
            total += (sekarang or 1) * 1000
            sekarang = 0
        elif k == "sejuta":
            total += 1_000_000
        elif k == "juta":
            total += (sekarang or 1) * 1_000_000
            sekarang = 0
        terakhir = 0
    return total + sekarang


def _angka_dari_teks(angka: str) -> float:
    """ "18.000" -> 18000, "18,5" -> 18.5, "18.5" -> 18.5, "1.250.000" -> 1250000 """
    if re.fullmatch(r"\d{1,3}(\.\d{3})+", angka):    # titik sebagai pemisah ribuan
        return float(angka.replace(".", ""))
    return float(angka.replace(",", "."))


_SKALA = {"rb": 1000, "ribu": 1000, "k": 1000, "jt": 1_000_000, "juta": 1_000_000}


def _harga_rp(angka: str, skala: str | None) -> float | None:
    """Angka setelah "Rp", dengan aturan yang sama seperti tanpa "Rp": 18000, 18.000 (titik pemisah ribuan), atau
    desimal yang diikuti rb/ribu/k/jt/juta (Rp18,5rb). Bentuk lain ("Rp18,500", "Rp18,5", "Rp18.000,00") tidak
    dikenali, sama dengan "18,500", supaya alur ubah harga bertanya balik, bukan mengusulkan Rp18."""
    if skala:
        return _angka_dari_teks(angka) * _SKALA[skala] if re.fullmatch(r"\d+(?:[.,]\d+)?", angka) else None
    return _angka_dari_teks(angka) if re.fullmatch(r"\d+|\d{1,3}(?:\.\d{3})+", angka) else None


# Bentuk harga dengan angka. Angka biasa yang pendek ("5 produk terlaris") sengaja TIDAK dianggap harga.
_POLA_HARGA_ANGKA = re.compile(
    r"(?<!\w)rp\.?\s?(?P<rp>\d[\d.,]*\d|\d)(?:\s?(?P<rpskala>rb|ribu|k|jt|juta)(?!\w))?"  # Rp18.000, rp 18000, Rp18,5rb
    r"|(?<!\w)(?P<rb>\d+(?:[.,]\d+)?)\s?(?:rb|ribu|k)(?!\w)"                # 18rb, 18,5rb, 18 ribu, 18k
    r"|(?<!\w)(?P<jt>\d+(?:[.,]\d+)?)\s?(?:jt|juta)(?!\w)"                  # 1,5jt, 2 juta
    r"|(?<![\w.,])(?P<titik>\d{1,3}(?:\.\d{3})+)(?![\w]|[.,]\d)"            # 18.000
    r"|(?<![\w.,])(?P<polos>\d{4,})(?![\w]|[.,]\d)"                         # 18000
    r"|(?<!\w)(?:jadi|jd|menjadi|dijadikan|ke)\s+(?P<setelah>\d{3})(?![\w]|[.,]\d)"  # "jadi 500"
)

# Angka tepat setelah "jadi" (juga "jd", "menjadi", "dijadikan"): harga tujuan. Bila bentuknya tidak dikenali pola di
# atas ("dari 17.000 jadi 18,500", "jadi 18,5", "jadi 18"), posisinya dicatat sebagai harga yang tidak dikenali.
_POLA_TUJUAN = re.compile(r"(?<!\w)(?:jadi|jd|menjadi|dijadikan)\s+(?P<angka>\d[\d.,]*\d|\d)")


def _semua_harga(teks: str) -> list[int | None]:
    """Semua harga di teks, urut sesuai posisinya. None = harga yang bentuk angkanya tidak dikenali, ditulis dengan
    "Rp" ("Rp18,500") atau tepat setelah "jadi"/"menjadi" ("jadi 18,500"); posisinya tetap dicatat, supaya harga
    sebelumnya tidak dianggap harga baru."""
    temuan: list[tuple[int, int | None]] = []  # (posisi, nilai)
    dikenali: list[tuple[int, int]] = []       # rentang teks yang cocok dengan _POLA_HARGA_ANGKA
    for m in _POLA_HARGA_ANGKA.finditer(teks):
        dikenali.append(m.span())
        if m["rp"]:
            nilai = _harga_rp(m["rp"], m["rpskala"])
            if nilai is None:
                # Teksnya tetap dibuang di bawah, jadi "500" di "Rp18,500" tidak terbaca sebagai harga lain.
                temuan.append((m.start(), None))
                continue
        elif m["rb"]:
            nilai = _angka_dari_teks(m["rb"]) * 1000
        elif m["jt"]:
            nilai = _angka_dari_teks(m["jt"]) * 1_000_000
        else:
            nilai = _angka_dari_teks(m["titik"] or m["polos"] or m["setelah"])
        temuan.append((m.start(), round(nilai)))

    for m in _POLA_TUJUAN.finditer(teks):
        if not any(awal <= m.start("angka") < akhir for awal, akhir in dikenali):
            temuan.append((m.start("angka"), None))

    # Hapus harga berbentuk angka yang sudah ditemukan, supaya "32 ribu" tidak terbaca lagi
    # sebagai kata "ribu" (= 1000) di langkah berikutnya. Panjang teks dijaga agar posisi tetap sama.
    teks = _POLA_HARGA_ANGKA.sub(lambda m: " " * len(m.group()), teks)

    # Harga yang ditulis dengan kata ("sepuluh ribu"). Harus memuat kata skala (ratus/ribu/juta),
    # supaya "lima produk terlaris" tidak dianggap harga.
    for m in re.finditer(r"[a-z]+(?:\s+[a-z]+)*", teks):
        kata = m.group().split()
        i = 0
        while i < len(kata):
            if kata[i] not in _KATA_ANGKA:
                i += 1
                continue
            j = i
            while j < len(kata) and kata[j] in _KATA_ANGKA:
                j += 1
            rangkaian = kata[i:j]
            if _KATA_SKALA & set(rangkaian):
                posisi = m.start() + len(" ".join(kata[:i])) + (1 if i else 0)
                temuan.append((posisi, terbilang_ke_angka(rangkaian)))
            i = j
    return [nilai for _, nilai in sorted(temuan, key=lambda t: t[0]) if nilai is None or nilai > 0]


def _ambil_harga(teks: str) -> int | None:
    """Harga BARU. Bila ada lebih dari satu ("dari 17rb jadi 18rb"), yang dipakai adalah yang terakhir,
    karena owner biasanya menulis harga baru di akhir kalimat. Bila yang terakhir tidak dikenali
    ("dari Rp17.000 jadi Rp18,500", "dari 17.000 jadi 18,500"), hasilnya None: bot bertanya balik, bukan mengusulkan
    harga lama."""
    semua = _semua_harga(teks)
    return semua[-1] if semua else None


# ---------- Fungsi utama ----------

def extract_entities(message: str, product_names: list[str]) -> Entities:
    """Ambil produk, harga, periode, dan cabang dari pesan owner.

    product_names: daftar nama produk toko. Di aplikasi, daftar ini diambil dari GET /export/products.
    Entitas yang tidak ditemukan bernilai None.
    """
    teks = f" {message.lower()} "
    produk, teks = _ambil_produk(teks, product_names)
    periode, teks = _ambil_frasa(teks, _POLA_PERIODE)
    cabang, teks = _ambil_frasa(teks, _POLA_CABANG)
    harga = _ambil_harga(teks)
    return Entities(produk=produk, harga=harga, periode=periode, cabang=cabang)


def ada_nominal_harga(message: str) -> bool:
    """True bila pesan memuat nominal harga, termasuk yang bentuknya tidak dikenali ("Rp18,500", "jadi 18,500").
    Tanpa daftar produk (dipakai keputusan jalur chat, sebelum data diambil); periode dan cabang dibuang dulu seperti
    di extract_entities. Contoh: "cara naikin harga telor jadi 30rb" -> True, "cara naikin harga telor" -> False."""
    teks = f" {message.lower()} "
    _, teks = _ambil_frasa(teks, _POLA_PERIODE)
    _, teks = _ambil_frasa(teks, _POLA_CABANG)
    return bool(_semua_harga(teks))
