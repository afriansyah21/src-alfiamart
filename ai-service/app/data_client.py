"""Sumber data untuk chatbot dan ringkasan: produk, riwayat harga, dan item transaksi.

Ada tiga sumber, dengan method yang sama (get_data_source memilih salah satunya saat layanan menyala, dan lifespan
di app/main.py mencatat pilihannya dalam satu baris "Sumber data: ..."):
- BackendData     : data asli dari Express (GET /export/products, /export/price-history, /export/transactions) dengan
                    header X-Service-Key. Dipakai bila BACKEND_URL dan SERVICE_API_KEY diisi.
- SampleData      : data contoh tetap. Dipakai bila BACKEND_URL atau SERVICE_API_KEY kosong (cukup salah satunya) DAN
                    USE_SAMPLE_DATA=true (laptop tanpa backend, dan tes otomatis). Tidak punya data transaksi:
                    ringkasan di mode ini tetap memakai angka contoh dari build_summary (app/stub.py).
- UnavailableData : BACKEND_URL atau SERVICE_API_KEY kosong (cukup salah satunya) dan USE_SAMPLE_DATA=false (bawaan).
                    Setiap pengambilan data melempar DataUnavailable, jadi owner mendapat "data belum bisa diambil",
                    bukan angka contoh yang tampak seperti data toko.

Pemakai:
- products, price_history       : chat tanya_produk dan ubah_harga (app/chat_flow.py)
- transactions, price_changes   : mesin fakta ringkasan (app/fakta.py). Diambil berhalaman, lengkap untuk satu periode.

Aturan (CLAUDE.md aturan 2 dan 5):
- Semua pengambilan data dalam SATU permintaan berbagi anggaran DATA_TIMEOUT_SECONDS (bawaan 5 detik), termasuk
  percobaan ulang dan semua halaman, karena Express hanya menunggu 15 detik. Anggaran dimulai di router
  (app/request_context.py).
- Ulang SATU kali hanya untuk timeout, 5xx, atau 429, dan hanya bila sisa anggaran masih cukup.
- Gagal mengambil data bukan error: pemanggil menangkap DataUnavailable lalu menjawab dengan fallback: true.
- Log hanya memuat path, status, jenis error, dan nomor percobaan. Kunci dan isi data tidak pernah dicatat. Pesan
  DataUnavailable juga hanya memuat jenis error, bukan nilai dari data.
"""
import asyncio
import logging
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Literal
from uuid import NAMESPACE_URL, UUID, uuid5

import httpx

from .config import settings
from .periods import WIB
from .request_context import data_deadline

logger = logging.getLogger("ai-service.data")

BAGIAN_PERCOBAAN_PERTAMA = 0.6  # percobaan pertama memakai paling banyak 60% sisa anggaran, sisanya untuk ulang
SISA_MINIMAL_ULANG_S = 1.0      # ulang hanya bila sisa anggaran masih >= 1 detik; kurang dari itu hampir pasti gagal lagi
JEDA_ULANG_S = 0.2              # jeda singkat sebelum ulang, memberi Express waktu pulih dari 5xx atau 429
CACHE_PRODUK_S = 10             # daftar produk boleh dipakai ulang selama 10 detik (data referensi, baca-saja)
BATAS_PER_HALAMAN = 5000        # limit per halaman /export/transactions dan /export/price-history (maksimal Express)
MAKS_HALAMAN = 20               # batas aman: lebih dari ini = DataUnavailable, bukan fakta dari data sebagian

CABANG = ("alfiamart1", "alfiamart2")
SUMBER_HARGA = ("manual", "import", "revert")


class DataUnavailable(Exception):
    """Data dari Express tidak bisa diambil (mati, lambat, kunci salah, atau isinya tidak sesuai)."""


class _BisaDiulang(Exception):
    """Gangguan sementara (timeout, 5xx, 429): boleh dicoba sekali lagi bila anggaran masih cukup."""

    def __init__(self, keterangan: str):
        super().__init__(keterangan)
        self.keterangan = keterangan


class _Halaman(list):
    """Isi `data` satu balasan /export/* (list biasa), ditambah `meta` (dict; kosong bila Express tidak mengirimnya).

    Berupa list supaya pemanggil lama (products, price_history) tidak perlu berubah; pengambilan berhalaman membaca
    meta.total dari sini.
    """

    def __init__(self, data: list, meta: dict):
        super().__init__(data)
        self.meta = meta


@dataclass(frozen=True)
class Product:
    id: UUID
    sku: str
    name: str
    unit: str | None
    price: int
    stock_alfiamart1: int | None = None
    stock_alfiamart2: int | None = None


@dataclass(frozen=True)
class PriceChange:
    id: int
    product_id: UUID | None
    old_price: int | None   # None = produk baru (tidak bisa dibatalkan)
    new_price: int
    reverted: bool
    changed_at: str         # ISO 8601 dari database, cukup untuk diurutkan


@dataclass(frozen=True)
class SaleItem:
    """Satu item transaksi yang tidak dibatalkan. Field lain dari export (kasir, metode bayar, kategori, harga satuan,
    data pembatalan) sengaja tidak disimpan: tidak dipakai untuk fakta."""

    transaction_id: UUID
    occurred_at: datetime   # sadar zona waktu
    branch: Literal["alfiamart1", "alfiamart2"]
    product_id: UUID
    sku: str
    name: str               # product_name: salinan nama saat transaksi
    qty: int
    subtotal: int           # rupiah


@dataclass(frozen=True)
class PriceChangeRow:
    """Satu baris riwayat harga untuk ringkasan perubahan harga. changed_by sengaja tidak disimpan."""

    id: int
    product_id: UUID
    sku: str
    name: str
    old_price: int | None   # None = baris pembuatan produk
    new_price: int
    source: Literal["manual", "import", "revert"]
    reverted: bool
    changed_at: datetime    # sadar zona waktu


# ---------- Pemeriksa isi baris ----------
# Melempar KeyError, TypeError, atau ValueError TANPA nilai dari data; pemanggil mengubahnya menjadi DataUnavailable
# yang hanya memuat jenis error (pesan ValueError bawaan Python bisa memuat nilai, mis. int('abc')).

def _teks(r: dict, kunci: str) -> str:
    nilai = r[kunci]
    if not isinstance(nilai, str) or not nilai.strip():
        raise TypeError
    return nilai


def _bulat(r: dict, kunci: str, minimal: int = 0) -> int:
    nilai = r[kunci]
    if isinstance(nilai, bool) or not isinstance(nilai, int):
        raise TypeError
    if nilai < minimal:
        raise ValueError
    return nilai


def _waktu(r: dict, kunci: str) -> datetime:
    waktu = datetime.fromisoformat(_teks(r, kunci))
    if waktu.tzinfo is None:   # tanpa zona waktu tidak bisa dibandingkan dengan periode WIB
        raise ValueError
    return waktu


def _pilihan(r: dict, kunci: str, boleh: tuple[str, ...]) -> str:
    nilai = _teks(r, kunci)
    if nilai not in boleh:
        raise ValueError
    return nilai


def _id_riwayat(r: dict) -> int:
    """BIGSERIAL dikirim Express sebagai teks ("42"), jadi angka bulat dan teks berisi digit sama-sama diterima."""
    nilai = r["id"]
    if isinstance(nilai, str) and nilai.isascii() and nilai.isdigit():
        return int(nilai)
    if isinstance(nilai, bool) or not isinstance(nilai, int):
        raise TypeError
    return nilai


def _item_penjualan(r: dict) -> SaleItem:
    return SaleItem(
        transaction_id=UUID(_teks(r, "transaction_id")), occurred_at=_waktu(r, "occurred_at"),
        branch=_pilihan(r, "branch", CABANG), product_id=UUID(_teks(r, "product_id")), sku=_teks(r, "sku"),
        name=_teks(r, "product_name"), qty=_bulat(r, "qty", minimal=1), subtotal=_bulat(r, "subtotal"),
    )


def _baris_perubahan_harga(r: dict) -> PriceChangeRow:
    reverted = r["reverted"]
    if not isinstance(reverted, bool):
        raise TypeError
    return PriceChangeRow(
        id=_id_riwayat(r), product_id=UUID(_teks(r, "product_id")), sku=_teks(r, "sku"), name=_teks(r, "name"),
        old_price=None if r["old_price"] is None else _bulat(r, "old_price"), new_price=_bulat(r, "new_price"),
        source=_pilihan(r, "source", SUMBER_HARGA), reverted=reverted, changed_at=_waktu(r, "changed_at"),
    )


def _iso_wib(waktu: datetime) -> str:
    """Batas from/to untuk Express: ISO 8601 WIB dengan milidetik, mis. 2026-12-08T23:59:59.999+07:00."""
    return waktu.astimezone(WIB).isoformat(timespec="milliseconds")


# ---------- Data asli dari Express ----------

class BackendData:
    is_sample = False

    def __init__(self, base_url: str, service_key: str, timeout_s: float, cache_s: float = CACHE_PRODUK_S,
                 transport: httpx.AsyncBaseTransport | None = None):
        self.base_url = base_url.rstrip("/")
        self.transport = transport  # hanya untuk tes (httpx.MockTransport); di server selalu None
        self.service_key = service_key
        self.timeout_s = timeout_s
        self.cache_s = cache_s
        self._produk: tuple[float, list[Product]] | None = None  # (waktu diambil, isi)

    async def _sekali(self, path: str, params: dict | None, batas_s: float) -> _Halaman:
        """Satu percobaan GET. Gangguan sementara menjadi _BisaDiulang, sisanya DataUnavailable."""
        try:
            async with httpx.AsyncClient(timeout=batas_s, transport=self.transport) as client:
                res = await client.get(f"{self.base_url}{path}", params=params,
                                       headers={"X-Service-Key": self.service_key})
        except httpx.TimeoutException as e:
            raise _BisaDiulang(type(e).__name__) from e
        except httpx.HTTPError as e:   # mis. koneksi ditolak: mengulang dalam 0,2 detik tidak akan menolong
            raise DataUnavailable(f"{path} gagal: {type(e).__name__}") from e
        if res.status_code == 429 or res.status_code >= 500:
            raise _BisaDiulang(f"status {res.status_code}")
        if res.status_code != 200:
            raise DataUnavailable(f"{path} membalas status {res.status_code}")
        try:
            body = res.json()
        except ValueError as e:   # isi bukan JSON
            raise DataUnavailable(f"{path} gagal: {type(e).__name__}") from e
        if not isinstance(body, dict) or not body.get("success") or not isinstance(body.get("data"), list):
            raise DataUnavailable(f"{path} membalas format yang tidak dikenal")
        meta = body.get("meta")
        return _Halaman(body["data"], meta if isinstance(meta, dict) else {})

    async def _get(self, path: str, params: dict | None = None) -> _Halaman:
        """GET dengan batas TOTAL dan paling banyak satu kali ulang (CLAUDE.md aturan 5).

        Anggaran dibaca dari data_deadline, jadi beberapa pemanggilan dalam satu permintaan berbagi 5 detik yang sama.
        Di luar permintaan (mis. dari tes), anggarannya timeout_s untuk pemanggilan ini saja.
        Hasilnya list baris `data`, dengan `meta` dari balasan Express di atribut .meta.
        """
        batas_akhir = data_deadline.get()
        if batas_akhir is None:
            batas_akhir = time.monotonic() + self.timeout_s
        for percobaan in (1, 2):
            sisa = batas_akhir - time.monotonic()
            if sisa <= 0:
                logger.warning("data anggaran habis path=%s percobaan=%d", path, percobaan)
                raise DataUnavailable(f"{path} tidak diambil: anggaran waktu data habis")
            jatah = sisa * BAGIAN_PERCOBAAN_PERTAMA if percobaan == 1 else sisa
            try:
                # wait_for menjadikan batasnya total. Timeout httpx hanya berlaku per tahap (connect, read, ...).
                return await asyncio.wait_for(self._sekali(path, params, jatah), timeout=jatah)
            except TimeoutError:
                keterangan = "TimeoutError"
            except _BisaDiulang as e:
                keterangan = e.keterangan
            except DataUnavailable as e:
                logger.warning("data gagal path=%s percobaan=%d alasan=%s diulang=tidak", path, percobaan, e)
                raise
            boleh_ulang = percobaan == 1 and batas_akhir - time.monotonic() >= SISA_MINIMAL_ULANG_S
            logger.warning("data gagal path=%s percobaan=%d alasan=%s diulang=%s", path, percobaan, keterangan,
                           "ya" if boleh_ulang else "tidak")
            if not boleh_ulang:
                raise DataUnavailable(f"{path} gagal: {keterangan} (percobaan {percobaan})")
            await asyncio.sleep(JEDA_ULANG_S)
        raise AssertionError("tidak terjangkau: percobaan kedua selalu kembali atau melempar")

    async def products(self, fresh: bool = False) -> list[Product]:
        """Produk aktif. Disimpan sementara (cache, cache_s detik) supaya tidak memanggil Express di setiap pesan.

        fresh=True melewati cache lalu mengisinya ulang. Dipakai oleh perintah yang mengubah data (ubah_harga),
        supaya usulan harga selalu berangkat dari harga terbaru (CLAUDE.md aturan 2).
        """
        if not fresh and self._produk and time.monotonic() - self._produk[0] < self.cache_s:
            return self._produk[1]
        try:
            hasil = [
                Product(id=UUID(r["id"]), sku=r["sku"], name=r["name"], unit=r.get("unit"), price=int(r["price"]),
                        stock_alfiamart1=r.get("stock_alfiamart1"), stock_alfiamart2=r.get("stock_alfiamart2"))
                for r in await self._get("/export/products") if r.get("is_active", True)
            ]
        except (KeyError, TypeError, ValueError) as e:
            # Hanya jenis error: pesan ValueError bisa memuat nilai dari data (mis. int('abc')).
            raise DataUnavailable(f"data produk tidak lengkap: {type(e).__name__}") from e
        self._produk = (time.monotonic(), hasil)
        return hasil

    def forget_products(self) -> None:
        """Buang cache produk, misalnya setelah owner menyimpan harga baru."""
        self._produk = None

    async def price_history(self, product_id: UUID) -> list[PriceChange]:
        """Riwayat harga satu produk, TERBARU DULU. Diambil 180 hari terakhir (batas 5.000 baris)."""
        dari = (datetime.now(timezone.utc) - timedelta(days=180)).isoformat()
        try:
            baris = [
                PriceChange(id=int(r["id"]), product_id=UUID(r["product_id"]) if r.get("product_id") else None,
                            old_price=r.get("old_price"), new_price=int(r["new_price"]),
                            reverted=bool(r.get("reverted")), changed_at=str(r["changed_at"]))
                for r in await self._get("/export/price-history", {"from": dari, "limit": 5000})
            ]
        except (KeyError, TypeError, ValueError) as e:
            raise DataUnavailable(f"data riwayat harga tidak lengkap: {type(e).__name__}") from e
        milik = [b for b in baris if b.product_id == product_id]
        return sorted(milik, key=lambda b: (b.changed_at, b.id), reverse=True)

    async def _semua_halaman(self, path: str, start: datetime, end: datetime) -> list[dict]:
        """Semua baris dengan start <= waktu <= end (inklusif di kedua ujung), halaman demi halaman.

        Berhenti bila baris yang terkumpul >= meta.total atau sebuah halaman berisi kurang dari limit. Lebih dari
        MAKS_HALAMAN halaman = DataUnavailable, karena fakta tidak boleh dihitung dari data sebagian. Setiap halaman
        lewat _get, jadi semua halaman (dan percobaan ulangnya) berbagi satu anggaran waktu permintaan.
        """
        per_halaman = BATAS_PER_HALAMAN
        dasar = {"from": _iso_wib(start), "to": _iso_wib(end), "limit": per_halaman}
        baris: list[dict] = []
        for halaman in range(1, MAKS_HALAMAN + 1):
            isi = await self._get(path, {**dasar, "page": halaman})
            baris.extend(isi)
            total = isi.meta.get("total")
            sudah_semua = isinstance(total, int) and not isinstance(total, bool) and len(baris) >= total
            if len(isi) < per_halaman or sudah_semua:
                return baris
        logger.warning("data terlalu banyak path=%s halaman_maks=%d", path, MAKS_HALAMAN)
        raise DataUnavailable(f"{path} lebih dari {MAKS_HALAMAN} halaman")

    async def transactions(self, start: datetime, end: datetime) -> list[SaleItem]:
        """Item transaksi yang tidak dibatalkan dengan start <= occurred_at <= end, urut occurred_at naik."""
        baris = await self._semua_halaman("/export/transactions", start, end)
        try:
            return [_item_penjualan(r) for r in baris]
        except (KeyError, TypeError, ValueError) as e:
            raise DataUnavailable(f"data transaksi tidak lengkap: {type(e).__name__}") from e

    async def price_changes(self, start: datetime, end: datetime) -> list[PriceChangeRow]:
        """Semua baris riwayat harga dengan start <= changed_at <= end, urut changed_at naik."""
        baris = await self._semua_halaman("/export/price-history", start, end)
        try:
            return [_baris_perubahan_harga(r) for r in baris]
        except (KeyError, TypeError, ValueError) as e:
            raise DataUnavailable(f"data riwayat harga tidak lengkap: {type(e).__name__}") from e


# ---------- Data contoh ----------

def _id(sku: str) -> UUID:
    """ID tetap untuk produk contoh, supaya hasil tes selalu sama."""
    return uuid5(NAMESPACE_URL, f"src-alfiamart/contoh/{sku}")


GULA_ID = UUID("9b1e4c7a-2f3d-4e5a-8b6c-1d2e3f4a5b6c")
TELUR_ID = UUID("4c8d2e1f-7a6b-4c3d-9e8f-0a1b2c3d4e5f")

PRODUK_CONTOH = [
    Product(_id("BRS-5KG"), "BRS-5KG", "Beras 5 kg", "karung", 68000, 12, 5),
    Product(_id("MNY-1L"), "MNY-1L", "Minyak goreng 1 L", "botol", 18000, 20, 14),
    Product(GULA_ID, "GLA-1KG", "Gula pasir 1 kg", "kg", 17500, 15, 9),
    Product(TELUR_ID, "TLR-1KG", "Telur ayam 1 kg", "kg", 30000, 10, 6),
    Product(_id("MIE-GRG"), "MIE-GRG", "Mi instan goreng", "pcs", 3500, 80, 60),
    Product(_id("KPI-SCT"), "KPI-SCT", "Kopi sachet", "pcs", 2000, 100, 70),
]
RIWAYAT_CONTOH = [
    PriceChange(42, TELUR_ID, 29000, 30000, False, "2026-12-06T09:15:00+07:00"),
    PriceChange(40, GULA_ID, 17000, 17500, False, "2026-12-05T08:00:00+07:00"),
]


class SampleData:
    is_sample = True
    ALASAN_TANPA_TRANSAKSI = "data contoh tidak punya data transaksi dan riwayat harga per periode"

    async def products(self, fresh: bool = False) -> list[Product]:
        return list(PRODUK_CONTOH)

    def forget_products(self) -> None:
        pass

    async def price_history(self, product_id: UUID) -> list[PriceChange]:
        milik = [b for b in RIWAYAT_CONTOH if b.product_id == product_id]
        return sorted(milik, key=lambda b: (b.changed_at, b.id), reverse=True)

    async def transactions(self, start: datetime, end: datetime) -> list[SaleItem]:
        # Ringkasan di mode data contoh memakai build_summary (app/stub.py), bukan method ini.
        raise DataUnavailable(self.ALASAN_TANPA_TRANSAKSI)

    async def price_changes(self, start: datetime, end: datetime) -> list[PriceChangeRow]:
        raise DataUnavailable(self.ALASAN_TANPA_TRANSAKSI)


# ---------- Data tidak tersedia ----------

class UnavailableData:
    """Backend belum disambungkan dan data contoh tidak diizinkan. Setiap pengambilan data gagal dengan jujur,
    sehingga chat_flow menjawab NO_DATA_REPLY (fallback: true) dan ringkasan berisi facts: null."""

    is_sample = False
    ALASAN = "BACKEND_URL atau SERVICE_API_KEY belum diisi"

    async def products(self, fresh: bool = False) -> list[Product]:
        raise DataUnavailable(self.ALASAN)

    def forget_products(self) -> None:
        pass

    async def price_history(self, product_id: UUID) -> list[PriceChange]:
        raise DataUnavailable(self.ALASAN)

    async def transactions(self, start: datetime, end: datetime) -> list[SaleItem]:
        raise DataUnavailable(self.ALASAN)

    async def price_changes(self, start: datetime, end: datetime) -> list[PriceChangeRow]:
        raise DataUnavailable(self.ALASAN)


@lru_cache
def get_data_source() -> BackendData | SampleData | UnavailableData:
    """Pilih sumber data sekali (lru_cache). Sengaja tanpa log: lifespan di app/main.py mencatat sumber yang terpilih
    tepat satu baris saat layanan menyala, tanpa nilai BACKEND_URL maupun SERVICE_API_KEY."""
    if settings.backend_url and settings.service_api_key:
        return BackendData(settings.backend_url, settings.service_api_key, settings.data_timeout_s)
    if settings.use_sample_data:
        return SampleData()
    return UnavailableData()
