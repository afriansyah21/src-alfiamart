"""Mesin fakta: angka ringkasan dihitung kode dari data asli, LLM hanya menulis kalimatnya (CLAUDE.md aturan 3).

Dipakai bersama oleh GET /v1/summaries dan, nanti, chat cek_penjualan (tugas L6). Karena itu modul ini tidak boleh
bergantung pada router atau request: masukannya cukup sumber data, nama periode, dan waktu sekarang.

Data toko kecil (dua cabang), jadi semuanya dihitung dengan Python biasa, tanpa pandas.

Definisi metrik (perlu dikonfirmasi tim DS, lihat README bagian "Ringkasan dari data asli"):
- omzet           = jumlah subtotal item dari transaksi yang tidak dibatalkan (Express sudah membuang yang batal)
- transaksi       = jumlah transaction_id unik
- item terjual    = jumlah qty
- perubahan omzet = persen terhadap periode_pembanding (app/periods.py); None bila omzet pembanding 0
- perubahan harga = perubahan BERSIH per produk dalam periode (lihat fakta_perubahan_harga)
"""
import asyncio
import logging
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from .data_client import CABANG, DataUnavailable, PriceChangeRow, SaleItem
from .periods import WIB, PeriodName, periode_pembanding, resolve_period
from .schemas import BranchSales, PriceChangeFacts, PriceChangeItem, SalesFacts, TopProduct

logger = logging.getLogger("ai-service.fakta")

MAKS_PRODUK_TERLARIS = 5
MAKS_PERUBAHAN_HARGA = 20


class SumberFakta(Protocol):
    """Yang dibutuhkan mesin fakta dari sumber data (BackendData; sumber lain melempar DataUnavailable)."""

    async def transactions(self, start: datetime, end: datetime) -> list[SaleItem]: ...

    async def price_changes(self, start: datetime, end: datetime) -> list[PriceChangeRow]: ...


# ---------- Penjualan ----------

@dataclass
class _Produk:
    qty: int = 0
    omzet: int = 0
    terbaru: SaleItem | None = None   # baris terbaru: sumber nama dan SKU yang ditampilkan


def _persen_perubahan(omzet: int, pembanding: list[SaleItem] | None) -> float | None:
    if pembanding is None:
        return None
    omzet_lalu = sum(i.subtotal for i in pembanding)
    if omzet_lalu == 0:
        return None
    persen = round((omzet - omzet_lalu) * 100 / omzet_lalu, 1)
    return 0.0 if persen == 0 else persen   # -0.0 menjadi 0.0


def fakta_penjualan(items: list[SaleItem], pembanding: list[SaleItem] | None) -> SalesFacts:
    """Fakta penjualan satu periode. `pembanding` = item periode pembanding, atau None bila tidak bisa diambil.

    top_products: 5 produk teratas per product_id menurut qty; seri diurutkan menurut omzet lalu nama. Nama diambil
    dari product_name baris terbaru produk itu (nama produk bisa berubah di tengah periode).
    by_branch selalu berisi kedua cabang, bernilai 0 bila cabang itu tidak punya penjualan.
    """
    omzet = sum(i.subtotal for i in items)
    cabang = {c: [0, 0] for c in CABANG}            # kode cabang -> [omzet, item]
    produk: dict[UUID, _Produk] = defaultdict(_Produk)
    for i in items:
        cabang[i.branch][0] += i.subtotal
        cabang[i.branch][1] += i.qty
        p = produk[i.product_id]
        p.qty += i.qty
        p.omzet += i.subtotal
        if p.terbaru is None or i.occurred_at >= p.terbaru.occurred_at:   # seri waktu: baris yang datang belakangan
            p.terbaru = i

    terlaris = sorted(produk.values(), key=lambda p: (-p.qty, -p.omzet, p.terbaru.name.casefold(), p.terbaru.name))
    return SalesFacts(
        transactions=len({i.transaction_id for i in items}),
        total_items=sum(i.qty for i in items),
        revenue=omzet,
        revenue_change_pct=_persen_perubahan(omzet, pembanding),
        top_products=[TopProduct(sku=p.terbaru.sku, name=p.terbaru.name, qty=p.qty)
                      for p in terlaris[:MAKS_PRODUK_TERLARIS]],
        by_branch={c: BranchSales(revenue=o, total_items=n) for c, (o, n) in cabang.items()},
    )


# ---------- Perubahan harga ----------

def fakta_perubahan_harga(rows: list[PriceChangeRow]) -> PriceChangeFacts:
    """Perubahan harga BERSIH per produk dalam satu periode.

    - Baris pembuatan produk lewat impor (old_price null, source "import") diabaikan: seed dan impor CSV membuat satu
      baris seperti ini per produk, yang akan menenggelamkan perubahan harga sebenarnya. Pembuatan produk manual
      (old_price null, source "manual") tetap dihitung sebagai produk baru.
    - Per produk, baris diurutkan menurut changed_at lalu id. old_price dari baris pertama, new_price dan changed_at
      dari baris terakhir. Produk yang harganya kembali sama (mis. diubah lalu dibatalkan) tidak dicantumkan.
    - items urut dari changed_at terbaru, paling banyak 20; changes_count = jumlah semua produk yang berubah.
    """
    per_produk: dict[UUID, list[PriceChangeRow]] = defaultdict(list)
    for r in rows:
        if r.old_price is None and r.source == "import":
            continue
        per_produk[r.product_id].append(r)

    berubah: list[tuple[PriceChangeRow, PriceChangeItem]] = []
    for baris in per_produk.values():
        baris.sort(key=lambda r: (r.changed_at, r.id))
        pertama, terakhir = baris[0], baris[-1]
        if pertama.old_price == terakhir.new_price:
            continue
        berubah.append((terakhir, PriceChangeItem(
            sku=terakhir.sku, name=terakhir.name, old_price=pertama.old_price, new_price=terakhir.new_price,
            changed_at=terakhir.changed_at.astimezone(WIB))))

    berubah.sort(key=lambda b: (b[0].changed_at, b[0].id), reverse=True)
    return PriceChangeFacts(changes_count=len(berubah), items=[item for _, item in berubah[:MAKS_PERUBAHAN_HARGA]])


# ---------- Ambil data lalu hitung ----------

async def ambil_fakta_penjualan(source: SumberFakta, period_name: PeriodName, now: datetime) -> SalesFacts:
    """Ambil item periode utama dan periode pembanding BERSAMAAN (berbagi anggaran waktu data), lalu hitung fakta.

    Periode utama gagal = DataUnavailable. Hanya pembanding yang gagal = fakta tetap ada, revenue_change_pct None.
    """
    awal, akhir = resolve_period(period_name, now)
    awal_lalu, akhir_lalu = periode_pembanding(period_name, now)
    utama, pembanding = await asyncio.gather(
        source.transactions(awal, akhir), source.transactions(awal_lalu, akhir_lalu), return_exceptions=True)
    if isinstance(utama, BaseException):
        raise utama
    if isinstance(pembanding, DataUnavailable):
        # Pesan DataUnavailable hanya memuat path, status, atau jenis error (tanpa isi data).
        logger.warning("fakta penjualan: periode pembanding tidak bisa diambil periode=%s alasan=%s",
                       period_name, pembanding)
        pembanding = None
    elif isinstance(pembanding, BaseException):
        raise pembanding
    logger.info("fakta penjualan periode=%s baris=%d baris_pembanding=%s", period_name, len(utama),
                "-" if pembanding is None else len(pembanding))
    return fakta_penjualan(utama, pembanding)


async def ambil_fakta_perubahan_harga(source: SumberFakta, period_name: PeriodName, now: datetime) -> PriceChangeFacts:
    awal, akhir = resolve_period(period_name, now)
    rows = await source.price_changes(awal, akhir)
    logger.info("fakta perubahan harga periode=%s baris=%d", period_name, len(rows))
    return fakta_perubahan_harga(rows)
