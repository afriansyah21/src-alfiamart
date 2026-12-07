"""Sumber data untuk jawaban chatbot: produk dan riwayat harga.

Ada dua sumber, dengan bentuk data yang sama:
- BackendData : data asli dari Express (GET /export/products, GET /export/price-history) dengan header X-Service-Key.
                Dipakai bila BACKEND_URL dan SERVICE_API_KEY diisi di .env.
- SampleData  : data contoh tetap, sama dengan jawaban stub sebelumnya. Dipakai saat BACKEND_URL kosong,
                supaya layanan tetap bisa dicoba dan tes kontrak tetap jalan tanpa backend.

Klien ini sengaja kecil: baru produk dan riwayat harga, untuk intent tanya_produk dan ubah_harga.
Data transaksi untuk cek_penjualan dan analisis_bisnis menyusul (Septian), dengan menambah method baru di sini.

Aturan (README layanan AI):
- Ambil data maksimal DATA_TIMEOUT_SECONDS (bawaan 5 detik), karena Express hanya menunggu 15 detik.
- Gagal mengambil data bukan error: pemanggil menangkap DataUnavailable lalu menjawab dengan fallback: true.
"""
import logging
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from uuid import NAMESPACE_URL, UUID, uuid5

import httpx

from .config import settings

logger = logging.getLogger("ai-service.data")


class DataUnavailable(Exception):
    """Data dari Express tidak bisa diambil (mati, lambat, kunci salah, atau isinya tidak sesuai)."""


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


# ---------- Data asli dari Express ----------

class BackendData:
    is_sample = False

    def __init__(self, base_url: str, service_key: str, timeout_s: float, cache_s: float = 60,
                 transport: httpx.AsyncBaseTransport | None = None):
        self.base_url = base_url.rstrip("/")
        self.transport = transport  # hanya untuk tes (httpx.MockTransport); di server selalu None
        self.service_key = service_key
        self.timeout_s = timeout_s
        self.cache_s = cache_s
        self._produk: tuple[float, list[Product]] | None = None  # (waktu diambil, isi)

    async def _get(self, path: str, params: dict | None = None) -> list[dict]:
        try:
            async with httpx.AsyncClient(timeout=self.timeout_s, transport=self.transport) as client:
                res = await client.get(f"{self.base_url}{path}", params=params,
                                       headers={"X-Service-Key": self.service_key})
            if res.status_code != 200:
                raise DataUnavailable(f"{path} membalas status {res.status_code}")
            body = res.json()
            if not body.get("success") or not isinstance(body.get("data"), list):
                raise DataUnavailable(f"{path} membalas format yang tidak dikenal")
            return body["data"]
        except DataUnavailable:
            raise
        except (httpx.HTTPError, ValueError) as e:   # ValueError: isi bukan JSON
            raise DataUnavailable(f"{path} gagal: {type(e).__name__}") from e

    async def products(self) -> list[Product]:
        """Produk aktif. Disimpan sementara (cache) supaya tidak memanggil Express di setiap pesan.
        Akibatnya perubahan harga baru terlihat di chatbot paling lama cache_s detik kemudian."""
        if self._produk and time.monotonic() - self._produk[0] < self.cache_s:
            return self._produk[1]
        try:
            hasil = [
                Product(id=UUID(r["id"]), sku=r["sku"], name=r["name"], unit=r.get("unit"), price=int(r["price"]),
                        stock_alfiamart1=r.get("stock_alfiamart1"), stock_alfiamart2=r.get("stock_alfiamart2"))
                for r in await self._get("/export/products") if r.get("is_active", True)
            ]
        except (KeyError, TypeError, ValueError) as e:
            raise DataUnavailable(f"data produk tidak lengkap: {e}") from e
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
            raise DataUnavailable(f"data riwayat harga tidak lengkap: {e}") from e
        milik = [b for b in baris if b.product_id == product_id]
        return sorted(milik, key=lambda b: (b.changed_at, b.id), reverse=True)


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

    async def products(self) -> list[Product]:
        return list(PRODUK_CONTOH)

    def forget_products(self) -> None:
        pass

    async def price_history(self, product_id: UUID) -> list[PriceChange]:
        milik = [b for b in RIWAYAT_CONTOH if b.product_id == product_id]
        return sorted(milik, key=lambda b: (b.changed_at, b.id), reverse=True)


@lru_cache
def get_data_source() -> BackendData | SampleData:
    if settings.backend_url and settings.service_api_key:
        logger.info("Data chatbot diambil dari %s", settings.backend_url)
        return BackendData(settings.backend_url, settings.service_api_key, settings.data_timeout_s)
    logger.warning("BACKEND_URL/SERVICE_API_KEY kosong: chatbot memakai DATA CONTOH, bukan data toko")
    return SampleData()
