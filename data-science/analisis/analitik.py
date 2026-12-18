"""Fungsi analisis penjualan SRC Alfiamart, dipakai bersama oleh notebook analisis dan dasbor Streamlit.

Satu modul untuk keduanya supaya angka di notebook dan di dasbor selalu sama.

Definisi metrik mengikuti ai-service/app/fakta.py, jadi angka dasbor sama dengan ringkasan di web app:
- omzet      = jumlah subtotal item dari transaksi yang tidak dibatalkan
- nota       = jumlah transaction_id unik
- item       = jumlah qty
- waktu      = WIB; minggu dimulai hari Senin

Format masukan yang diterima (dikenali otomatis dari nama kolom):
- transaksi per item : export aplikasi GET /export/transactions (juga data simulasi di data/dummy/)
- nota               : laporan kasir hasil data-science/wrangling, mis. data/clean/penjualan_2026-10-09.csv
- produk             : export aplikasi GET /export/products (untuk halaman stok)
- laporan stok       : laporan stok program kasir hasil data-science/wrangling/wrangle_stok.py
"""
from __future__ import annotations

import io
import json
import math
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge

CABANG = {"alfiamart1": "Alfiamart 1", "alfiamart2": "Alfiamart 2"}
TANPA_CABANG = "tanpa_cabang"          # laporan kasir per nota tidak mencatat cabang
NAMA_CABANG = {**CABANG, TANPA_CABANG: "Cabang tidak tercatat"}
NAMA_HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
FOLDER_DUMMY = Path(__file__).resolve().parents[1] / "data" / "dummy"
FOLDER_DEMO = Path(__file__).resolve().parents[1] / "data" / "demo"     # data yang sama dengan database demo web app
FOLDER_ASLI = Path(__file__).resolve().parents[1] / "data" / "clean"

MIN_HARI_PREDIKSI = 28      # 2 minggu untuk melatih + minimal 2 x 7 hari untuk uji mundur
MIN_HARI_TREN = 7
JENDELA_STOK = 28           # rata-rata penjualan harian dihitung dari 28 hari terakhir
TARGET_PERSEDIAAN = 14      # saran pesan: cukup untuk 14 hari


class DataTidakValid(ValueError):
    """File tidak bisa dipakai. Pesannya ditampilkan apa adanya ke pengguna dasbor."""


SKEMA = {
    "transaksi_item": dict(
        wajib=["transaction_id", "occurred_at", "branch", "product_id", "product_name", "unit_price", "qty",
               "subtotal"],
        keterangan="export transaksi aplikasi (satu baris per item)"),
    "nota": dict(wajib=["tanggal", "faktur", "jumlah"],
                 keterangan="laporan kasir per nota (hasil wrangling PDF)"),
    "produk": dict(wajib=["sku", "name", "price", "stock_alfiamart1", "stock_alfiamart2"],
                   keterangan="export produk aplikasi"),
    "stok_laporan": dict(wajib=["kode", "nama", "stok", "harga_beli", "nilai_stok"],
                         keterangan="laporan stok kasir (hasil wrangle_stok.py)"),
}


# ---------------------------------------------------------------- format angka

def ribuan(n: float) -> str:
    return f"{n:,.0f}".replace(",", ".")


def rupiah(x: float) -> str:
    return ("-Rp" if x < 0 else "Rp") + f"{abs(x):,.0f}".replace(",", ".")


def rupiah_singkat(x: float) -> str:
    if abs(x) >= 1e6:
        return "Rp" + f"{x / 1e6:,.1f}".replace(".", ",") + " jt"
    if abs(x) >= 1e3:
        return "Rp" + f"{x / 1e3:,.0f}" + " rb"
    return rupiah(x)


def angka(x: float, desimal: int = 1) -> str:
    return f"{x:,.{desimal}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def persen(x: float, tanda: bool = True) -> str:
    teks = f"{x:+.1f}" if tanda else f"{x:.1f}"
    return teks.replace(".", ",") + "%"


def tanggal_id(t) -> str:
    bulan = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]
    t = pd.Timestamp(t)
    if pd.isna(t):
        return "-"
    return f"{t.day} {bulan[t.month - 1]} {t.year}"


# ---------------------------------------------------------------- membaca dan memvalidasi file

def baca_file(sumber, nama: str | None = None) -> pd.DataFrame:
    """Baca CSV (boleh .csv.gz) atau JSON. `sumber` = path atau file upload Streamlit."""
    nama = nama or getattr(sumber, "name", None) or str(sumber)
    kecil = nama.lower()
    try:
        if isinstance(sumber, (str, Path)):
            isi = Path(sumber).read_bytes()
        else:
            isi = sumber.getvalue() if hasattr(sumber, "getvalue") else sumber.read()
        if kecil.endswith(".json"):
            muatan = json.loads(isi.decode("utf-8-sig"))
            if isinstance(muatan, dict) and "data" in muatan:   # bentuk respons API {success, data, meta}
                muatan = muatan["data"]
            df = pd.DataFrame(muatan)
        elif kecil.endswith((".csv", ".csv.gz", ".gz", ".txt")):
            df = pd.read_csv(io.BytesIO(isi), compression="gzip" if kecil.endswith(".gz") else None,
                             encoding="utf-8-sig", sep=None, engine="python")
        else:
            raise DataTidakValid(f"{nama}: jenis file tidak didukung. Gunakan CSV (.csv / .csv.gz) atau JSON.")
    except DataTidakValid:
        raise
    except Exception as e:   # pesan pandas/json diringkas, tanpa isi data
        raise DataTidakValid(f"{nama}: file tidak bisa dibaca ({type(e).__name__}). Pastikan formatnya CSV atau JSON.")
    if df.empty:
        raise DataTidakValid(f"{nama}: file kosong, tidak ada baris data.")
    df.columns = [str(k).strip().lower() for k in df.columns]
    return df


def kenali_jenis(df: pd.DataFrame, nama: str = "File") -> str:
    kolom = set(df.columns)
    kurang = {j: [k for k in s["wajib"] if k not in kolom] for j, s in SKEMA.items()}
    for jenis, hilang in kurang.items():
        if not hilang:
            return jenis
    jenis, hilang = min(kurang.items(), key=lambda x: len(x[1]) / len(SKEMA[x[0]]["wajib"]))
    if len(hilang) <= len(SKEMA[jenis]["wajib"]) / 2:
        raise DataTidakValid(f"{nama} mirip format {SKEMA[jenis]['keterangan']}, tetapi kolom ini tidak ada: "
                             f"{', '.join(hilang)}.")
    contoh = ", ".join(list(df.columns)[:8])
    diterima = "; ".join(f"{s['keterangan']} (kolom wajib: {', '.join(s['wajib'])})" for s in SKEMA.values())
    raise DataTidakValid(f"{nama} tidak dikenali sebagai data penjualan. Kolom di file: {contoh}. "
                         f"Dasbor menerima: {diterima}.")


def _ke_wib(teks: pd.Series) -> pd.Series:
    """Waktu ISO -> waktu lokal WIB tanpa zona. Teks tanpa zona waktu dianggap sudah WIB."""
    s = teks.astype("string").str.strip()
    ada_zona = s.str.contains(r"(?:Z|[+-]\d\d:?\d\d)$", regex=True, na=False)
    hasil = pd.Series(pd.NaT, index=s.index, dtype="datetime64[ns]")
    if ada_zona.any():
        utc = pd.to_datetime(s[ada_zona], utc=True, errors="coerce", format="ISO8601")
        hasil.loc[ada_zona] = utc.dt.tz_convert("Asia/Jakarta").dt.tz_localize(None).astype("datetime64[ns]")
    if (~ada_zona).any():
        hasil.loc[~ada_zona] = pd.to_datetime(s[~ada_zona], errors="coerce").astype("datetime64[ns]")
    return hasil


def _angka(df: pd.DataFrame, kolom: list[str], nama: str, peringatan: list[str]) -> pd.DataFrame:
    d = df.copy()
    rusak = pd.Series(False, index=d.index)
    for k in kolom:
        d[k] = pd.to_numeric(d[k], errors="coerce")
        rusak |= d[k].isna() | (d[k] < 0)
    if rusak.mean() > 0.05:
        raise DataTidakValid(f"{nama}: {ribuan(rusak.sum())} baris punya angka kosong/negatif/bukan angka di kolom "
                             f"{', '.join(kolom)}. Periksa kembali file-nya.")
    if rusak.any():
        peringatan.append(f"{nama}: {ribuan(rusak.sum())} baris dengan angka tidak valid dilewati.")
    return d[~rusak]


def _kode_cabang(nilai: pd.Series, nama: str) -> pd.Series:
    kode = nilai.astype("string").str.lower().str.replace(r"[\s_\-]", "", regex=True)
    asing = sorted(set(kode.dropna()) - set(CABANG))
    if asing:
        raise DataTidakValid(f"{nama}: nilai cabang tidak dikenal: {', '.join(map(str, asing[:5]))}. "
                             f"Yang diharapkan: {', '.join(CABANG)}.")
    return kode.astype(str)


def normalisasi_item(df: pd.DataFrame, nama: str = "File") -> tuple[pd.DataFrame, list[str]]:
    peringatan: list[str] = []
    d = df
    if "cancelled_at" in d.columns:
        batal = d["cancelled_at"].notna() & (d["cancelled_at"].astype("string").str.strip() != "")
        if batal.any():
            peringatan.append(f"{nama}: {ribuan(batal.sum())} baris transaksi batal tidak dihitung.")
        d = d[~batal]
    d = _angka(d, ["unit_price", "qty", "subtotal"], nama, peringatan)
    waktu = _ke_wib(d["occurred_at"])
    if waktu.isna().mean() > 0.05:
        raise DataTidakValid(f"{nama}: kolom occurred_at tidak berisi waktu yang valid (contoh benar: "
                             f"2026-10-09T08:15:00+07:00).")
    if waktu.isna().any():
        peringatan.append(f"{nama}: {ribuan(waktu.isna().sum())} baris tanpa waktu valid dilewati.")
    d, waktu = d[waktu.notna()], waktu[waktu.notna()]
    selisih = (d["unit_price"] * d["qty"] - d["subtotal"]).abs() > 1
    if selisih.any():
        peringatan.append(f"{nama}: {ribuan(selisih.sum())} baris subtotal tidak sama dengan harga x qty "
                          "(mungkin ada diskon); omzet tetap memakai subtotal.")

    item = pd.DataFrame({
        "nota_id": d["transaction_id"].astype(str),
        "waktu": waktu,
        "tanggal": waktu.dt.normalize(),
        "cabang": _kode_cabang(d["branch"], nama),
        "metode_bayar": (d["payment_method"].astype("string").fillna("tidak tercatat").astype(str)
                         if "payment_method" in d.columns else "tidak tercatat"),
        "produk_id": d["product_id"].astype(str),
        "sku": d["sku"].astype(str) if "sku" in d.columns else d["product_id"].astype(str),
        "produk": d["product_name"].astype(str),
        "kategori": (d["category"].astype("string").fillna("Lainnya").astype(str)
                     if "category" in d.columns else "Lainnya"),
        "harga_satuan": d["unit_price"].astype(float),
        "qty": d["qty"].astype(float),
        "subtotal": d["subtotal"].astype(float),
    }).reset_index(drop=True)
    # nama produk bisa berubah di tengah periode: tampilkan nama terbaru (sama seperti fakta.py)
    terbaru = item.sort_values("waktu").groupby("produk_id")["produk"].last()
    item["produk"] = item["produk_id"].map(terbaru)
    return item, peringatan


def normalisasi_nota(df: pd.DataFrame, nama: str = "File") -> tuple[pd.DataFrame, list[str]]:
    peringatan: list[str] = []
    d = _angka(df, ["jumlah"], nama, peringatan)
    tanggal = pd.to_datetime(d["tanggal"], errors="coerce")
    if tanggal.isna().mean() > 0.05:
        raise DataTidakValid(f"{nama}: kolom tanggal tidak valid (contoh benar: 2026-10-09).")
    d, tanggal = d[tanggal.notna()], tanggal[tanggal.notna()]
    cabang = (_kode_cabang(d["branch"], nama) if "branch" in d.columns
              else _kode_cabang(d["cabang"], nama) if "cabang" in d.columns else TANPA_CABANG)
    nota = pd.DataFrame({
        "nota_id": d["faktur"].astype(str),
        "waktu": pd.NaT,
        "tanggal": tanggal.dt.normalize().astype("datetime64[ns]"),
        "cabang": cabang,
        "metode_bayar": "tidak tercatat",
        "total": d["jumlah"].astype(float),
        "jumlah_item": np.nan,
    }).reset_index(drop=True)
    nota["waktu"] = nota["waktu"].astype("datetime64[ns]")
    return nota, peringatan


def normalisasi_produk(df: pd.DataFrame, nama: str = "File") -> tuple[pd.DataFrame, list[str]]:
    peringatan: list[str] = []
    d = _angka(df, ["price", "stock_alfiamart1", "stock_alfiamart2"], nama, peringatan)
    produk = pd.DataFrame({
        "produk_id": d["id"].astype(str) if "id" in d.columns else d["sku"].astype(str),
        "sku": d["sku"].astype(str),
        "produk": d["name"].astype(str),
        "kategori": (d["category"].astype("string").fillna("Lainnya").astype(str)
                     if "category" in d.columns else "Lainnya"),
        "harga": d["price"].astype(float),
        "stok_alfiamart1": d["stock_alfiamart1"].astype(float),
        "stok_alfiamart2": d["stock_alfiamart2"].astype(float),
        "aktif": (d["is_active"].astype(str).str.lower().isin(["true", "1", "t", "ya"])
                  if "is_active" in d.columns else True),
    }).reset_index(drop=True)
    return produk, peringatan


def normalisasi_stok_laporan(df: pd.DataFrame, nama: str = "File") -> tuple[pd.DataFrame, list[str]]:
    """Laporan stok program kasir: posisi stok per produk pada tanggal cetak (tanpa data penjualan per produk)."""
    peringatan: list[str] = []
    d = df.copy()
    for k in ["stok", "harga_beli", "nilai_stok"]:
        d[k] = pd.to_numeric(d[k], errors="coerce")
    if d["stok"].isna().mean() > 0.05:
        raise DataTidakValid(f"{nama}: kolom stok tidak berisi angka yang valid.")
    tanpa_harga = int(d["harga_beli"].isna().sum())
    if tanpa_harga:
        peringatan.append(f"{nama}: {ribuan(tanpa_harga)} produk tanpa harga beli (nilai stok dianggap 0).")
    stok = pd.DataFrame({
        "kode": d["kode"].astype(str).str.strip().str.zfill(5),   # kode 5 digit, nol di depan sering hilang
        "produk": d["nama"].astype(str),
        "satuan": d["satuan"].astype("string").fillna("-").astype(str) if "satuan" in d.columns else "-",
        "stok": d["stok"].fillna(0.0).astype(float),
        "harga_beli": d["harga_beli"].astype(float),
        "nilai_stok": d["nilai_stok"].fillna(0.0).astype(float),
        "cabang": _kode_cabang(d["cabang"], nama) if "cabang" in d.columns else TANPA_CABANG,
        "tanggal_cetak": (pd.to_datetime(d["tanggal_cetak"], errors="coerce") if "tanggal_cetak" in d.columns
                          else pd.NaT),
    }).reset_index(drop=True)
    return stok, peringatan


def ke_nota(item: pd.DataFrame) -> pd.DataFrame:
    g = item.groupby("nota_id", sort=False)
    nota = g.agg(waktu=("waktu", "first"), tanggal=("tanggal", "first"), cabang=("cabang", "first"),
                 metode_bayar=("metode_bayar", "first"), total=("subtotal", "sum"), jumlah_item=("qty", "sum"))
    return nota.reset_index().sort_values(["tanggal", "waktu"], kind="stable").reset_index(drop=True)


# ---------------------------------------------------------------- wadah data

@dataclass
class DataToko:
    nota: pd.DataFrame
    item: pd.DataFrame | None = None
    produk: pd.DataFrame | None = None
    stok_laporan: pd.DataFrame | None = None
    sumber: str = ""
    simulasi: bool = False
    peringatan: list[str] = field(default_factory=list)

    @property
    def ada_item(self) -> bool:
        return self.item is not None and len(self.item) > 0

    @property
    def ada_produk(self) -> bool:
        return self.produk is not None and len(self.produk) > 0

    @property
    def ada_stok_laporan(self) -> bool:
        return self.stok_laporan is not None and len(self.stok_laporan) > 0

    @property
    def tanggal_awal(self) -> pd.Timestamp:
        return self.nota["tanggal"].min()

    @property
    def tanggal_akhir(self) -> pd.Timestamp:
        return self.nota["tanggal"].max()

    @property
    def jumlah_hari(self) -> int:
        """Rentang kalender dari tanggal pertama sampai terakhir (hari tanpa penjualan tetap dihitung)."""
        if self.nota.empty:
            return 0
        return (self.tanggal_akhir - self.tanggal_awal).days + 1

    @property
    def daftar_cabang(self) -> list[str]:
        return sorted(self.nota["cabang"].unique())


def muat_dummy(folder: Path = FOLDER_DUMMY) -> DataToko:
    item, p1 = normalisasi_item(baca_file(folder / "transaksi.csv.gz"), "Data simulasi")
    produk, p2 = normalisasi_produk(baca_file(folder / "produk.csv"), "Data simulasi produk")
    return DataToko(nota=ke_nota(item), item=item, produk=produk, simulasi=True, peringatan=p1 + p2,
                    sumber="Data simulasi (bukan penjualan asli)")


def muat_demo(folder: Path = FOLDER_DEMO) -> DataToko:
    """Data simulasi untuk demo: isinya sama dengan data yang dimuat ke database aplikasi web (data/demo/), jadi
    angka di dasbor cocok dengan kartu ringkasan dan chat."""
    return replace(muat_dummy(folder), sumber="Data demo (simulasi, sama dengan data demo aplikasi web)")


def muat_file(daftar) -> DataToko:
    """Gabungkan satu atau beberapa file upload. Jenis setiap file dikenali dari kolomnya."""
    item, nota, produk, stok_lap, peringatan, nama_file = [], [], None, None, [], []
    for sumber in daftar:
        nama = getattr(sumber, "name", None) or Path(str(sumber)).name
        df = baca_file(sumber, nama)
        jenis = kenali_jenis(df, nama)
        nama_file.append(nama)
        if jenis == "transaksi_item":
            hasil, p = normalisasi_item(df, nama)
            item.append(hasil)
        elif jenis == "nota":
            hasil, p = normalisasi_nota(df, nama)
            nota.append(hasil)
        elif jenis == "stok_laporan":
            stok_lap, p = normalisasi_stok_laporan(df, nama)
        else:
            produk, p = normalisasi_produk(df, nama)
        peringatan += p
    if not item and not nota:
        raise DataTidakValid("Belum ada file transaksi. File produk atau stok saja tidak cukup: upload juga "
                             "export transaksi aplikasi atau laporan kasir per nota.")
    if item and nota:
        raise DataTidakValid("Upload salah satu jenis transaksi saja: export transaksi aplikasi (per item) "
                             "ATAU laporan kasir (per nota), jangan dicampur.")
    if item:
        semua = pd.concat(item, ignore_index=True)
        if semua.empty:
            raise DataTidakValid("Tidak ada transaksi yang bisa dihitung: semua baris batal atau tidak valid.")
        ganda = semua.duplicated(["nota_id", "produk_id", "qty", "subtotal", "waktu"])
        if ganda.any():
            peringatan.append(f"{ribuan(ganda.sum())} baris ganda (file yang sama di-upload dua kali?) dibuang.")
            semua = semua[~ganda].reset_index(drop=True)
        return DataToko(nota=ke_nota(semua), item=semua, produk=produk, stok_laporan=stok_lap,
                        sumber=", ".join(nama_file), peringatan=peringatan)
    semua = pd.concat(nota, ignore_index=True)
    if semua.empty:
        raise DataTidakValid("Tidak ada nota yang bisa dihitung: semua baris tidak valid.")
    ganda = semua.duplicated(["nota_id", "tanggal"])
    if ganda.any():
        peringatan.append(f"{ribuan(ganda.sum())} nota ganda (faktur dan tanggal sama) dibuang.")
        semua = semua[~ganda].reset_index(drop=True)
    return DataToko(nota=semua.sort_values("tanggal", kind="stable").reset_index(drop=True), produk=produk,
                    stok_laporan=stok_lap, sumber=", ".join(nama_file), peringatan=peringatan)


def file_asli(folder: Path = FOLDER_ASLI) -> list[Path]:
    """Data asli hasil wrangling yang tersedia: laporan penjualan multi-hari terbaru + laporan stok terbaru.

    Laporan 1 hari (mis. 9 Okt) tidak ikut karena akan membuat celah tanggal kosong di grafik tren.
    Bila file ini tidak di-commit, dasbor versi online tidak menampilkan pilihan data asli.
    """
    penjualan = sorted(folder.glob("penjualan_*_sd_*.csv"))
    stok = sorted(folder.glob("stok_*.csv"))
    return penjualan[-1:] + stok[-1:] if penjualan else []


def muat_asli(folder: Path = FOLDER_ASLI) -> DataToko:
    data = muat_file(file_asli(folder))
    return replace(data, sumber="Data asli laporan kasir (" + data.sumber + ")")


def saring(data: DataToko, cabang: list[str] | None = None, awal=None, akhir=None) -> DataToko:
    def pilih(df: pd.DataFrame | None) -> pd.DataFrame | None:
        if df is None:
            return None
        m = pd.Series(True, index=df.index)
        if cabang:
            m &= df["cabang"].isin(cabang)
        if awal is not None:
            m &= df["tanggal"] >= pd.Timestamp(awal)
        if akhir is not None:
            m &= df["tanggal"] <= pd.Timestamp(akhir)
        return df[m].reset_index(drop=True)
    return replace(data, nota=pilih(data.nota), item=pilih(data.item))


# ---------------------------------------------------------------- P1: tren omzet dan hari ramai

def kpi(data: DataToko) -> dict:
    n = data.nota
    hari = max(data.jumlah_hari, 1)
    return dict(omzet=float(n["total"].sum()), nota=len(n),
                item=float(data.item["qty"].sum()) if data.ada_item else None,
                rata_nota=float(n["total"].mean()) if len(n) else 0.0,
                median_nota=float(n["total"].median()) if len(n) else 0.0,
                hari=data.jumlah_hari, omzet_per_hari=float(n["total"].sum()) / hari)


def bandingkan_periode(data_penuh: DataToko, cabang, awal, akhir) -> tuple[dict, dict | None]:
    """KPI rentang terpilih dan rentang sebelumnya yang sama panjang (None bila tidak ada data)."""
    awal, akhir = pd.Timestamp(awal), pd.Timestamp(akhir)
    panjang = (akhir - awal).days + 1
    kini = kpi(saring(data_penuh, cabang, awal, akhir))
    lalu_awal, lalu_akhir = awal - pd.Timedelta(days=panjang), awal - pd.Timedelta(days=1)
    if lalu_awal < data_penuh.tanggal_awal:
        return kini, None
    return kini, kpi(saring(data_penuh, cabang, lalu_awal, lalu_akhir))


def omzet_harian(data: DataToko, per_cabang: bool = True) -> pd.DataFrame:
    """Omzet per hari (baris = tanggal, kolom = cabang atau 'total'). Hari tanpa penjualan bernilai 0."""
    if data.nota.empty:
        return pd.DataFrame()
    rentang = pd.date_range(data.tanggal_awal, data.tanggal_akhir, freq="D", name="tanggal")
    if per_cabang:
        tabel = data.nota.pivot_table(index="tanggal", columns="cabang", values="total", aggfunc="sum")
    else:
        tabel = data.nota.groupby("tanggal")[["total"]].sum()
    return tabel.reindex(rentang).fillna(0.0)


def nota_harian(data: DataToko) -> pd.Series:
    rentang = pd.date_range(data.tanggal_awal, data.tanggal_akhir, freq="D", name="tanggal")
    return data.nota.groupby("tanggal").size().reindex(rentang, fill_value=0)


def pola_hari(data: DataToko) -> pd.DataFrame:
    """Rata-rata omzet dan nota per hari dalam seminggu, plus indeks terhadap rata-rata harian (100 = rata-rata)."""
    harian = omzet_harian(data, per_cabang=False)["total"].to_frame("omzet")
    harian["nota"] = nota_harian(data)
    harian["hari"] = harian.index.day_of_week
    tabel = harian.groupby("hari").agg(rata_omzet=("omzet", "mean"), rata_nota=("nota", "mean"),
                                        jumlah_hari=("omzet", "size"))
    tabel["indeks"] = tabel["rata_omzet"] / harian["omzet"].mean() * 100
    tabel.index = [NAMA_HARI[i] for i in tabel.index]
    return tabel


def pertumbuhan_cabang(data: DataToko, hari: int = 28) -> pd.DataFrame:
    """Omzet `hari` terakhir dibanding `hari` sebelumnya, per cabang."""
    akhir = data.tanggal_akhir
    baris = []
    for kode in data.daftar_cabang:
        n = data.nota[data.nota["cabang"] == kode]
        kini = n[n["tanggal"] > akhir - pd.Timedelta(days=hari)]["total"].sum()
        lalu = n[(n["tanggal"] <= akhir - pd.Timedelta(days=hari))
                 & (n["tanggal"] > akhir - pd.Timedelta(days=2 * hari))]["total"].sum()
        baris.append(dict(cabang=kode, omzet_kini=kini, omzet_lalu=lalu,
                          perubahan_pct=(kini / lalu - 1) * 100 if lalu else np.nan))
    return pd.DataFrame(baris)


# ---------------------------------------------------------------- P2: produk penyumbang omzet dan produk lambat

def kinerja_produk(data: DataToko) -> pd.DataFrame:
    """Analisis ABC: A = produk penyumbang 80% omzet pertama, B = 15% berikutnya, C = sisanya."""
    it = data.item
    hari = max(data.jumlah_hari, 1)
    tabel = it.groupby("produk_id").agg(sku=("sku", "first"), produk=("produk", "first"),
                                         kategori=("kategori", "first"), qty=("qty", "sum"),
                                         omzet=("subtotal", "sum"), terakhir_terjual=("tanggal", "max"))
    if data.ada_produk:   # produk aktif yang tidak terjual sama sekali tetap ditampilkan
        belum = data.produk[data.produk["aktif"] & ~data.produk["sku"].isin(tabel["sku"])]
        if len(belum):
            tambahan = pd.DataFrame({"sku": belum["sku"].values, "produk": belum["produk"].values,
                                     "kategori": belum["kategori"].values, "qty": 0.0, "omzet": 0.0,
                                     "terakhir_terjual": pd.NaT}, index=belum["produk_id"].values)
            tabel = pd.concat([tabel, tambahan])
    tabel = tabel.sort_values(["omzet", "qty"], ascending=False)
    total = tabel["omzet"].sum()
    tabel["porsi_pct"] = tabel["omzet"] / total * 100 if total else 0.0
    sebelum = tabel["porsi_pct"].cumsum() - tabel["porsi_pct"]
    tabel["porsi_kumulatif_pct"] = tabel["porsi_pct"].cumsum()
    tabel["kelas"] = np.where(sebelum < 80, "A", np.where(sebelum < 95, "B", "C"))
    tabel["qty_per_hari"] = tabel["qty"] / hari
    tabel["hari_sejak_terjual"] = (data.tanggal_akhir - tabel["terakhir_terjual"]).dt.days
    return tabel.reset_index(drop=True)


# ---------------------------------------------------------------- P3: stok dan restock

def status_stok(data: DataToko, cabang: list[str] | None = None, jendela: int = JENDELA_STOK,
                target_hari: int = TARGET_PERSEDIAAN) -> pd.DataFrame:
    """Hari persediaan = stok sekarang / rata-rata terjual per hari dalam `jendela` hari terakhir.

    Aplikasi tidak menyimpan riwayat stok, jadi yang dipakai hanya posisi stok saat ini (export produk).
    """
    cabang = [c for c in (cabang or list(CABANG)) if c in CABANG]
    akhir = data.tanggal_akhir
    hari = min(jendela, data.jumlah_hari)
    baru = data.item[data.item["tanggal"] > akhir - pd.Timedelta(days=hari)]
    laju = baru.groupby(["sku", "cabang"])["qty"].sum() / hari
    baris = []
    for _, p in data.produk[data.produk["aktif"]].iterrows():
        for kode in cabang:
            stok = float(p[f"stok_{kode}"])
            per_hari = float(laju.get((p["sku"], kode), 0.0))
            sisa_hari = stok / per_hari if per_hari > 0 else np.inf
            if stok <= 0:
                status = "Habis"
            elif per_hari == 0:
                status = "Tidak laku"
            elif sisa_hari <= 3:
                status = "Kritis"
            elif sisa_hari <= 7:
                status = "Menipis"
            elif sisa_hari > 45:
                status = "Berlebih"
            else:
                status = "Aman"
            pesan = math.ceil(max(0.0, target_hari * per_hari - stok)) if status in ("Habis", "Kritis",
                                                                                      "Menipis") else 0
            baris.append(dict(sku=p["sku"], produk=p["produk"], kategori=p["kategori"], cabang=kode, stok=stok,
                              terjual_per_hari=per_hari, hari_tersisa=sisa_hari, status=status, saran_pesan=pesan))
    urutan = {"Habis": 0, "Kritis": 1, "Menipis": 2, "Aman": 3, "Berlebih": 4, "Tidak laku": 5}
    tabel = pd.DataFrame(baris)
    tabel["_urut"] = tabel["status"].map(urutan)
    return tabel.sort_values(["_urut", "hari_tersisa"]).drop(columns="_urut").reset_index(drop=True)


# ---------------------------------------------------------------- P4: prediksi omzet 7 hari ke depan

def deret_omzet(data: DataToko, cabang: list[str] | None = None) -> pd.Series:
    d = saring(data, cabang) if cabang else data
    return omzet_harian(d, per_cabang=False)["total"]


def _fitur(tanggal: pd.DatetimeIndex, t0: pd.Timestamp) -> np.ndarray:
    hari = np.eye(7)[tanggal.day_of_week]
    muda = ((tanggal.day >= 25) | (tanggal.day <= 2)).astype(float)[:, None]
    tua = ((tanggal.day >= 15) & (tanggal.day <= 20)).astype(float)[:, None]
    tren = ((tanggal - t0).days / 365.0).to_numpy(dtype=float)[:, None]
    return np.hstack([hari, muda, tua, tren])


def _ramal_satu(model: str, riwayat: pd.Series, horizon: int) -> np.ndarray:
    nilai = riwayat.to_numpy(dtype=float)
    mendatang = pd.date_range(riwayat.index[-1] + pd.Timedelta(days=1), periods=horizon, freq="D")
    if model == "Naif: sama dengan kemarin":
        return np.repeat(nilai[-1], horizon)
    if model == "Naif musiman: sama dengan minggu lalu":
        return np.array([nilai[-7 + (i % 7)] for i in range(horizon)])
    if model == "Rata-rata 4 minggu per hari":
        return np.array([np.mean([nilai[-7 * k + (i % 7)] for k in range(1, 5) if 7 * k - (i % 7) <= len(nilai)])
                         for i in range(horizon)])
    if model == "Regresi linear (hari, gajian, tren)":
        reg = Ridge(alpha=1.0).fit(_fitur(riwayat.index, riwayat.index[0]), nilai)
        return reg.predict(_fitur(mendatang, riwayat.index[0]))
    raise ValueError(model)


MODEL_PREDIKSI = ["Naif: sama dengan kemarin", "Naif musiman: sama dengan minggu lalu",
                  "Rata-rata 4 minggu per hari", "Regresi linear (hari, gajian, tren)"]


def uji_mundur(deret: pd.Series, horizon: int = 7, lipatan: int = 4) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Uji mundur (rolling origin): latih dengan data sebelum titik potong, tebak `horizon` hari berikutnya,
    ulangi `lipatan` kali sampai akhir data. Mengembalikan (tabel metrik per model, detail per tanggal)."""
    detail = []
    for k in range(lipatan, 0, -1):
        potong = len(deret) - k * horizon
        riwayat, aktual = deret.iloc[:potong], deret.iloc[potong:potong + horizon]
        for model in MODEL_PREDIKSI:
            tebak = _ramal_satu(model, riwayat, len(aktual))
            detail.append(pd.DataFrame({"tanggal": aktual.index, "model": model, "lipatan": lipatan - k + 1,
                                        "aktual": aktual.values, "prediksi": tebak}))
    detail = pd.concat(detail, ignore_index=True)
    detail["galat"] = detail["prediksi"] - detail["aktual"]
    bantu = detail.assign(abs_galat=detail["galat"].abs(), kuadrat=detail["galat"] ** 2,
                          ape=detail["galat"].abs() / detail["aktual"].where(detail["aktual"] > 0) * 100)
    g = bantu.groupby("model")
    tabel = pd.DataFrame({"MAE": g["abs_galat"].mean(), "RMSE": np.sqrt(g["kuadrat"].mean()),
                          "MAPE_pct": g["ape"].mean()}).sort_values("MAE")
    acuan = tabel.loc["Naif musiman: sama dengan minggu lalu", "MAE"]
    tabel["lebih_baik_dari_naif_musiman_pct"] = (1 - tabel["MAE"] / acuan) * 100
    return tabel, detail


# Kelompok fitur model regresi, untuk menguji pengaruh masing-masing (ablation). Urutan kolom sama dengan _fitur.
FITUR_REGRESI = {
    "Hari saja": ("hari",),
    "Hari + gajian": ("hari", "gajian"),
    "Hari + tren": ("hari", "tren"),
    "Hari + gajian + tren (dipakai)": ("hari", "gajian", "tren"),
}


def _fitur_pilih(tanggal: pd.DatetimeIndex, t0: pd.Timestamp, bagian: tuple[str, ...]) -> np.ndarray:
    semua = _fitur(tanggal, t0)                     # kolom: 7 hari, tanggal muda, tanggal tua, tren
    kolom = {"hari": slice(0, 7), "gajian": slice(7, 9), "tren": slice(9, 10)}
    return np.hstack([semua[:, kolom[b]] for b in bagian])


def uji_fitur_regresi(deret: pd.Series, horizon: int = 7, lipatan: int = 4) -> pd.DataFrame:
    """Pengaruh tiap kelompok fitur pada model regresi (feature engineering), diuji dengan uji mundur yang sama
    dengan ramalan(): latih sebelum titik potong, tebak `horizon` hari berikutnya, ulangi `lipatan` kali.
    Kolom perubahan_MAE_vs_hari_saja_pct negatif = fitur tambahan membuat tebakan lebih akurat."""
    if len(deret) < MIN_HARI_PREDIKSI:
        raise DataTidakValid(f"Uji fitur butuh minimal {MIN_HARI_PREDIKSI} hari data; baru ada {len(deret)} hari.")
    lipatan = min(lipatan, (len(deret) - 14) // horizon)
    baris = []
    for nama, bagian in FITUR_REGRESI.items():
        galat, aktual_semua = [], []
        for k in range(lipatan, 0, -1):
            potong = len(deret) - k * horizon
            riwayat, aktual = deret.iloc[:potong], deret.iloc[potong:potong + horizon]
            reg = Ridge(alpha=1.0).fit(_fitur_pilih(riwayat.index, riwayat.index[0], bagian),
                                       riwayat.to_numpy(dtype=float))
            tebak = reg.predict(_fitur_pilih(aktual.index, riwayat.index[0], bagian))
            galat.append(tebak - aktual.to_numpy(dtype=float))
            aktual_semua.append(aktual.to_numpy(dtype=float))
        g, a = np.concatenate(galat), np.concatenate(aktual_semua)
        ada = a > 0
        baris.append({"fitur": nama, "jumlah_kolom": int(_fitur_pilih(deret.index[:1], deret.index[0], bagian).shape[1]),
                      "MAE": np.abs(g).mean(), "RMSE": math.sqrt((g ** 2).mean()),
                      "MAPE_pct": (np.abs(g[ada]) / a[ada]).mean() * 100})
    tabel = pd.DataFrame(baris).set_index("fitur")
    tabel["perubahan_MAE_vs_hari_saja_pct"] = (tabel["MAE"] / tabel.loc["Hari saja", "MAE"] - 1) * 100
    tabel.attrs["lipatan"] = lipatan
    return tabel


def ramalan(deret: pd.Series, horizon: int = 7, lipatan: int = 4) -> dict:
    """Pilih model dengan MAE terkecil di uji mundur, lalu tebak `horizon` hari setelah data terakhir.

    Rentang 80% = prediksi +/- persentil 80 dari galat absolut model itu saat uji mundur.
    """
    if len(deret) < MIN_HARI_PREDIKSI:
        raise DataTidakValid(f"Prediksi butuh minimal {MIN_HARI_PREDIKSI} hari data; baru ada {len(deret)} hari.")
    lipatan = min(lipatan, (len(deret) - 14) // horizon)   # data pendek: uji mundur sebanyak yang memungkinkan
    tabel, detail = uji_mundur(deret, horizon, lipatan)
    terbaik = tabel.index[0]
    tebak = _ramal_satu(terbaik, deret, horizon)
    lebar = detail.loc[detail["model"] == terbaik, "galat"].abs().quantile(0.8)
    tanggal = pd.date_range(deret.index[-1] + pd.Timedelta(days=1), periods=horizon, freq="D", name="tanggal")
    masa_depan = pd.DataFrame({"prediksi": tebak, "bawah": np.maximum(tebak - lebar, 0), "atas": tebak + lebar},
                              index=tanggal)
    return dict(model=terbaik, tabel=tabel, detail=detail, masa_depan=masa_depan, lebar_80=lebar, lipatan=lipatan)


# ---------------------------------------------------------------- P5: efek perubahan harga

def perubahan_harga(data: DataToko) -> pd.DataFrame:
    """Perubahan harga dibaca dari harga jual di transaksi (harga yang paling sering dipakai tiap hari).

    Dengan begitu cukup export transaksi saja; tidak perlu file riwayat harga.
    """
    it = data.item
    harian = (it.groupby(["produk_id", "tanggal"])["harga_satuan"].agg(lambda s: s.mode().iloc[0])
              .rename("harga").reset_index().sort_values(["produk_id", "tanggal"]))
    harian["harga_lama"] = harian.groupby("produk_id")["harga"].shift()
    ubah = harian[harian["harga_lama"].notna() & (harian["harga"] != harian["harga_lama"])].copy()
    nama = it.groupby("produk_id").agg(sku=("sku", "first"), produk=("produk", "first"))
    ubah = ubah.join(nama, on="produk_id").rename(columns={"harga": "harga_baru"})
    ubah["perubahan_harga_pct"] = (ubah["harga_baru"] / ubah["harga_lama"] - 1) * 100
    return ubah[["produk_id", "sku", "produk", "tanggal", "harga_lama", "harga_baru",
                 "perubahan_harga_pct"]].reset_index(drop=True)


def efek_relatif(data: DataToko, produk_id: str, tanggal, jendela: int = 28) -> dict | None:
    """Perkiraan perubahan qty satu produk sejak `tanggal`, relatif terhadap semua produk lain.

    Yang dibandingkan adalah PORSI produk itu terhadap qty produk lain per hari, jadi naik-turunnya toko secara
    umum (hari ramai, toko makin ramai) tidak ikut terbaca. Regresi pada log porsi harian juga mengoreksi tanggal
    muda/tua (gajian), karena jendela sebelum dan sesudah bisa berisi jumlah tanggal muda yang berbeda:
        log(porsi) ~ sesudah + tanggal_muda + tanggal_tua + hari_dalam_minggu
    Mengembalikan efek dan rentang 95% (efek +/- 2 x galat baku) dalam persen, atau None bila data kurang.
    """
    it = data.item
    t = pd.Timestamp(tanggal)
    rentang = pd.date_range(data.tanggal_awal, data.tanggal_akhir, freq="D")
    semua = it.groupby("tanggal")["qty"].sum().reindex(rentang, fill_value=0)
    produk = it[it["produk_id"] == produk_id].groupby("tanggal")["qty"].sum().reindex(rentang, fill_value=0)
    lain = semua - produk
    jangkau = (rentang >= t - pd.Timedelta(days=jendela)) & (rentang < t + pd.Timedelta(days=jendela))
    r = rentang[jangkau]
    sesudah = (r >= t).astype(float)
    n_sebelum, n_sesudah = int((sesudah == 0).sum()), int(sesudah.sum())
    if n_sebelum < 14 or n_sesudah < 7 or produk[jangkau & (rentang < t)].sum() == 0:
        return None
    y = np.log(produk[jangkau].to_numpy() + 0.5) - np.log(lain[jangkau].to_numpy() + 0.5)
    X = np.column_stack([np.ones(len(r)), sesudah, ((r.day >= 25) | (r.day <= 2)).astype(float),
                         ((r.day >= 15) & (r.day <= 20)).astype(float), np.eye(7)[r.day_of_week][:, 1:]])
    b, *_ = np.linalg.lstsq(X, y, rcond=None)
    sisa = y - X @ b
    galat_baku = np.sqrt(sisa @ sisa / (len(y) - X.shape[1]) * np.linalg.pinv(X.T @ X)[1, 1])
    efek, bawah, atas = (np.exp([b[1], b[1] - 2 * galat_baku, b[1] + 2 * galat_baku]) - 1) * 100
    return dict(efek_pct=efek, bawah_pct=bawah, atas_pct=atas, hari_sesudah=n_sesudah,
                qty_sebelum=produk[jangkau & (rentang < t)].mean(), qty_sesudah=produk[jangkau & (rentang >= t)].mean())


def dampak_harga(data: DataToko, jendela: int = 28) -> pd.DataFrame:
    """Efek setiap perubahan harga pada jumlah terjual (lihat efek_relatif).

    kesimpulan = "turun jelas" / "naik jelas" bila rentang 95% tidak melewati 0, selain itu "belum jelas".
    Uji plasebo di notebook analisis menunjukkan efek palsu sekitar +/-5% tetap bisa muncul tanpa perubahan harga,
    jadi efek kecil sebaiknya dibaca sebagai indikasi, bukan kepastian.
    """
    ubah = perubahan_harga(data)
    baris = []
    for _, u in ubah.iterrows():
        e = efek_relatif(data, u["produk_id"], u["tanggal"], jendela)
        if e is None:
            continue
        lain_ubah = ubah[(ubah["produk_id"] == u["produk_id"]) & (ubah["tanggal"] != u["tanggal"])
                         & ((ubah["tanggal"] - u["tanggal"]).abs() < pd.Timedelta(days=jendela))]
        baris.append(dict(
            sku=u["sku"], produk=u["produk"], tanggal=u["tanggal"], harga_lama=u["harga_lama"],
            harga_baru=u["harga_baru"], perubahan_harga_pct=u["perubahan_harga_pct"], **e,
            kesimpulan="turun jelas" if e["atas_pct"] < 0 else "naik jelas" if e["bawah_pct"] > 0 else "belum jelas",
            catatan="ada perubahan harga lain di jendela yang sama" if len(lain_ubah) else ""))
    return pd.DataFrame(baris)


# ---------------------------------------------------------------- P6: pola belanja per nota

RENTANG_NOTA = [0, 10_000, 25_000, 50_000, 100_000, np.inf]
LABEL_RENTANG = ["< 10 rb", "10-25 rb", "25-50 rb", "50-100 rb", "> 100 rb"]


def pola_belanja(data: DataToko) -> dict:
    total = data.nota["total"]
    kelompok = pd.cut(total, RENTANG_NOTA, labels=LABEL_RENTANG, right=False)
    sebaran = kelompok.value_counts().reindex(LABEL_RENTANG).fillna(0).to_frame("nota")
    sebaran["persen"] = sebaran["nota"] / max(len(total), 1) * 100
    return dict(rata=float(total.mean()), median=float(total.median()), p90=float(total.quantile(0.9)),
                rata_item=float(data.nota["jumlah_item"].mean()) if data.ada_item else None, sebaran=sebaran)


def metode_bayar(data: DataToko) -> pd.DataFrame:
    """Porsi nota per metode bayar per bulan (persen). Kosong bila metode tidak tercatat."""
    n = data.nota[data.nota["metode_bayar"] != "tidak tercatat"]
    if n.empty:
        return pd.DataFrame()
    tabel = pd.crosstab(n["tanggal"].dt.to_period("M"), n["metode_bayar"], normalize="index") * 100
    tabel.index = tabel.index.to_timestamp()
    return tabel


# ---------------------------------------------------------------- P3: laporan stok kasir

def ringkasan_stok_laporan(stok: pd.DataFrame) -> dict:
    """Ringkasan laporan stok program kasir.

    Laporan ini tidak punya penjualan per produk, jadi yang bisa dinilai adalah KUALITAS catatan stok (stok minus
    = barang terjual tanpa barang masuk tercatat) dan modal yang tertahan di stok, bukan kapan stok habis.
    """
    positif = stok[stok["stok"] > 0].sort_values("nilai_stok", ascending=False)
    minus = stok[stok["stok"] < 0].sort_values("nilai_stok")
    kumulatif = positif["nilai_stok"].cumsum() / max(positif["nilai_stok"].sum(), 1) * 100
    n80 = int((kumulatif < 80).sum()) + 1 if len(positif) else 0
    return dict(produk=len(stok), minus=len(minus), minus_pct=len(minus) / max(len(stok), 1) * 100,
                nol=int((stok["stok"] == 0).sum()), tanpa_harga=int(stok["harga_beli"].isna().sum()),
                nilai_positif=float(positif["nilai_stok"].sum()), nilai_minus=float(minus["nilai_stok"].sum()),
                produk_80=n80, produk_80_pct=n80 / max(len(positif), 1) * 100, positif=len(positif),
                terbesar=positif.head(20), minus_terbesar=minus.head(20), tanggal=stok["tanggal_cetak"].max())


# ---------------------------------------------------------------- rekomendasi untuk owner

def rekomendasi(data: DataToko, cabang: list[str] | None = None) -> list[dict]:
    """Saran berbasis aturan dari angka di atas. Setiap saran membawa angka buktinya.

    prioritas: 1 = kerjakan hari ini, 2 = minggu ini, 3 = pertimbangkan.
    """
    saran: list[dict] = []
    cabang = cabang or data.daftar_cabang

    if data.ada_item and data.ada_produk:
        stok = status_stok(data, cabang)
        kelas = kinerja_produk(data).set_index("sku")["kelas"]
        for _, s in stok[stok["status"].isin(["Habis", "Kritis"])].iterrows():
            penting = kelas.get(s["sku"]) == "A"
            sisa = "sudah habis" if s["status"] == "Habis" else f"sisa {s['stok']:.0f}, cukup ±{angka(s['hari_tersisa'])} hari"
            saran.append(dict(prioritas=1, topik="Stok",
                              judul=f"Restock {s['produk']} di {NAMA_CABANG[s['cabang']]}",
                              alasan=f"{sisa}; rata-rata terjual {angka(s['terjual_per_hari'])}/hari"
                                     + ("; termasuk produk kelas A (penyumbang omzet utama)" if penting else ""),
                              tindakan=f"Pesan ±{s['saran_pesan']} unit agar cukup {TARGET_PERSEDIAAN} hari."))
        menipis = stok[stok["status"] == "Menipis"]
        if len(menipis):
            daftar = ", ".join(f"{r.produk} ({NAMA_CABANG[r.cabang]})" for r in menipis.head(5).itertuples())
            saran.append(dict(prioritas=2, topik="Stok", judul=f"{len(menipis)} produk menipis (cukup 4-7 hari)",
                              alasan=daftar, tindakan="Masukkan ke daftar belanja minggu ini."))
        lebih = stok[stok["status"].isin(["Berlebih", "Tidak laku"])]
        if len(lebih):
            daftar = ", ".join(f"{r.produk} ({NAMA_CABANG[r.cabang]})" for r in lebih.head(5).itertuples())
            saran.append(dict(prioritas=3, topik="Stok", judul=f"{len(lebih)} stok berlebih atau tidak laku",
                              alasan=f"Persediaan lebih dari 45 hari: {daftar}",
                              tindakan="Tahan pembelian ulang; pertimbangkan promo atau paket bundling."))

    if data.ada_stok_laporan and not data.ada_produk:
        r = ringkasan_stok_laporan(data.stok_laporan)
        if r["minus_pct"] > 5:
            saran.append(dict(prioritas=1, topik="Stok", judul="Catatan stok di program kasir belum bisa dipercaya",
                              alasan=f"{ribuan(r['minus'])} dari {ribuan(r['produk'])} produk "
                                     f"({persen(r['minus_pct'], False)}) stoknya minus, total "
                                     f"{rupiah(r['nilai_minus'])}. Artinya barang terjual tanpa barang masuk tercatat.",
                              tindakan="Lakukan stok opname bertahap, mulai dari produk bernilai stok terbesar, dan "
                                       "catat setiap barang masuk. Saran restock otomatis baru bisa dipakai setelah itu."))
        saran.append(dict(prioritas=3, topik="Stok", judul=f"Modal tertahan di stok {rupiah(r['nilai_positif'])}",
                          alasan=f"{ribuan(r['produk_80'])} produk ({persen(r['produk_80_pct'], False)} dari produk "
                                 f"berstok) menyimpan 80% nilai stok (harga beli).",
                          tindakan="Cek apakah produk-produk ini laku; tahan pembelian ulang untuk yang jarang terjual."))

    if data.jumlah_hari >= 14:
        pola = pola_hari(data)
        ramai = pola["indeks"].idxmax()
        saran.append(dict(prioritas=2, topik="Operasional", judul=f"Hari {ramai} paling ramai",
                          alasan=f"Omzet rata-rata hari {ramai} {persen(pola.loc[ramai, 'indeks'] - 100)} "
                                 f"dibanding rata-rata harian ({rupiah(pola.loc[ramai, 'rata_omzet'])})."
                                 + (f" Data baru {data.jumlah_hari} hari, jadi tiap hari baru terlihat "
                                    f"{int(pola['jumlah_hari'].min())}-{int(pola['jumlah_hari'].max())} kali; "
                                    "pola ini masih bisa berubah." if data.jumlah_hari < 56 else ""),
                          tindakan=f"Pastikan stok produk {'kelas A' if data.ada_item else 'paling laku'} "
                                   f"penuh sebelum hari {ramai}."))

    if data.jumlah_hari >= MIN_HARI_PREDIKSI:
        r = ramalan(deret_omzet(data))
        tujuh = omzet_harian(data, per_cabang=False)["total"].iloc[-7:].sum()
        depan = r["masa_depan"]["prediksi"].sum()
        saran.append(dict(prioritas=2, topik="Prediksi", judul=f"Perkiraan omzet 7 hari ke depan {rupiah(depan)}",
                          alasan=f"{persen((depan / tujuh - 1) * 100)} dibanding 7 hari terakhir "
                                 f"({rupiah(tujuh)}); model: {r['model']}.",
                          tindakan="Sesuaikan jumlah belanja stok minggu depan dengan perkiraan ini."))

    if data.ada_item:
        dampak = dampak_harga(data)
        if len(dampak):
            turun = dampak[(dampak["perubahan_harga_pct"] > 0) & (dampak["kesimpulan"] == "turun jelas")]
            for _, d in turun.iterrows():
                saran.append(dict(prioritas=2, topik="Harga",
                                  judul=f"Penjualan {d['produk']} turun setelah harga naik",
                                  alasan=f"Harga {rupiah(d['harga_lama'])} → {rupiah(d['harga_baru'])} "
                                         f"({persen(d['perubahan_harga_pct'])}) sejak {tanggal_id(d['tanggal'])}; "
                                         f"perkiraan efek pada qty {persen(d['efek_pct'])} (rentang "
                                         f"{persen(d['bawah_pct'])} s.d. {persen(d['atas_pct'])}).",
                                  tindakan="Cek harga pesaing; pertimbangkan kenaikan yang lebih kecil."))

    if data.jumlah_hari >= 56 and len(cabang) > 1:
        tumbuh = pertumbuhan_cabang(saring(data, cabang))
        teks = "; ".join(f"{NAMA_CABANG[r.cabang]} {persen(r.perubahan_pct)}" for r in tumbuh.itertuples())
        saran.append(dict(prioritas=3, topik="Cabang", judul="Perubahan omzet 4 minggu terakhir",
                          alasan=f"Dibanding 4 minggu sebelumnya: {teks}.",
                          tindakan="Cabang yang tumbuh paling cepat perlu dicek kecukupan stoknya."))

    return sorted(saran, key=lambda s: s["prioritas"])
