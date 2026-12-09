"""Mesin fakta: angka ringkasan dihitung kode dari data asli, LLM hanya menulis kalimatnya (CLAUDE.md aturan 3).

Dipakai bersama oleh GET /v1/summaries (ambil_fakta_penjualan, ambil_fakta_perubahan_harga) dan chat cek_penjualan
serta analisis_bisnis (ambil_perbandingan_penjualan, lewat app/jawab_penjualan.py). Kedua pengambil penjualan memakai
satu jalur ambil data yang sama (_ambil_dua_periode), jadi angka chat tanpa fokus cabang sama dengan kartu ringkasan.
Karena itu modul ini tidak boleh bergantung pada router atau request: masukannya cukup sumber data, nama periode, dan
waktu sekarang.

Data toko kecil (dua cabang), jadi semuanya dihitung dengan Python biasa, tanpa pandas.

Definisi metrik (perlu dikonfirmasi tim DS, lihat README bagian "Ringkasan dari data asli"):
- omzet           = jumlah subtotal item dari transaksi yang tidak dibatalkan (Express sudah membuang yang batal)
- transaksi       = jumlah transaction_id unik
- item terjual    = jumlah qty
- perubahan omzet = persen terhadap periode_pembanding (app/periods.py); None bila omzet pembanding 0. Aturan yang sama
                    dipakai untuk perubahan omzet per cabang (perubahan_omzet_cabang)
- perubahan qty   = jumlah terjual per produk di periode utama dikurangi periode pembanding (perubahan_qty)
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
MAKS_PERUBAHAN_QTY = 2   # produk yang paling naik, dan produk yang paling turun, untuk analisis di chat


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


def _persen(omzet: int, omzet_lalu: int | None) -> float | None:
    """Persen perubahan omzet, dibulatkan 1 desimal. None bila pembanding tidak ada atau omzet pembanding 0."""
    if omzet_lalu is None or omzet_lalu == 0:
        return None
    persen = round((omzet - omzet_lalu) * 100 / omzet_lalu, 1)
    return 0.0 if persen == 0 else persen   # -0.0 menjadi 0.0


def _persen_perubahan(omzet: int, pembanding: list[SaleItem] | None) -> float | None:
    return _persen(omzet, None if pembanding is None else sum(i.subtotal for i in pembanding))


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


# ---------- Perbandingan dua periode (chat cek_penjualan dan analisis_bisnis) ----------

@dataclass(frozen=True)
class PerubahanQty:
    """Perubahan jumlah terjual satu produk dari periode pembanding ke periode utama."""

    sku: str
    name: str        # dari baris terbaru produk itu di kedua periode
    qty: int         # periode utama
    qty_lalu: int    # periode pembanding

    @property
    def selisih(self) -> int:
        return self.qty - self.qty_lalu


def perubahan_qty(items: list[SaleItem],
                  pembanding: list[SaleItem] | None) -> tuple[list[PerubahanQty], list[PerubahanQty]]:
    """(naik, turun): sampai 2 produk dengan kenaikan qty terbesar dan sampai 2 dengan penurunan terbesar.

    - Dihitung dari SEMUA item kedua periode, bukan hanya 5 produk terlaris.
    - Produk yang hanya ada di satu periode dihitung 0 di periode lainnya. Produk tanpa perubahan tidak dicantumkan.
    - Seri diurutkan menurut nama. Nama dan SKU diambil dari baris terbaru produk itu (seperti top_products).
    - Keduanya kosong bila pembanding None (data pembanding gagal diambil).
    """
    if pembanding is None:
        return [], []
    qty: dict[UUID, list[int]] = defaultdict(lambda: [0, 0])   # product_id -> [qty utama, qty pembanding]
    terbaru: dict[UUID, SaleItem] = {}
    for posisi, baris in ((1, pembanding), (0, items)):   # pembanding dulu: seri waktu dimenangkan periode utama
        for i in baris:
            qty[i.product_id][posisi] += i.qty
            if i.product_id not in terbaru or i.occurred_at >= terbaru[i.product_id].occurred_at:
                terbaru[i.product_id] = i

    berubah = [PerubahanQty(sku=terbaru[p].sku, name=terbaru[p].name, qty=sekarang, qty_lalu=lalu)
               for p, (sekarang, lalu) in qty.items() if sekarang != lalu]
    naik = sorted((b for b in berubah if b.selisih > 0), key=lambda b: (-b.selisih, b.name.casefold(), b.name))
    turun = sorted((b for b in berubah if b.selisih < 0), key=lambda b: (b.selisih, b.name.casefold(), b.name))
    return naik[:MAKS_PERUBAHAN_QTY], turun[:MAKS_PERUBAHAN_QTY]


def perubahan_omzet_cabang(utama: SalesFacts, pembanding: SalesFacts | None) -> dict[str, float | None]:
    """Persen perubahan omzet per cabang, dengan pembulatan dan kasus None yang sama dengan revenue_change_pct:
    None bila pembanding tidak ada atau omzet cabang itu di periode pembanding 0."""
    def omzet(f: SalesFacts, kode: str) -> int:
        cabang = f.by_branch.get(kode)
        return cabang.revenue if cabang else 0

    return {c: _persen(omzet(utama, c), None if pembanding is None else omzet(pembanding, c)) for c in CABANG}


@dataclass(frozen=True)
class PerbandinganPenjualan:
    """Hasil ambil_perbandingan_penjualan: periode utama dan pembanding, dihitung dari baris yang sudah disaring."""

    periode: tuple[datetime, datetime]          # rentang periode utama (WIB, inklusif)
    periode_lalu: tuple[datetime, datetime]     # rentang periode pembanding (WIB, inklusif)
    utama: SalesFacts                           # tanpa fokus cabang: sama persis dengan ambil_fakta_penjualan
    pembanding: SalesFacts | None               # None bila data pembanding gagal diambil
    perubahan_cabang: dict[str, float | None]   # persen per cabang (perubahan_omzet_cabang)
    qty_naik: list[PerubahanQty]
    qty_turun: list[PerubahanQty]
    baris: int                                  # jumlah item periode utama sesudah disaring, untuk log
    baris_lalu: int | None                      # idem periode pembanding; None bila gagal diambil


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

@dataclass(frozen=True)
class _DuaPeriode:
    periode: tuple[datetime, datetime]
    periode_lalu: tuple[datetime, datetime]
    utama: list[SaleItem]
    pembanding: list[SaleItem] | None   # None bila gagal diambil


async def _ambil_dua_periode(source: SumberFakta, period_name: PeriodName, now: datetime) -> _DuaPeriode:
    """Ambil item periode utama dan periode pembanding BERSAMAAN (berbagi anggaran waktu data permintaan ini).

    Satu-satunya jalur ambil data penjualan, dipakai ringkasan dan chat. Periode utama gagal = DataUnavailable. Hanya
    pembanding yang gagal = pembanding None, dengan satu peringatan di log tanpa angka.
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
    return _DuaPeriode((awal, akhir), (awal_lalu, akhir_lalu), utama, pembanding)


async def ambil_fakta_penjualan(source: SumberFakta, period_name: PeriodName, now: datetime) -> SalesFacts:
    """Fakta penjualan untuk kartu ringkasan: periode utama dan pembanding diambil bersamaan (_ambil_dua_periode).

    Periode utama gagal = DataUnavailable. Hanya pembanding yang gagal = fakta tetap ada, revenue_change_pct None.
    """
    dua = await _ambil_dua_periode(source, period_name, now)
    logger.info("fakta penjualan periode=%s baris=%d baris_pembanding=%s", period_name, len(dua.utama),
                "-" if dua.pembanding is None else len(dua.pembanding))
    return fakta_penjualan(dua.utama, dua.pembanding)


async def ambil_perbandingan_penjualan(source: SumberFakta, period_name: PeriodName, now: datetime,
                                       cabang: str | None = None) -> PerbandinganPenjualan:
    """Fakta periode utama dan pembanding untuk chat, lewat jalur ambil data yang sama dengan ambil_fakta_penjualan.

    Bila `cabang` diisi ("alfiamart1"/"alfiamart2"), baris item di KEDUA periode disaring ke cabang itu sebelum
    dihitung. Tanpa cabang, `utama` sama persis dengan ambil_fakta_penjualan untuk periode yang sama.
    Periode utama gagal = DataUnavailable. Hanya pembanding yang gagal = pembanding None, perubahan_cabang semuanya
    None, dan perubahan qty kosong. Tidak mencatat log sendiri: jumlah baris dicatat oleh pemanggil.
    """
    if cabang is not None and cabang not in CABANG:
        raise ValueError(f"Cabang tidak dikenal: {cabang}")
    dua = await _ambil_dua_periode(source, period_name, now)
    utama, pembanding = dua.utama, dua.pembanding
    if cabang is not None:
        utama = [i for i in utama if i.branch == cabang]
        pembanding = None if pembanding is None else [i for i in pembanding if i.branch == cabang]

    fakta_utama = fakta_penjualan(utama, pembanding)
    fakta_lalu = None if pembanding is None else fakta_penjualan(pembanding, None)
    naik, turun = perubahan_qty(utama, pembanding)
    return PerbandinganPenjualan(
        periode=dua.periode, periode_lalu=dua.periode_lalu, utama=fakta_utama, pembanding=fakta_lalu,
        perubahan_cabang=perubahan_omzet_cabang(fakta_utama, fakta_lalu), qty_naik=naik, qty_turun=turun,
        baris=len(utama), baris_lalu=None if pembanding is None else len(pembanding),
    )


async def ambil_fakta_perubahan_harga(source: SumberFakta, period_name: PeriodName, now: datetime) -> PriceChangeFacts:
    awal, akhir = resolve_period(period_name, now)
    rows = await source.price_changes(awal, akhir)
    logger.info("fakta perubahan harga periode=%s baris=%d", period_name, len(rows))
    return fakta_perubahan_harga(rows)
