"""RAG FAQ untuk intent tanya_panduan (AE-4): jawaban cara memakai aplikasi dari dokumen FAQ.

    Di laptop (sekali, setiap FAQ berubah):  python training/bangun_index_faq.py
        knowledge/faq/*.md ─► dipotong per "## pertanyaan" ─► embedding Gemini ─► knowledge/faq_index.npz

    Saat layanan menyala:
        file .md + faq_index.npz ─► diperiksa cocok (model, dimensi, sidik isi) ─► index vektor di memori (FAISS)
        Server TIDAK memanggil API untuk membuat index.

    Setiap pertanyaan tanya_panduan:
        pertanyaan ─► embedding (1 panggilan) ─► cari potongan termirip
            ├─ skor di bawah RAG_MIN_SCORE   ─► None: chat_flow membalas tautan FAQ (fallback false)
            ├─ embedding gagal               ─► None: tautan FAQ (fallback true)
            └─ cukup mirip ─► LLM menulis jawaban HANYA dari potongan itu ─► penjaga
                  ├─ lolos                    ─► jawaban + sources (potongan yang dipakai)
                  ├─ LLM bilang TIDAK_ADA     ─► None: tautan FAQ (fallback false)
                  └─ LLM gagal / ditolak
                        ├─ skor teratas minimal RAG_TEMPLATE_MIN_SCORE ─► isi potongan teratas apa adanya (fallback true)
                        └─ di bawahnya                                 ─► None: tautan FAQ (fallback true)

    RAG_TEMPLATE_MIN_SCORE (bawaan 0,75, tidak pernah di bawah RAG_MIN_SCORE): tanpa LLM yang menyaring, potongan yang
    hanya mirip topiknya bisa dikirim apa adanya walau tidak menjawab pertanyaan (uji 17 Des: "nulis harga di chat
    formatnya gimana", skor 0,712, dijawab template). Status log: "template" atau "llm_gagal".

Aturan yang diikuti (CLAUDE.md):
- Semua panggilan Gemini lewat app/llm_client.py (write dan embed).
- Teks LLM selalu lewat penjaga: markdown dibuang, maksimal 1000 karakter, dan angka yang tidak ada di potongan FAQ ditolak.
- Log tidak memuat pertanyaan owner, prompt, atau jawaban; hanya status, skor, dan id potongan.
- Privasi: pertanyaan tanya_panduan dikirim ke Gemini (pengecualian yang disepakati tim). Intent lain tidak.
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import numpy as np

from .config import settings
from .guard import angka_asing, potong, rapikan
from .llm_client import get_llm
from .schemas import Source

logger = logging.getLogger("ai-service.rag")

AI_SERVICE_DIR = Path(__file__).resolve().parents[1]
FAQ_DIR = AI_SERVICE_DIR / "knowledge" / "faq"
INDEX_PATH = AI_SERVICE_DIR / "knowledge" / "faq_index.npz"

TOP_K = 3                 # potongan yang dikirim ke LLM paling banyak
SELISIH_SUMBER = 0.03     # sumber yang ditampilkan: skor paling banyak sekian di bawah skor teratas
EMBED_BATAS_S = 3.0       # embedding pertanyaan; sisa anggaran 15 detik Express untuk LLM (8 detik) dan cadangan
MAKS_TOKEN_JAWABAN = 400
PENANDA_TIDAK_ADA = "TIDAK_ADA"

_POLA_CEK_FS = re.compile(r"\s*\*\*\[cek FS[^\]]*\]\*\*")


# ---------- Potongan FAQ ----------

@dataclass(frozen=True)
class Potongan:
    id: str      # mis. "faq-06-mode-offline-2", dipakai di sources dan log
    judul: str   # teks judul "## ...", yaitu pertanyaannya
    isi: str     # jawaban tanpa baris "Sumber:" dan tanpa penanda [cek FS]

    @property
    def teks(self) -> str:
        """Teks yang dibuat embedding-nya dan dikirim ke LLM."""
        return f"{self.judul}\n{self.isi}"


def _bersihkan(baris: list[str]) -> str:
    isi = "\n".join(baris).strip()
    return re.sub(r"\n{3,}", "\n\n", _POLA_CEK_FS.sub("", isi))


def baca_potongan(folder: Path = FAQ_DIR) -> list[Potongan]:
    """Potong semua file FAQ per judul "## ". README.md di folder itu tidak ikut (isinya aturan format)."""
    hasil: list[Potongan] = []
    for file in sorted(folder.glob("*.md")):
        if file.name.lower() == "readme.md":
            continue
        bagian: list[tuple[str, list[str]]] = []   # (judul, baris isi) per pertanyaan
        for line in file.read_text(encoding="utf-8").splitlines():
            if line.startswith("## "):
                bagian.append((line[3:].strip(), []))
            elif line.startswith("# ") or line.strip().startswith("Sumber:"):
                continue   # judul file dan baris sumber hanya untuk pemeriksa, tidak dikirim ke model
            elif bagian:
                bagian[-1][1].append(line)
        for nomor, (judul, baris) in enumerate(bagian, 1):
            isi = _bersihkan(baris)
            if judul and isi:
                hasil.append(Potongan(f"faq-{file.stem}-{nomor}", judul, isi))
    return hasil


def sidik(potongan: list[Potongan]) -> str:
    """Sidik isi FAQ. Bila FAQ diubah tetapi index tidak dibuat ulang, sidiknya berbeda dan RAG tidak dinyalakan."""
    h = hashlib.sha256()
    for p in potongan:
        h.update(p.id.encode())
        h.update(b"\0")
        h.update(p.teks.encode())
        h.update(b"\0")
    return h.hexdigest()[:16]


# ---------- Index vektor ----------

def normalisasi(vektor: np.ndarray) -> np.ndarray:
    """Panjang vektor dijadikan 1, supaya hasil kali titik = kemiripan cosine (wajib untuk vektor yang dipendekkan/MRL)."""
    vektor = np.asarray(vektor, dtype=np.float32)
    panjang = np.linalg.norm(vektor, axis=-1, keepdims=True)
    return vektor / np.where(panjang == 0, 1, panjang)


def simpan_index(path: Path, vektor: np.ndarray, *, model: str, dimensi: int, sidik_faq: str, ids: list[str]) -> None:
    meta = {"model": model, "dimensi": dimensi, "sidik": sidik_faq, "ids": ids}
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as f:   # file handle: np.savez tidak menambah akhiran .npz sendiri
        np.savez(f, vektor=normalisasi(vektor), meta=np.array(json.dumps(meta)))


def muat_index(path: Path) -> tuple[np.ndarray, dict]:
    with np.load(path, allow_pickle=False) as data:
        return data["vektor"].astype(np.float32), json.loads(str(data["meta"]))


class PencariVektor:
    """Vector database di memori. FAISS (IndexFlatIP, kemiripan cosine untuk vektor ternormalisasi) bila terpasang;
    bila tidak, perhitungan yang sama dengan numpy, supaya layanan tetap jalan."""

    def __init__(self, vektor: np.ndarray):
        self.vektor = normalisasi(vektor)
        try:
            import faiss  # noqa: PLC0415 - opsional
        except ImportError:
            self._faiss, self.mesin = None, "numpy"
        else:
            self._faiss = faiss.IndexFlatIP(self.vektor.shape[1])
            self._faiss.add(self.vektor)
            self.mesin = "faiss"

    def cari(self, query: np.ndarray, k: int) -> list[tuple[int, float]]:
        q = normalisasi(query).reshape(1, -1)
        k = min(k, len(self.vektor))
        if self._faiss is not None:
            skor, posisi = self._faiss.search(q, k)
            return [(int(i), float(s)) for i, s in zip(posisi[0], skor[0], strict=True) if i >= 0]
        skor = self.vektor @ q[0]
        urut = np.argsort(-skor)[:k]
        return [(int(i), float(skor[i])) for i in urut]


# ---------- Prompt terstruktur ----------

ATURAN_RAG = f"""Kamu asisten aplikasi toko SRC Alfiamart. Kamu menjawab pertanyaan owner tentang cara memakai aplikasi.
Aturan:
1. Jawab HANYA berdasarkan PANDUAN. Jangan menambah menu, tombol, langkah, atau angka yang tidak ada di PANDUAN.
2. Bila PANDUAN tidak menjawab pertanyaan, balas persis: {PENANDA_TIDAK_ADA}
3. Bahasa Indonesia yang santai dan sopan, maksimal 4 kalimat, langsung ke isi tanpa sapaan. Sebut owner dengan "Anda",
   bukan "Kakak" atau "kamu".
4. Sebut nama menu dan tombol persis seperti di PANDUAN.
5. Teks biasa: tanpa tanda bintang, judul, atau daftar berpoin."""

# Contoh (few-shot) supaya gaya jawabannya konsisten. Sengaja tanpa angka, karena penjaga menolak angka yang tidak
# ada di potongan FAQ yang ditemukan.
CONTOH_RAG = """CONTOH
PANDUAN:
[1] Apa yang terjadi bila saya menekan Buang pada transaksi?
Buang menghapus transaksi itu dari antrean di perangkat kasir, dan datanya tidak dapat dikembalikan.
PERTANYAAN: transaksi yang gagal dihapus aja boleh?
JAWABAN: Boleh, lewat tombol Buang pada transaksi itu. Tapi transaksinya terhapus dari perangkat kasir dan tidak bisa
dikembalikan, jadi pakai Buang hanya kalau transaksinya memang salah.

PANDUAN:
[1] Bagaimana cara melihat stok di tiap cabang?
Buka menu Ketersediaan Stok untuk melihat stok produk di cabang Anda.
PERTANYAAN: cara ganti foto profil gimana?
JAWABAN: TIDAK_ADA"""


def susun_konten(pertanyaan: str, potongan: list[Potongan]) -> str:
    panduan = "\n\n".join(f"[{n}] {p.teks}" for n, p in enumerate(potongan, 1))
    return f"{CONTOH_RAG}\n\nSEKARANG\nPANDUAN:\n{panduan}\nPERTANYAAN: {pertanyaan}\nJAWABAN:"


def template(p: Potongan) -> str:
    """Jawaban tanpa LLM: isi potongan teratas apa adanya (dipakai bila LLM gagal atau jawabannya ditolak)."""
    return potong(rapikan(f"Dari panduan aplikasi ({p.judul}): {p.isi}"), 1000)


# ---------- Menjawab ----------

@dataclass
class HasilRag:
    teks: str | None                 # None = chat_flow membalas tautan FAQ
    status: str                      # rag | template | llm_gagal | rendah | tidak_ada | embedding_gagal
    fallback: bool = False
    sources: list[Source] = field(default_factory=list)
    skor: float = 0.0


class FaqRag:
    def __init__(self, potongan: list[Potongan], vektor: np.ndarray, *, model: str, dimensi: int, min_skor: float,
                 min_skor_template: float | None = None, llm=None):
        self.potongan = potongan
        self.pencari = PencariVektor(vektor)
        self.model, self.dimensi, self.min_skor = model, dimensi, min_skor
        # RAG_TEMPLATE_MIN_SCORE (muat_rag mengisinya dari config). None = sama dengan min_skor; tidak pernah di bawahnya.
        self.min_skor_template = max(min_skor, min_skor if min_skor_template is None else min_skor_template)
        self._llm = llm   # diisi di tes; di layanan memakai get_llm()

    @property
    def llm(self):
        return self._llm if self._llm is not None else get_llm()

    async def jawab(self, pertanyaan: str) -> HasilRag:
        hasil = await self._jawab(pertanyaan)
        ids = ",".join(s.id for s in hasil.sources) or "-"
        logger.info("rag status=%s skor=%.3f potongan=%s fallback=%s", hasil.status, hasil.skor, ids, hasil.fallback)
        return hasil

    async def _jawab(self, pertanyaan: str) -> HasilRag:
        emb = await self.llm.embed(pertanyaan, model=self.model, dimensi=self.dimensi, timeout_s=EMBED_BATAS_S)
        if not emb.ok:
            return HasilRag(None, "embedding_gagal", fallback=True)

        temuan = self.pencari.cari(np.asarray(emb.values, dtype=np.float32), TOP_K)
        skor_teratas = temuan[0][1] if temuan else 0.0
        dipakai = [self.potongan[i] for i, s in temuan if s >= self.min_skor]
        if not dipakai:
            return HasilRag(None, "rendah", skor=skor_teratas)
        # Sumber yang ditampilkan: hanya potongan yang skornya paling banyak SELISIH_SUMBER di bawah skor teratas
        # (paling banyak TOP_K). Potongan yang dikirim ke LLM tetap semua potongan di atas RAG_MIN_SCORE (`dipakai`).
        sumber = [Source(type="guide", id=self.potongan[i].id, title=self.potongan[i].judul) for i, s in temuan
                  if s >= self.min_skor and s >= skor_teratas - SELISIH_SUMBER][:TOP_K]

        tulisan = await self.llm.write(ATURAN_RAG, susun_konten(pertanyaan, dipakai),
                                       max_output_tokens=MAKS_TOKEN_JAWABAN)
        if tulisan.ok:
            # Penanda diperiksa dari teks ASLI: rapikan() membuang "_" (dianggap markdown), sehingga "TIDAK_ADA" menjadi
            # "TIDAKADA" dan bisa terkirim ke owner. Bentuk tanpa garis bawah juga dikenali.
            mentah = tulisan.text.upper()
            if PENANDA_TIDAK_ADA in mentah or PENANDA_TIDAK_ADA.replace("_", "") in mentah.replace(" ", ""):
                return HasilRag(None, "tidak_ada", skor=skor_teratas)
            teks = rapikan(tulisan.text)
            panduan = "\n".join(p.teks for p in dipakai)
            if teks and not angka_asing(teks, panduan):
                return HasilRag(teks, "rag", sources=sumber, skor=skor_teratas)
        # LLM gagal, kosong, atau jawabannya memuat angka yang tidak ada di FAQ: isi potongan teratas apa adanya, tetapi
        # hanya bila potongan itu cukup mirip. Di bawah RAG_TEMPLATE_MIN_SCORE, tautan FAQ (sources tetap diisi untuk log).
        if skor_teratas >= self.min_skor_template:
            return HasilRag(template(dipakai[0]), "template", fallback=True, sources=sumber[:1], skor=skor_teratas)
        return HasilRag(None, "llm_gagal", fallback=True, sources=sumber[:1], skor=skor_teratas)


# ---------- Memuat saat layanan menyala ----------

def muat_rag(cfg=None, *, faq_dir: Path = FAQ_DIR, index_path: Path = INDEX_PATH, llm=None) -> tuple[FaqRag | None, str]:
    """(RAG atau None, alasan). Semua masalah berujung None: tanya_panduan tetap membalas tautan FAQ."""
    cfg = cfg or settings
    if not cfg.rag_enabled:
        return None, "RAG_ENABLED=false"
    if not (llm or get_llm()).enabled:
        return None, "LLM_API_KEY kosong"
    if not index_path.exists():
        return None, f"file index tidak ada ({index_path.name}); jalankan training/bangun_index_faq.py"
    potongan = baca_potongan(faq_dir)
    try:
        vektor, meta = muat_index(index_path)
    except (OSError, ValueError, KeyError) as e:
        return None, f"file index tidak bisa dibaca ({type(e).__name__})"
    if meta.get("model") != cfg.embedding_model or meta.get("dimensi") != cfg.embedding_dim:
        return None, (f"index dibuat dengan {meta.get('model')}/{meta.get('dimensi')}, "
                      f"pengaturan {cfg.embedding_model}/{cfg.embedding_dim}")
    if meta.get("sidik") != sidik(potongan) or len(vektor) != len(potongan):
        return None, "isi FAQ berubah setelah index dibuat; jalankan ulang training/bangun_index_faq.py"
    rag = FaqRag(potongan, vektor, model=cfg.embedding_model, dimensi=cfg.embedding_dim,
                 min_skor=cfg.rag_min_score, min_skor_template=cfg.rag_template_min_score, llm=llm)
    return rag, f"{len(potongan)} potongan, pencarian {rag.pencari.mesin}"


@lru_cache
def _rag_dan_alasan() -> tuple[FaqRag | None, str]:
    return muat_rag()


def get_rag() -> FaqRag | None:
    """Dimuat sekali, lalu dipakai ulang untuk semua permintaan."""
    return _rag_dan_alasan()[0]


def catat_status_rag() -> None:
    """Satu baris log saat layanan menyala (dipanggil lifespan di app/main.py)."""
    rag, alasan = _rag_dan_alasan()
    if rag is not None:
        logger.info("RAG FAQ aktif: %s, model=%s, skor minimum %.2f, skor minimum template %.2f", alasan, rag.model,
                    rag.min_skor, rag.min_skor_template)
    elif settings.rag_enabled:
        logger.warning("RAG FAQ NONAKTIF: %s. tanya_panduan membalas tautan FAQ", alasan)
    else:
        logger.info("RAG FAQ nonaktif (%s): tanya_panduan membalas tautan FAQ", alasan)
