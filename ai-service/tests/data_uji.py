"""Data uji bersama untuk mesin fakta, klien data, dan router ringkasan. Bentuk barisnya sama dengan balasan Express
(backend/src/routes/exports.js), termasuk field yang sengaja tidak disimpan layanan AI.

Data uji 2 (penjualan, kemarin = 8 Desember 2026, dihitung manual):
    T1 alfiamart1: Gula pasir 1 kg 2 x 17.500 = 35.000; Mi instan goreng 5 x 3.500 = 17.500
    T2 alfiamart1: Kopi sachet 10 x 2.000 = 20.000
    T3 alfiamart2: Gula pasir 1 kg 1 x 17.500 = 17.500; Telur ayam 1 kg 1 x 30.000 = 30.000
    Periode pembanding (7 Desember): Beras 5 kg 1 x 68.000 + Gula pasir 1 kg 2 x 16.000 = 100.000

Data uji 3 (perubahan harga, 8 Desember 2026, jam WIB):
    Gula   17.000 -> 17.500 (08.00), lalu 17.500 -> 18.000 (10.00)
    Telur  29.000 -> 30.000 (09.00, reverted), lalu 30.000 -> 29.000 (09.30, source revert)
    Beras  dibuat manual dengan harga 68.000 (11.00)
    Kopi   dibuat lewat import (07.00)

Data uji 4 (pembanding per cabang untuk chat penjualan, 7 Desember 2026, dihitung manual; pasangannya data uji 2):
    PENJUALAN_7_DES_CABANG, omzet 100.000:
      T6 alfiamart1: Mi instan goreng 6 x 3.500 = 21.000; Kopi sachet 2 x 2.000 = 4.000;
                     Gula pasir 1 kg 2 x 17.500 = 35.000                          -> alfiamart1 60.000 (10 item)
      T7 alfiamart2: Telur ayam 1 kg 1 x 30.000 = 30.000; Kopi sachet 5 x 2.000 = 10.000 -> alfiamart2 40.000 (6 item)
      Perubahan omzet: total 120.000 vs 100.000 naik 20,0%; alfiamart1 72.500 vs 60.000 naik 20,8% (20,83);
      alfiamart2 47.500 vs 40.000 naik 18,8% (18,75).
      Qty per produk (8 vs 7 Des): Kopi 10 vs 7 (+3), Gula 3 vs 2 (+1), Mi 5 vs 6 (-1), Telur 1 vs 1 (tetap).
      Hanya alfiamart2: Gula 1 vs 0 (+1), Telur 1 vs 1 (tetap), Kopi 0 vs 5 (-5).
      Hanya alfiamart1: Kopi 10 vs 2 (+8), Gula 2 vs 2 (tetap), Mi 5 vs 6 (-1).
    PENJUALAN_7_DES_TURUN_CABANG_2, omzet 175.000:
      T8 alfiamart1: Beras 5 kg 1 x 68.000 + Kopi sachet 6 x 2.000                 -> alfiamart1 80.000
      T9 alfiamart2: Telur ayam 1 kg 2 x 30.000 + Gula pasir 1 kg 2 x 17.500        -> alfiamart2 95.000
      Perubahan omzet: total turun 31,4% (31,43); alfiamart1 turun 9,4% (9,375); alfiamart2 turun 50,0%.
      Hanya alfiamart2: Gula 1 vs 2 (-1), Telur 1 vs 2 (-1).
    PENJUALAN_7_DES_TURUN_CABANG_1, omzet 166.000:
      T10 alfiamart1: Beras 5 kg 1 x 68.000 + Telur ayam 1 kg 1 x 30.000 + Gula pasir 1 kg 1 x 18.000 -> 116.000
      T11 alfiamart2: Telur ayam 1 kg 1 x 30.000 + Kopi sachet 10 x 2.000          -> alfiamart2 50.000
      Perubahan omzet: total turun 27,7% (27,71); alfiamart1 turun 37,5%; alfiamart2 turun 5,0%.
"""
from datetime import datetime, timezone

import httpx

from app.periods import WIB

NOW = datetime(2026, 12, 9, 10, 0, tzinfo=WIB)   # "kemarin" = 8 Desember 2026, pembanding = 7 Desember 2026

GULA = "11111111-1111-4111-8111-111111111111"
MIE = "22222222-2222-4222-8222-222222222222"
KOPI = "33333333-3333-4333-8333-333333333333"
TELUR = "44444444-4444-4444-8444-444444444444"
BERAS = "55555555-5555-4555-8555-555555555555"
NAMA = {GULA: ("GLA-1KG", "Gula pasir 1 kg"), MIE: ("MIE-GRG", "Mi instan goreng"), KOPI: ("KPI-SCT", "Kopi sachet"),
        TELUR: ("TLR-1KG", "Telur ayam 1 kg"), BERAS: ("BRS-5KG", "Beras 5 kg")}


def trx(n: int) -> str:
    return f"aaaaaaaa-0000-4000-8000-{n:012d}"


def _utc(tanggal: str, jam: str) -> str:
    """Waktu WIB menjadi teks UTC berakhiran Z, seperti JSON dari Express (node-postgres)."""
    waktu = datetime.fromisoformat(f"{tanggal}T{jam}:00+07:00").astimezone(timezone.utc)
    return waktu.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def item(t: int, branch: str, produk: str, qty: int, unit_price: int, subtotal: int,
         tanggal: str = "2026-12-08", jam: str = "09:00", nama: str | None = None) -> dict:
    sku, nama_produk = NAMA.get(produk, ("SKU-" + produk[:4], "Produk " + produk[:4]))
    return {
        "transaction_id": trx(t), "occurred_at": _utc(tanggal, jam), "payment_method": "tunai",
        "cashier_id": "99999999-9999-4999-8999-999999999999", "cashier_name": "Kasir Rahasia", "branch": branch,
        "cancelled_at": None, "cancelled_by": None, "product_id": produk, "sku": sku,
        "product_name": nama or nama_produk, "category": "Sembako", "unit_price": unit_price, "qty": qty,
        "subtotal": subtotal,
    }


def riwayat(id_: int | str, produk: str, old_price: int | None, new_price: int, jam: str, source: str = "manual",
            reverted: bool = False, tanggal: str = "2026-12-08") -> dict:
    sku, nama = NAMA.get(produk, ("SKU-" + produk[:4], "Produk " + produk[:4]))
    return {"id": str(id_), "product_id": produk, "sku": sku, "name": nama, "old_price": old_price,
            "new_price": new_price, "source": source, "reverted": reverted,
            "changed_by": "Owner Rahasia", "changed_at": _utc(tanggal, jam)}


PENJUALAN_8_DES = [
    item(1, "alfiamart1", GULA, 2, 17500, 35000, jam="08:15"),
    item(1, "alfiamart1", MIE, 5, 3500, 17500, jam="08:15"),
    item(2, "alfiamart1", KOPI, 10, 2000, 20000, jam="12:30"),
    item(3, "alfiamart2", GULA, 1, 17500, 17500, jam="19:45"),
    item(3, "alfiamart2", TELUR, 1, 30000, 30000, jam="19:45"),
]
PENJUALAN_7_DES = [   # omzet pembanding 100.000
    item(4, "alfiamart1", BERAS, 1, 68000, 68000, tanggal="2026-12-07", jam="10:00"),
    item(5, "alfiamart2", GULA, 2, 16000, 32000, tanggal="2026-12-07", jam="16:00"),
]
HARGA_8_DES = [   # urut changed_at naik, seperti Express
    riwayat(100, KOPI, None, 2000, "07:00", source="import"),
    riwayat(101, GULA, 17000, 17500, "08:00"),
    riwayat(102, TELUR, 29000, 30000, "09:00", reverted=True),
    riwayat(103, TELUR, 30000, 29000, "09:30", source="revert"),
    riwayat(104, GULA, 17500, 18000, "10:00"),
    riwayat(105, BERAS, None, 68000, "11:00"),
]


PENJUALAN_7_DES_CABANG = [   # data uji 4: alfiamart1 60.000, alfiamart2 40.000
    item(6, "alfiamart1", MIE, 6, 3500, 21000, tanggal="2026-12-07", jam="09:00"),
    item(6, "alfiamart1", KOPI, 2, 2000, 4000, tanggal="2026-12-07", jam="09:00"),
    item(6, "alfiamart1", GULA, 2, 17500, 35000, tanggal="2026-12-07", jam="09:00"),
    item(7, "alfiamart2", TELUR, 1, 30000, 30000, tanggal="2026-12-07", jam="15:30"),
    item(7, "alfiamart2", KOPI, 5, 2000, 10000, tanggal="2026-12-07", jam="15:30"),
]
PENJUALAN_7_DES_TURUN_CABANG_2 = [   # alfiamart1 80.000, alfiamart2 95.000
    item(8, "alfiamart1", BERAS, 1, 68000, 68000, tanggal="2026-12-07", jam="10:00"),
    item(8, "alfiamart1", KOPI, 6, 2000, 12000, tanggal="2026-12-07", jam="10:00"),
    item(9, "alfiamart2", TELUR, 2, 30000, 60000, tanggal="2026-12-07", jam="16:00"),
    item(9, "alfiamart2", GULA, 2, 17500, 35000, tanggal="2026-12-07", jam="16:00"),
]
PENJUALAN_7_DES_TURUN_CABANG_1 = [   # alfiamart1 116.000, alfiamart2 50.000
    item(10, "alfiamart1", BERAS, 1, 68000, 68000, tanggal="2026-12-07", jam="10:00"),
    item(10, "alfiamart1", TELUR, 1, 30000, 30000, tanggal="2026-12-07", jam="10:00"),
    item(10, "alfiamart1", GULA, 1, 18000, 18000, tanggal="2026-12-07", jam="10:00"),
    item(11, "alfiamart2", TELUR, 1, 30000, 30000, tanggal="2026-12-07", jam="16:00"),
    item(11, "alfiamart2", KOPI, 10, 2000, 20000, tanggal="2026-12-07", jam="16:00"),
]


def ekspor(rows: list[dict], page: int = 1, limit: int = 5000, total: int | None = None) -> httpx.Response:
    total = len(rows) if total is None else total
    return httpx.Response(200, json={"success": True, "data": rows, "meta": {"page": page, "limit": limit, "total": total}})


def handler_ekspor(transaksi: dict | None = None, harga: dict | None = None):
    """Handler MockTransport: data dipilih menurut tanggal parameter `from` (mis. "2026-12-08").

    Nilai dict boleh berupa list baris, atau httpx.Response untuk mensimulasikan gangguan. Tanggal yang tidak ada di
    dict dijawab tanpa baris. Mengembalikan (handler, daftar request yang diterima).
    """
    transaksi, harga = transaksi or {}, harga or {}
    diterima: list[httpx.Request] = []

    def handler(req: httpx.Request) -> httpx.Response:
        diterima.append(req)
        tanggal = req.url.params["from"][:10]
        if req.url.path.endswith("/export/transactions"):
            isi = transaksi.get(tanggal, [])
        elif req.url.path.endswith("/export/price-history"):
            isi = harga.get(tanggal, [])
        else:
            return httpx.Response(404, json={"success": False})
        return isi if isinstance(isi, httpx.Response) else ekspor(isi)

    return handler, diterima


def handler_rentang(transaksi: list[dict], gangguan: dict[str, httpx.Response] | None = None):
    """Handler MockTransport untuk /export/transactions yang menyaring baris menurut occurred_at di antara parameter
    `from` dan `to` (inklusif), seperti Express. Berbeda dengan handler_ekspor, handler ini cocok untuk periode apa
    pun (hari_ini, 7_hari_terakhir, ...), karena tidak memilih data dari tanggal `from` saja.

    `gangguan`: tanggal parameter `from` (mis. "2026-12-07") -> httpx.Response, untuk mensimulasikan gangguan pada satu
    periode. Mengembalikan (handler, daftar request yang diterima).
    """
    gangguan = gangguan or {}
    diterima: list[httpx.Request] = []

    def handler(req: httpx.Request) -> httpx.Response:
        diterima.append(req)
        if not req.url.path.endswith("/export/transactions"):
            return httpx.Response(404, json={"success": False})
        dari, sampai = req.url.params["from"], req.url.params["to"]
        if dari[:10] in gangguan:
            return gangguan[dari[:10]]
        awal, akhir = datetime.fromisoformat(dari), datetime.fromisoformat(sampai)
        return ekspor([r for r in transaksi if awal <= datetime.fromisoformat(r["occurred_at"]) <= akhir])

    return handler, diterima
