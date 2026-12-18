"""Pengaman topik: lapisan aturan sederhana SESUDAH model intent.

Masalahnya (uji AE-5, training/hasil_luar_konteks.md): model TF-IDF membaca kata, bukan makna. Pertanyaan di luar
urusan toko yang memakai kata seperti "berapa", "kapan", atau "cara" kadang ditebak sebagai urusan toko dengan
confidence tinggi, misalnya "gimana cara ganti oli motor?" menjadi tanya_panduan.

Aturannya: untuk intent tertentu, pesan harus memuat minimal satu kata yang khas untuk intent itu. Bila tidak ada,
pesan dianggap di luar konteks dan ditolak dengan sopan.

| Intent | Kata yang dicari |
|---|---|
| cek_penjualan, analisis_bisnis | kata urusan dagang: omzet, penjualan, laku, transaksi, untung, stok, cabang, ... |
| tanya_panduan | kata tentang aplikasi atau fiturnya: aplikasi, impor, csv, kasir, status, login, ... |
| tanya_produk (hanya bila tidak ada produk yang cocok) | kata urusan barang: harga, stok, barang, jual, ... |

Intent lain tidak dijaga: ubah_harga selalu butuh produk yang cocok, dan di_luar_konteks memang sudah menolak.

Daftar kata disusun dari isi intent di dataset (data-science/intent), bukan dari pertanyaan uji. Pengaruhnya pada
kalimat yang benar diukur dengan `python training/evaluasi_pengaman.py`.

File ini juga memuat daftar kata untuk keputusan jalur chat (app/chat_flow.py: tentukan_jalur): sapaan dan terima
kasih (`jenis_sapaan`), kata hasil penjualan, perbandingan, cara, dan harga untuk aturan penjualan sehari-hari,
penanda pertanyaan cara (`ada_penanda_cara`) untuk aturan cara, serta `ada_kata_hasil_penjualan` untuk syarat privasi
jaring pengaman RAG. Dampaknya diukur dengan `python training/uji_jalur.py`.
"""
import re

# Kata dicocokkan per kata utuh setelah huruf kecil. Akhiran "-nya" dibuang ("stoknya" -> "stok").
KATA_DAGANG = {
    # penjualan dan uang
    "omzet", "omset", "penjualan", "jualan", "jual", "dijual", "terjual", "laku", "laris", "terlaris", "transaksi",
    "trx", "pendapatan", "pemasukan", "pengeluaran", "untung", "keuntungan", "laba", "rugi", "margin", "nota",
    "revenue", "sales",
    # barang dan stok
    "produk", "barang", "item", "stok", "restock", "restok", "harga", "hrg", "kategori", "pembeli", "pelanggan",
    "customer", "belanja", "beli", "dibeli",
    # toko
    "toko", "cabang", "cab", "alfiamart", "kasir", "tren", "performa",
    # kata lain yang muncul di pertanyaan penjualan dan analisis di dataset
    "kejual", "metode", "bayar", "pembayaran", "laporan", "riwayat", "rame", "ramai", "sepi", "promo", "diskon",
    "struk", "duit", "uang", "habis", "kosong", "persediaan", "perkiraan", "distok", "pola", "pembelian",
}

KATA_APLIKASI = {
    "aplikasi", "app", "apk", "fitur", "menu", "dasbor", "dashboard", "halaman", "tombol", "tampilan",
    "impor", "import", "ekspor", "export", "csv", "excel", "file", "unggah", "upload",
    "kasir", "katalog", "pratinjau", "preview", "riwayat", "status", "sinkron", "sinkronisasi", "offline", "online",
    "login", "masuk", "logout", "akun", "password", "sandi", "pengguna", "user", "karyawan",
    "bot", "chatbot", "asisten", "notifikasi", "grafik", "lemot", "error",
    # usulan DS (12 Des): permintaan panduan langsung dan istilah fitur yang belum dikenali
    "faq", "panduan", "bantuan", "tutorial", "help", "petunjuk", "username", "nonaktif", "sku", "xlsx", "internet",
    "undo", "cadangan",
    # perintah aplikasi yang sering ditanyakan caranya
    "harga", "hrg", "produk", "barang", "stok", "transaksi", "trx", "cabang", "cab", "struk", "bayar", "pembayaran",
    "qris", "tunai", "transfer", "batal", "batalkan", "batalin", "dibatalkan", "dibatalin", "hapus", "tambah", "laporan",
    "perubahan", "nota", "pelanggan",
    # fitur kasir yang ditanyakan caranya (uji RAG 18 Des: "kembalian dihitung otomatis nggak?" ditolak)
    "kembalian", "rekening", "barcode", "scan", "cetak", "printer",
}

# ---------- Kata untuk keputusan jalur chat (app/chat_flow.py: tentukan_jalur) ----------

# Kata hasil penjualan. Dipakai aturan penjualan sehari-hari, dan pesan yang memuatnya tidak pernah dikirim ke jaring
# pengaman RAG (privasi R4: pesan penjualan tidak dikirim ke Gemini).
KATA_HASIL_PENJUALAN = {
    "omzet", "omset", "penjualan", "jualan", "laku", "laris", "terlaris", "rame", "ramai", "sepi", "pendapatan",
    "pemasukan", "transaksi", "trx", "untung", "keuntungan",
    # "hari ini dapet berapa?". Bentuk baku "dapat" sengaja tidak dimasukkan: terlalu umum ("dapat dicetak ulang?").
    "dapet",
}
KATA_PERBANDINGAN = {"naik", "turun", "dibanding", "dibandingkan", "banding", "lebih", "kenapa"}
# Pesan dengan kata ini tidak disentuh aturan penjualan: pertanyaan cara ("cara batalin transaksi kemarin") dan
# perintah harga tetap mengikuti tebakan model.
KATA_CARA = {
    "cara", "langkah", "tombol", "menu", "fitur", "batal", "batalin", "batalkan", "dibatalkan", "hapus", "edit",
    "cetak", "ekspor", "export", "download", "unduh",
}
KATA_HARGA = {"harga", "hrg"}
# Penanda pertanyaan cara untuk aturan cara (tentukan_jalur), dicocokkan per kata utuh: "caranya" dan "langkahnya"
# ikut (akhiran -nya dibuang), "secara" tidak.
PENANDA_CARA = {"cara", "langkah"}
KATA_UBAH_HARGA = {"ubah", "ganti", "naikin", "naikkan", "turunin", "turunkan", "revisi"}

# Sapaan dan terima kasih: pesan pendek yang HANYA berisi kata ini dibalas tanpa model dan tanpa API.
KATA_SAPAAN = {
    "halo", "hallo", "helo", "hello", "hai", "hay", "hi", "hey", "hei", "selamat", "met", "pagi", "siang", "sore",
    "malam", "assalamualaikum", "asalamualaikum", "salam", "warahmatullahi", "wabarakatuh", "wr", "wb", "permisi",
    "misi", "punten", "tes", "test", "testing", "p",
}
KATA_TERIMA_KASIH = {
    "makasih", "makasi", "mksh", "makacih", "terimakasih", "terima", "kasih", "thanks", "thank", "thx", "tq", "trims",
    "tengkyu",
}
KATA_PANGGILAN = {
    "bot", "kak", "ka", "kakak", "min", "mimin", "admin", "pak", "bu", "bapak", "ibu", "gan", "bang", "mas", "mbak",
    "mba", "sis", "bos", "boss", "asisten", "semua", "semuanya",
}
_PARTIKEL = {"ya", "yaa", "yah", "ok", "oke", "okay", "sip", "banyak", "deh", "dong", "nih", "you"}
MAKS_KATA_SAPAAN = 4

TOLAK_TOPIK_REPLY = ("Maaf, sepertinya itu di luar urusan toko. Saya bisa membantu harga dan stok produk, perubahan "
                     "harga, penjualan, dan cara memakai aplikasi.")


def _mirip(a: str, b: str) -> bool:
    """Beda paling banyak satu huruf (tambah, hapus, ganti, atau tukar dua huruf bersebelahan).
    Hanya untuk kata minimal 5 huruf, supaya typo seperti "osmet" dan "peenjualan" tetap dikenali."""
    if a == b:
        return True
    if min(len(a), len(b)) < 5 or abs(len(a) - len(b)) > 1:
        return False
    # jarak Damerau-Levenshtein terbatas (optimal string alignment)
    d = [[i + j if i * j == 0 else 0 for j in range(len(b) + 1)] for i in range(len(a) + 1)]
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] != b[j - 1]))
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)
    return d[-1][-1] <= 1


# Kata yang tidak boleh dicocokkan lewat typo satu huruf: "masak" bukan "masuk".
TANPA_TYPO = {"masuk"}
# "bot" di awal pesan sebagai sapaan ("bot, ...", "eh bot ...") tidak dihitung sebagai kata aplikasi, supaya
# "bot, cara masak rendang?" tidak lolos. "bot ini bisa bantu apa?" tetap dihitung.
_SAPAAN = re.compile(r"^\W*(?:(?:eh|halo|hai)\s+bot\b\W*|bot\s*,\s*)", re.I)


def _ada(teks: str, daftar: set[str]) -> bool:
    teks = _SAPAAN.sub("", teks)
    kata = _kata(teks)
    if kata & daftar:
        return True
    return any(_mirip(k, d) for k in kata if len(k) >= 5
               for d in daftar if len(d) >= 5 and d not in TANPA_TYPO)


def _kata(teks: str) -> set[str]:
    hasil = set()
    for k in re.findall(r"[a-z0-9]+", teks.lower()):
        hasil.add(k)
        if k.endswith("nya") and len(k) > 5:
            hasil.add(k[:-3])
    return hasil


def ada_kata_dagang(teks: str) -> bool:
    return _ada(teks, KATA_DAGANG)


def ada_kata_aplikasi(teks: str) -> bool:
    return _ada(teks, KATA_APLIKASI)


def kata_pesan(teks: str) -> set[str]:
    """Kata utuh huruf kecil, ditambah bentuk tanpa akhiran -nya ("caranya" -> "cara")."""
    return _kata(teks)


def ada_kata_hasil_penjualan(teks: str) -> bool:
    return bool(_kata(teks) & KATA_HASIL_PENJUALAN)


def ada_penanda_cara(teks: str) -> bool:
    """True bila pesan memuat "cara", "caranya", "langkah", atau "langkahnya" sebagai kata utuh ("secara" tidak)."""
    return bool(_kata(teks) & PENANDA_CARA)


def jenis_sapaan(teks: str) -> str | None:
    """"sapaan" atau "terima_kasih" bila pesan paling banyak 4 kata dan HANYA berisi sapaan atau ucapan terima kasih,
    boleh ditambah panggilan (bot, kak, min, pak, bu, ...) dan partikel (ya, oke, banyak). Selain itu None.
    Contoh: "halo bot", "pagi kak", "terima kasih ya" (sapaan); "halo, harga gula berapa?" (None)."""
    kata = re.findall(r"[a-z0-9]+", re.sub(r"['’`]", "", teks.lower()))
    if not 1 <= len(kata) <= MAKS_KATA_SAPAAN:
        return None
    if not all(k in KATA_SAPAAN or k in KATA_TERIMA_KASIH or k in KATA_PANGGILAN or k in _PARTIKEL for k in kata):
        return None
    if any(k in KATA_TERIMA_KASIH for k in kata):
        return "terima_kasih"
    if any(k in KATA_SAPAAN for k in kata):
        return "sapaan"
    return None   # hanya panggilan atau partikel ("bot", "oke"): biar model yang menebak


def lolos_topik(intent: str, teks: str) -> bool:
    """False bila pesan untuk intent ini tidak memuat satu pun kata khasnya (dianggap di luar konteks).
    tanya_produk dijaga terpisah di chat_flow, karena butuh hasil pencocokan produk dulu."""
    if intent in ("cek_penjualan", "analisis_bisnis"):
        return ada_kata_dagang(teks)
    if intent == "tanya_panduan":
        return ada_kata_aplikasi(teks)
    return True
