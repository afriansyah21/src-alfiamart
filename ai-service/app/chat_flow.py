"""Alur POST /v1/chat: tebak intent, ambil data, lalu susun jawaban per intent.

    pesan ─► classify() ─► confidence < ambang? ─► bertanya balik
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

from .config import settings
from .data_client import DataUnavailable, Product, get_data_source
from .domain_guard import TOLAK_TOPIK_REPLY, ada_kata_dagang, lolos_topik
from .entities import extract_entities
from .jawab_penjualan import jawab_penjualan
from .product_match import match_products
from .rag import get_rag
from .ringkasan import nama_cabang, rupiah
from .schemas import ChatData, PriceProposal, PriceRevert, Source
from .stub import (
    CLARIFY_REPLY, FALLBACK_NOTE, NO_DATA_REPLY, StubScenario, classify, sample_reply_penjualan,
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


# ---------- Pintu utama ----------

async def build_chat_data(message: str, channel: str, scenario: StubScenario | None) -> ChatData:
    intent, confidence = classify(message)
    if confidence < settings.intent_threshold:
        # Model ragu: lebih aman bertanya balik daripada menjalankan intent yang salah,
        # misalnya menyiapkan usulan ubah harga padahal owner hanya bertanya.
        return ChatData(intent=intent, confidence=confidence, reply=CLARIFY_REPLY)

    if not lolos_topik(intent, message):
        # Pengaman topik (app/domain_guard.py): model yakin, tetapi pesan tidak memuat satu pun kata khas intent itu,
        # misalnya "gimana cara ganti oli motor?" yang ditebak tanya_panduan. Ditolak dengan sopan.
        logger.info("pengaman topik: tebakan model %s diganti di_luar_konteks", intent)
        return ChatData(intent="di_luar_konteks", confidence=confidence, reply=TOLAK_TOPIK_REPLY)

    needs_data = intent in ("tanya_produk", "ubah_harga", "cek_penjualan", "analisis_bisnis")
    if scenario == "no_data" and needs_data:
        # Simulasi data dari Express gagal diambil: tetap jawab, tanpa angka (sesi 2c)
        return ChatData(intent=intent, confidence=confidence, reply=NO_DATA_REPLY, fallback=True)

    try:
        if intent == "tanya_produk":
            hasil = await _tanya_produk(message)
        elif intent == "ubah_harga":
            hasil = await _ubah_harga(message)
        elif intent == "tanya_panduan":
            hasil = await _tanya_panduan(message)
        elif intent == "di_luar_konteks":
            hasil = Jawaban(TOLAK_REPLY)
        else:
            # cek_penjualan dan analisis_bisnis. Sumber diambil sekali, supaya pemeriksaan is_sample dan jawabannya
            # memakai sumber yang sama.
            sumber = get_data_source()
            if sumber.is_sample:
                # jawaban contoh hanya saat memakai data contoh
                hasil = Jawaban(sample_reply_penjualan(intent))
            else:
                # Data asli: angka dari kode, kalimat dari LLM lewat penjaga (app/jawab_penjualan.py)
                penjualan = await jawab_penjualan(intent, message, sumber)
                hasil = Jawaban(penjualan.reply, fallback=penjualan.fallback)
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
