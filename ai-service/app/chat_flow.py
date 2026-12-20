"""Alur POST /v1/chat: tentukan jalur, ambil data, lalu susun jawaban per intent.

    Keputusan jalur ada di SATU fungsi, tentukan_jalur (tanpa API; dipakai juga training/uji_jalur.py dan uji_rag.py):
    pesan ─► (a) hanya sapaan / terima kasih (maks. 4 kata)? ─► balasan tetap tanpa model (tanya_panduan)
          ─► classify()
          ─► aturan cara: penanda cara (cara, caranya, langkah) + lolos pengaman topik tanya_panduan + tanpa nominal
                 harga + bukan permintaan saran (biar/supaya/agar bersama kata hasil penjualan), dan tebakan
                 cek_penjualan / analisis_bisnis / tanya_produk / ubah_harga, tanya_panduan yang ragu, atau
                 di_luar_konteks dengan kata harga? ─► tanya_panduan
          ─► (b) bertanya balik, ditolak pengaman topik, atau ditebak di_luar_konteks / tanya_produk, DAN ada kata hasil
                 penjualan + periode (tanpa kata harga, perintah ubah harga, atau kata cara)?
                 ─► cek_penjualan (analisis_bisnis bila ada kata perbandingan)
          ─► confidence < ambang?
                 ├─ (d) lolos pengaman topik tanya_panduan dan tanpa kata hasil penjualan ─► jaring pengaman RAG:
                 │      RAG menjawab (rag/template) = tanya_panduan; selain itu bertanya balik
                 └─ selain itu ─► bertanya balik
          ─► pengaman topik menolak? ─► di_luar_konteks
          ─► intent model:
                │
                ├─ tanya_produk    ─► data produk     ─► harga dan stok
                ├─ ubah_harga      ─► data produk     ─► usulan harga (PriceProposal)
                │   (batal/kembalikan) ─► riwayat harga ─► usulan pembatalan (PriceRevert)
                ├─ tanya_panduan   ─► RAG FAQ (app/rag.py) bila RAG_ENABLED=true; tidak ketemu/nonaktif = link FAQ
                ├─ di_luar_konteks ─► penolakan sopan
                │   (pengaman topik: tebakan lain tanpa kata khas intentnya juga ditolak, lihat domain_guard.py)
                └─ cek_penjualan, analisis_bisnis ─► data transaksi ─► angka dari kode, kalimat LLM lewat penjaga
                    (jawab_penjualan.py; LLM gagal/ditolak = template, fallback: true; data contoh = jawaban contoh)

Prinsip:
- AI tidak pernah mengubah harga. AI hanya mengusulkan; owner menyimpan lewat pratinjau di dasbor.
- Saat ragu (produk tidak ketemu, lebih dari satu produk cocok, harga tidak ada), bot bertanya balik, bukan menebak.
- Data gagal diambil bukan error: jawaban NO_DATA_REPLY dengan fallback: true.
"""
import logging
from dataclasses import dataclass, field
from typing import Literal

from .config import settings
from .data_client import DataUnavailable, Product, get_data_source
from .domain_guard import (
    KATA_CARA, KATA_HARGA, KATA_HASIL_PENJUALAN, KATA_PERBANDINGAN, KATA_UBAH_HARGA, TOLAK_TOPIK_REPLY,
    ada_kata_dagang, ada_kata_hasil_penjualan, ada_penanda_cara, jenis_sapaan, kata_pesan, lolos_topik,
)
from .entities import ada_nominal_harga, extract_entities
from .jawab_penjualan import jawab_penjualan
from .product_match import match_products
from .rag import get_rag
from .ringkasan import nama_cabang, rupiah
from .schemas import ChatData, Intent, PriceProposal, PriceRevert, Source
from .stub import (
    CLARIFY_REPLY, FALLBACK_NOTE, NO_DATA_REPLY, SAPAAN_REPLY, TERIMA_KASIH_REPLY, StubScenario, classify,
    sample_reply_penjualan,
)

logger = logging.getLogger("ai-service.chat")

MAKS_DAFTAR = 5   # produk yang disebut dalam satu jawaban
TOLAK_REPLY = "Maaf, saya hanya bisa membantu urusan toko: harga, stok, penjualan, dan cara memakai aplikasi."


@dataclass
class Jawaban:
    reply: str
    action: PriceProposal | PriceRevert | None = None
    sources: list[Source] = field(default_factory=list)
    luar_konteks: bool = False   # True = pengaman topik menilai pesan ini bukan urusan toko
    fallback: bool = False       # True = teks template karena LLM gagal atau ditolak penjaga (jawaban penjualan)


def _sumber(p: Product) -> Source:
    return Source(type="product", id=p.sku, title=p.name)


def _daftar(produk: list[Product], dengan_harga: bool) -> str:
    """ "Gula pasir 1 kg (Rp17.500), Gula merah (Rp12.000), dan 3 lainnya" """
    nama = [f"{p.name} ({rupiah(p.price)})" if dengan_harga else p.name for p in produk[:MAKS_DAFTAR]]
    sisa = len(produk) - MAKS_DAFTAR
    if sisa > 0:
        return ", ".join(nama) + f", dan {sisa} lainnya"
    return nama[0] if len(nama) == 1 else ", ".join(nama[:-1]) + " dan " + nama[-1]


# ---------- tanya_produk ----------

async def _tanya_produk(message: str) -> Jawaban:
    produk = await get_data_source().products()
    cocok = match_products(message, produk)
    if not cocok and not ada_kata_dagang(message):
        # Tidak ada produk yang cocok DAN tidak ada kata urusan barang ("jam berapa sekarang di Tokyo?"):
        # kemungkinan besar bukan pertanyaan produk, jadi ditolak, bukan dijawab "produk belum ada".
        return Jawaban(TOLAK_TOPIK_REPLY, luar_konteks=True)
    if not cocok:
        return Jawaban("Maaf, produk itu belum ada di daftar produk toko. Coba tulis nama produknya lebih lengkap, "
                       'misalnya "harga gula pasir 1 kg".')
    if len(cocok) > 1:
        # Untuk pertanyaan, menampilkan semua pilihan lebih membantu daripada bertanya balik.
        return Jawaban(f"Ada {len(cocok)} produk yang cocok: {_daftar(cocok, dengan_harga=True)}.",
                       sources=[_sumber(p) for p in cocok[:MAKS_DAFTAR]])

    p = cocok[0]
    teks = f"Harga {p.name} saat ini {rupiah(p.price)}" + (f" per {p.unit}" if p.unit else "") + "."
    cabang = extract_entities(message, [p.name]).cabang
    stok = {"alfiamart1": p.stock_alfiamart1, "alfiamart2": p.stock_alfiamart2}
    if cabang and stok.get(cabang) is not None:
        teks += f" Stok di {nama_cabang(cabang)} ada {stok[cabang]}."
    elif any(v is not None for v in stok.values()):
        bagian = [f"{nama_cabang(c)} ada {n}" for c, n in stok.items() if n is not None]
        teks += " Stoknya: " + ", ".join(bagian) + "."
    return Jawaban(teks, sources=[_sumber(p)])


# ---------- ubah_harga ----------

def _wants_revert(message: str) -> bool:
    text = message.lower()
    return any(k in text for k in ("batal", "kembalikan", "undo"))


async def _ubah_harga(message: str) -> Jawaban:
    data = get_data_source()
    produk = await data.products(fresh=True)
    cocok = match_products(message, produk)
    if not cocok:
        return Jawaban("Produk yang mau diubah harganya belum saya temukan. Tulis nama produk dan harga barunya, "
                       'misalnya "ubah harga gula pasir 1 kg jadi 18rb".')
    if len(cocok) > 1:
        return Jawaban(f"Ada beberapa produk yang cocok: {_daftar(cocok, dengan_harga=True)}. "
                       "Produk yang mana yang mau diubah harganya?",
                       sources=[_sumber(p) for p in cocok[:MAKS_DAFTAR]])
    p = cocok[0]

    if _wants_revert(message):
        riwayat = [r for r in await data.price_history(p.id) if not r.reverted]
        if not riwayat:
            return Jawaban(f"Belum ada perubahan harga {p.name} yang bisa dibatalkan.", sources=[_sumber(p)])
        terakhir = riwayat[0]  # backend hanya mengizinkan pembatalan perubahan TERAKHIR yang belum dibatalkan
        if terakhir.old_price is None:
            return Jawaban(f"Perubahan terakhir {p.name} adalah saat produk ditambahkan, jadi tidak bisa dibatalkan.",
                           sources=[_sumber(p)])
        return Jawaban(
            f"Saya siapkan pembatalan perubahan harga {p.name}: dari {rupiah(p.price)} kembali ke "
            f"{rupiah(terakhir.old_price)}.",
            action=PriceRevert(history_id=terakhir.id, product_id=p.id, sku=p.sku, name=p.name,
                               current_price=p.price, revert_to_price=terakhir.old_price),
            sources=[_sumber(p)])

    harga = extract_entities(message, [p.name]).harga
    if harga is None:
        return Jawaban(f'Harga baru {p.name} berapa? Contoh: "ubah harga {p.name.lower()} jadi 18rb".',
                       sources=[_sumber(p)])
    if harga == p.price:
        return Jawaban(f"Harga {p.name} sudah {rupiah(p.price)}, jadi tidak perlu diubah.", sources=[_sumber(p)])

    teks = f"Saya siapkan perubahan harga {p.name} dari {rupiah(p.price)} menjadi {rupiah(harga)}."
    if p.price and abs(harga - p.price) / p.price > 0.5:
        teks += " Perubahannya lebih dari 50%, mohon dicek lagi angkanya."
    return Jawaban(teks, action=PriceProposal(product_id=p.id, sku=p.sku, name=p.name, old_price=p.price, new_price=harga),
                   sources=[_sumber(p)])


# ---------- tanya_panduan ----------

def _link_faq(fallback: bool = False) -> Jawaban:
    if settings.faq_url:
        teks = f"Panduan memakai aplikasi ada di dokumen FAQ: {settings.faq_url}"
    else:
        teks = "Panduan memakai aplikasi ada di dokumen FAQ toko. Minta tautannya ke tim pengembang."
    return Jawaban(teks, sources=[Source(type="guide", id="faq", title="Panduan penggunaan aplikasi")], fallback=fallback)


async def _tanya_panduan(message: str) -> Jawaban:
    # RAG FAQ (AE-4) bila dinyalakan dan index-nya cocok; bila tidak, penunjuk arah ke dokumen FAQ seperti sebelumnya.
    rag = get_rag()
    if rag is None:
        return _link_faq()
    hasil = await rag.jawab(message)
    if hasil.teks is None:
        # Tautan FAQ. fallback false: tidak ada potongan FAQ yang cukup mirip (status rendah) atau LLM menjawab
        # TIDAK_ADA (tidak_ada). fallback true: embedding gagal (embedding_gagal), atau LLM gagal / ditolak penjaga
        # dan skor teratas di bawah RAG_TEMPLATE_MIN_SCORE (llm_gagal).
        return _link_faq(fallback=hasil.fallback)
    return Jawaban(hasil.teks, sources=hasil.sources, fallback=hasil.fallback)


# ---------- Keputusan jalur ----------

JenisJalur = Literal["sapaan", "terima_kasih", "tanya_balik", "tolak_topik", "intent", "jaring_rag"]

# Confidence untuk intent yang ditentukan aturan, bukan model (sapaan, aturan cara, dan penjualan sehari-hari). Aturan
# tidak punya probabilitas; nilainya sama dengan aturan kata kunci di app/stub.py (classify tanpa model).
KEYAKINAN_ATURAN = 0.9

# Kata tujuan. Bersama kata hasil penjualan, pesan cara meminta saran bisnis, bukan panduan aplikasi ("Gimana caranya
# biar omzet cabang satu naik?"), jadi aturan cara tidak berlaku.
KATA_TUJUAN = {"biar", "supaya", "agar"}


@dataclass(frozen=True)
class Jalur:
    """Keputusan jalur satu pesan, diambil tanpa memanggil API. Dipakai build_chat_data, training/uji_jalur.py, dan
    training/uji_rag.py, supaya angka uji selalu sama dengan perilaku layanan.

    jenis:
    - sapaan, terima_kasih : balasan tetap tanpa model (intent tanya_panduan)
    - tanya_balik          : model ragu, bot bertanya balik
    - tolak_topik          : pengaman topik menolak tebakan model (intent di_luar_konteks)
    - intent               : dijawab sesuai `intent` (dari model, atau dari aturan bila `aturan` diisi)
    - jaring_rag           : model ragu, tetapi pesan mirip pertanyaan panduan: coba RAG dulu; bila RAG tidak menjawab,
                             bertanya balik dengan intent `tebakan`
    """
    jenis: JenisJalur
    intent: Intent                 # intent di respons (jaring_rag: bila RAG menjawab)
    confidence: float              # confidence di respons
    tebakan: Intent | None = None  # tebakan model; None bila model tidak dipanggil (sapaan)
    keyakinan_model: float = 0.0   # confidence tebakan model (untuk log dan uji)
    aturan: str = ""               # "cara" atau "penjualan" bila intent dari aturan cara / penjualan sehari-hari


def pertanyaan_cara(message: str, intent: Intent, ragu: bool) -> bool:
    """Aturan cara: True bila pesan diarahkan ke tanya_panduan walaupun model menebak intent lain.

    Syarat: pesan memuat penanda cara sebagai kata utuh (cara, caranya, langkah; "secara" tidak), lolos pengaman topik
    untuk tanya_panduan, TIDAK memuat nominal harga ("cara naikin harga telor jadi 30rb" tetap ke alur ubah harga), dan
    bukan permintaan saran bisnis: biar, supaya, atau agar bersama kata hasil penjualan ("Gimana caranya biar omzet
    cabang satu naik?" tetap mengikuti tebakan model).
    Tebakan yang diubah: cek_penjualan, analisis_bisnis, tanya_produk, dan ubah_harga (yakin atau ragu), serta
    tanya_panduan yang ragu. Tebakan di_luar_konteks hanya diubah bila pesan memuat kata harga ("cara naikin harga
    telor"), karena pola "cara ..." dengan kata aplikasi umum (akun, password, aplikasi, rekening) juga dipakai
    pertanyaan di luar konteks: 20 kalimat di_luar_konteks di dataset, misalnya "Cara ganti password wifi rumah"."""
    if intent == "tanya_panduan" and not ragu:
        return False   # sudah ke panduan
    kata = kata_pesan(message)
    if intent == "di_luar_konteks" and not kata & KATA_HARGA:
        return False
    if kata & KATA_TUJUAN and ada_kata_hasil_penjualan(message):
        return False   # permintaan saran bisnis
    return (ada_penanda_cara(message) and lolos_topik("tanya_panduan", message)
            and not ada_nominal_harga(message))


def intent_penjualan(message: str) -> Intent | None:
    """Aturan penjualan sehari-hari (R10): cek_penjualan atau analisis_bisnis, atau None bila aturan tidak berlaku.

    Berlaku bila pesan memuat kata hasil penjualan ("rame", "laris", "omzet", ...) DAN periode yang dikenali
    extract_entities ("kemarin", "minggu ini", ...). Ke analisis_bisnis bila ada kata perbandingan (naik, turun,
    dibanding, lebih, kenapa). Tidak berlaku untuk pesan dengan kata harga, perintah ubah harga (kata kerja ubah harga
    atau nominal harga), atau kata cara ("cara batalin transaksi kemarin" tetap pertanyaan panduan)."""
    kata = kata_pesan(message)
    if not kata & KATA_HASIL_PENJUALAN or kata & (KATA_HARGA | KATA_UBAH_HARGA | KATA_CARA):
        return None
    entitas = extract_entities(message, [])
    if entitas.periode is None or entitas.harga is not None:
        return None
    return "analisis_bisnis" if kata & KATA_PERBANDINGAN else "cek_penjualan"


def tentukan_jalur(message: str) -> Jalur:
    """Urutan: (a) sapaan, (model), aturan cara, (b) penjualan sehari-hari, ragu: (d) jaring pengaman RAG atau
    bertanya balik, pengaman topik, lalu intent model."""
    sapaan = jenis_sapaan(message)
    if sapaan:
        return Jalur(sapaan, "tanya_panduan", KEYAKINAN_ATURAN)

    intent, confidence = classify(message)
    ragu = confidence < settings.intent_threshold
    # Aturan cara tidak bertabrakan dengan (b): aturan penjualan tidak berlaku untuk pesan dengan kata cara.
    if pertanyaan_cara(message, intent, ragu):
        return Jalur("intent", "tanya_panduan", KEYAKINAN_ATURAN, intent, confidence, aturan="cara")
    ditolak = not ragu and not lolos_topik(intent, message)

    # (b) Hanya untuk pesan yang tadinya bertanya balik, ditolak pengaman topik, atau ditebak di_luar_konteks /
    # tanya_produk. Tebakan yakin ubah_harga, tanya_panduan, cek_penjualan, dan analisis_bisnis tidak disentuh.
    if ragu or ditolak or intent in ("di_luar_konteks", "tanya_produk"):
        aturan = intent_penjualan(message)
        if aturan:
            return Jalur("intent", aturan, KEYAKINAN_ATURAN, intent, confidence, aturan="penjualan")

    if ragu:
        # (d) Jaring pengaman RAG: pesan lolos pengaman topik untuk tanya_panduan dan TIDAK memuat kata hasil
        # penjualan (privasi R4: pesan penjualan tidak dikirim ke Gemini). Selain itu bertanya balik, lebih aman
        # daripada menjalankan intent yang salah (misalnya menyiapkan usulan harga padahal owner hanya bertanya).
        if lolos_topik("tanya_panduan", message) and not ada_kata_hasil_penjualan(message):
            return Jalur("jaring_rag", "tanya_panduan", confidence, intent, confidence)
        return Jalur("tanya_balik", intent, confidence, intent, confidence)
    if ditolak:
        # Pengaman topik (app/domain_guard.py): model yakin, tetapi pesan tidak memuat satu pun kata khas intent itu,
        # misalnya "gimana cara ganti oli motor?" yang ditebak tanya_panduan. Ditolak dengan sopan.
        return Jalur("tolak_topik", "di_luar_konteks", confidence, intent, confidence)
    return Jalur("intent", intent, confidence, intent, confidence)


async def _jaring_rag(message: str, jalur: Jalur) -> Jawaban | None:
    """Jawaban RAG untuk pesan yang membuat model ragu, atau None (bertanya balik). Ambang skor tetap RAG_MIN_SCORE.
    Hanya status rag dan template yang dipakai; rendah, tidak_ada, llm_gagal, embedding_gagal, atau RAG mati = None."""
    rag = get_rag()
    status = "rag_nonaktif" if rag is None else None
    hasil = None if rag is None else await rag.jawab(message)
    dijawab = hasil is not None and hasil.status in ("rag", "template")
    # Tanpa isi pesan: hanya tebakan model, status RAG, dan keputusannya.
    logger.info("jaring pengaman RAG: tebakan model %s %.2f, status %s, %s", jalur.tebakan, jalur.keyakinan_model,
                status or hasil.status, "dijawab tanya_panduan" if dijawab else "bertanya balik")
    return Jawaban(hasil.teks, sources=hasil.sources, fallback=hasil.fallback) if dijawab else None


async def _jawab_intent(intent: Intent, message: str) -> Jawaban:
    if intent == "tanya_produk":
        return await _tanya_produk(message)
    if intent == "ubah_harga":
        return await _ubah_harga(message)
    if intent == "tanya_panduan":
        return await _tanya_panduan(message)
    if intent == "di_luar_konteks":
        return Jawaban(TOLAK_REPLY)
    # cek_penjualan dan analisis_bisnis. Sumber diambil sekali, supaya pemeriksaan is_sample dan jawabannya memakai
    # sumber yang sama.
    sumber = get_data_source()
    if sumber.is_sample:
        # jawaban contoh hanya saat memakai data contoh
        return Jawaban(sample_reply_penjualan(intent))
    # Data asli: angka dari kode, kalimat dari LLM lewat penjaga (app/jawab_penjualan.py)
    penjualan = await jawab_penjualan(intent, message, sumber)
    return Jawaban(penjualan.reply, fallback=penjualan.fallback)


# ---------- Pintu utama ----------

async def build_chat_data(message: str, channel: str, scenario: StubScenario | None) -> ChatData:
    jalur = tentukan_jalur(message)
    intent, confidence = jalur.intent, jalur.confidence
    if jalur.jenis in ("sapaan", "terima_kasih"):
        logger.info("sapaan dibalas tanpa model: %s", jalur.jenis)
        reply = SAPAAN_REPLY if jalur.jenis == "sapaan" else TERIMA_KASIH_REPLY
        return ChatData(intent=intent, confidence=confidence, reply=reply)
    if jalur.jenis == "tanya_balik":
        return ChatData(intent=intent, confidence=confidence, reply=CLARIFY_REPLY)
    if jalur.jenis == "tolak_topik":
        logger.info("pengaman topik: tebakan model %s diganti di_luar_konteks", jalur.tebakan)
        return ChatData(intent=intent, confidence=confidence, reply=TOLAK_TOPIK_REPLY)

    if jalur.jenis == "jaring_rag":
        hasil = await _jaring_rag(message, jalur)
        if hasil is None:
            return ChatData(intent=jalur.tebakan, confidence=confidence, reply=CLARIFY_REPLY)
    else:
        if jalur.aturan:
            logger.info("aturan %s: tebakan model %s %.2f diganti %s", jalur.aturan, jalur.tebakan,
                        jalur.keyakinan_model, intent)
        needs_data = intent in ("tanya_produk", "ubah_harga", "cek_penjualan", "analisis_bisnis")
        if scenario == "no_data" and needs_data:
            # Simulasi data dari Express gagal diambil: tetap jawab, tanpa angka (sesi 2c)
            return ChatData(intent=intent, confidence=confidence, reply=NO_DATA_REPLY, fallback=True)
        try:
            hasil = await _jawab_intent(intent, message)
        except DataUnavailable as e:
            logger.warning("Data chatbot tidak bisa diambil (%s): intent=%s", e, intent)
            return ChatData(intent=intent, confidence=confidence, reply=NO_DATA_REPLY, fallback=True)
        if hasil.luar_konteks:
            logger.info("pengaman topik: tebakan model %s diganti di_luar_konteks", intent)
            return ChatData(intent="di_luar_konteks", confidence=confidence, reply=hasil.reply)

    reply = hasil.reply
    if hasil.action is not None:
        # Telegram tidak bisa menampilkan kartu "Buka pratinjau" (sesi 2b)
        reply += " Buka dasbor untuk memeriksa dan menyimpannya." if channel == "telegram" else " Silakan cek di pratinjau."
    fallback = scenario == "fallback"
    if fallback:
        reply += FALLBACK_NOTE   # hanya skenario uji; template penjualan sudah diberi label "Jawaban cadangan" oleh UI
    return ChatData(intent=intent, confidence=confidence, reply=reply, action=hasil.action,
                    sources=hasil.sources, fallback=fallback or hasil.fallback)
