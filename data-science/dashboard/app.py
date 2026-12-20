"""Dasbor penjualan SRC Alfiamart (Streamlit).

Jalankan dari root repo:  streamlit run data-science/dashboard/app.py

Semua angka dihitung oleh data-science/analisis/analitik.py, modul yang sama dengan notebook analisis.
Data yang di-upload hanya diproses di memori selama sesi berjalan dan tidak disimpan di server.
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analisis"))
import analitik as A  # noqa: E402

# Logo tas merah milik aplikasi web; bila file-nya tidak ada (mis. folder frontend dipindah), dasbor tetap jalan.
LOGO = Path(__file__).resolve().parents[2] / "frontend" / "public" / "merah.png"

st.set_page_config(page_title="Dasbor Penjualan SRC Alfiamart", page_icon=str(LOGO) if LOGO.exists() else ":material/bar_chart:",
                   layout="wide")
if LOGO.exists():
    st.logo(str(LOGO), size="large")

# Warna mengikuti token desain web app (frontend/src/index.css); tema Streamlit ada di .streamlit/config.toml.
# Seri: palet kategorikal tervalidasi (slot 1 merah merek, slot 2 biru, slot 3 amber; lolos cek buta warna dan
# kontras di latar putih). Status stok tetap memakai skala status tersendiri, selalu dengan ikon + label.
WARNA_SERI = ["#D6212A", "#2563EB", "#D97706"]
WARNA_CABANG = {"alfiamart1": WARNA_SERI[0], "alfiamart2": WARNA_SERI[1], A.TANPA_CABANG: WARNA_SERI[0]}
WARNA_KELAS = {"A": "#9B1C22", "B": "#D6212A", "C": "#EE8A8F"}   # satu hue (merah), gelap = paling penting
WARNA_STATUS = {"Habis": "#dc3c3d", "Kritis": "#f18a59", "Menipis": "#fbb315", "Aman": "#0aac23",
                "Berlebih": "#9c9c9c", "Tidak laku": "#9c9c9c"}
# Ikon 2D datar (Material Symbols bawaan Streamlit), bukan emoji; warnanya dari tema di .streamlit/config.toml.
IKON_STATUS = {"Habis": ":red[:material/block:]", "Kritis": ":orange[:material/error:]",
               "Menipis": ":yellow[:material/warning:]", "Aman": ":green[:material/check_circle:]",
               "Berlebih": ":gray[:material/inventory_2:]", "Tidak laku": ":gray[:material/hourglass_empty:]"}
IKON_PRIORITAS = {1: ":red[:material/today:] Hari ini", 2: ":yellow[:material/date_range:] Minggu ini",
                  3: ":gray[:material/lightbulb:] Pertimbangkan"}
# Tabel (st.dataframe) tidak bisa memuat ikon Material, jadi status di tabel = titik + label berwarna (warna teks
# yang lebih gelap supaya terbaca di latar putih).
WARNA_TEKS_STATUS = {"Habis": "#B51A22", "Kritis": "#C2410C", "Menipis": "#B45309", "Aman": "#047857",
                     "Berlebih": "#475569", "Tidak laku": "#475569"}
NETRAL = "#94A3B8"          # garis bantu dan batang pembanding (slate-400)
TINTA = "#111827"           # --color-ink
TINTA_2 = "#64748B"         # --color-slate, teks sekunder (sumbu, label)
GARIS = "#E2E8F0"           # --color-line
FONT = "Instrument Sans, system-ui, -apple-system, Segoe UI, sans-serif"

# Angka KPI memakai Barlow Condensed seperti label harga di web app; huruf yang sempit juga membuat angka rupiah
# panjang tidak terpotong di kartu metrik.
st.html("""<style>
@import url('https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@600;700&display=swap');
[data-testid="stMetricValue"] {
  font-family: "Barlow Condensed", "Instrument Sans", sans-serif;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  letter-spacing: -0.01em;
}
</style>""")


# ---------------------------------------------------------------- data

@st.cache_data(show_spinner="Memuat data demo...")
def muat_demo() -> A.DataToko:
    return A.muat_demo()


@st.cache_data(show_spinner="Memuat data simulasi...")
def muat_dummy() -> A.DataToko:
    return A.muat_dummy()


@st.cache_data(show_spinner="Memuat data asli...")
def muat_asli() -> A.DataToko:
    return A.muat_asli()


@st.cache_data(show_spinner="Membaca file...")
def muat_upload(berkas: tuple[tuple[str, bytes], ...]) -> A.DataToko:
    daftar = []
    for nama, isi in berkas:
        b = io.BytesIO(isi)
        b.name = nama
        daftar.append(b)
    return A.muat_file(daftar)


@st.cache_data(show_spinner="Menghitung prediksi...")
def hitung_ramalan(deret: pd.Series) -> dict:
    return A.ramalan(deret)


@st.cache_data(show_spinner="Menguji pengaruh fitur...")
def hitung_uji_fitur(deret: pd.Series) -> pd.DataFrame:
    return A.uji_fitur_regresi(deret)


@st.cache_data
def contoh_file(nama: str) -> bytes:
    if nama == "transaksi":   # 2 hari pertama data simulasi, cukup untuk melihat formatnya
        df = pd.read_csv(A.FOLDER_DUMMY / "transaksi.csv.gz")
        return df[df["occurred_at"].str[:10] <= "2026-06-02"].to_csv(index=False).encode("utf-8")
    return (A.FOLDER_DUMMY / "produk.csv").read_bytes()


# ---------------------------------------------------------------- bantuan grafik

def tata(fig: go.Figure, tinggi: int = 360, judul_y: str | None = None, satuan_x: bool = True) -> go.Figure:
    fig.update_layout(height=tinggi, margin=dict(l=8, r=8, t=36, b=8), separators=",.",
                      font=dict(family=FONT, color=TINTA_2, size=13),
                      legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0, title=None, font=dict(color=TINTA)),
                      hoverlabel=dict(font_family=FONT, font_color=TINTA, bgcolor="#FFFFFF", bordercolor=GARIS),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      bargap=0.25, barcornerradius=4)
    fig.update_xaxes(showgrid=False, showline=True, linewidth=1, linecolor="#CBD5E1")
    fig.update_yaxes(gridcolor=GARIS, zeroline=False, title=judul_y)
    return fig


def tampil(fig: go.Figure) -> None:
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def info_kurang(pesan: str) -> None:
    st.info(pesan, icon=":material/info:")


def pertanyaan(teks: str) -> None:
    st.caption(f"**Pertanyaan bisnis:** {teks}")


# ---------------------------------------------------------------- sidebar: sumber data dan filter

with st.sidebar:
    st.header("SRC Alfiamart")
    # Data asli hanya ada di laptop tim DS (diabaikan git), jadi di dasbor yang di-deploy bawaannya Data demo.
    pilihan_sumber = (["Data asli"] if A.file_asli() else []) + ["Data demo", "Simulasi 6 bulan", "Upload file"]
    sumber = st.radio("Sumber data", pilihan_sumber,
                      help="Data demo = data simulasi yang sama dengan database demo aplikasi web "
                           "(data-science/data/demo). Simulasi 6 bulan = data uji metode analisis, semua tab terisi "
                           "(data-science/data/dummy). Data asli = laporan kasir hasil wrangling, hanya di laptop.")
    if sumber == "Upload file":
        unggahan = st.file_uploader(
            "File penjualan (boleh lebih dari satu)", type=["csv", "gz", "json"], accept_multiple_files=True,
            help="Diterima: export transaksi aplikasi (per item), laporan kasir per nota hasil wrangling, "
                 "export produk atau laporan stok kasir (opsional, untuk halaman Stok).")
        st.caption("File hanya diproses selama sesi ini dan tidak disimpan.")
        with st.expander("Contoh format file"):
            st.download_button("Contoh export transaksi", contoh_file("transaksi"), "contoh_transaksi.csv",
                               "text/csv", width="stretch")
            st.download_button("Contoh export produk", contoh_file("produk"), "contoh_produk.csv", "text/csv",
                               width="stretch")

if sumber == "Data asli":
    data_penuh = muat_asli()
elif sumber == "Data demo":
    data_penuh = muat_demo()
elif sumber == "Simulasi 6 bulan":
    data_penuh = muat_dummy()
else:
    if not unggahan:
        st.title("Dasbor Penjualan SRC Alfiamart")
        st.info("Upload file penjualan di panel kiri. Bisa export transaksi dari aplikasi (per item) atau laporan "
                "kasir per nota, ditambah export produk bila ingin melihat stok.")
        st.stop()
    try:
        data_penuh = muat_upload(tuple((f.name, f.getvalue()) for f in unggahan))
    except A.DataTidakValid as e:
        st.title("Dasbor Penjualan SRC Alfiamart")
        st.error(f"File tidak bisa dipakai. {e}", icon=":material/error:")
        st.stop()

with st.sidebar:
    st.divider()
    kode_cabang = data_penuh.daftar_cabang
    if kode_cabang == [A.TANPA_CABANG]:
        cabang = kode_cabang
        st.caption("Data ini tidak mencatat cabang, jadi filter cabang tidak tersedia.")
    else:
        cabang = st.multiselect("Cabang", kode_cabang, default=kode_cabang, format_func=A.NAMA_CABANG.get)
        if not cabang:
            cabang = kode_cabang
    awal_data, akhir_data = data_penuh.tanggal_awal.date(), data_penuh.tanggal_akhir.date()
    pilihan = {"7 hari terakhir": 7, "28 hari terakhir": 28, "90 hari terakhir": 90, "Semua data": None,
               "Pilih sendiri": -1}
    bawaan = "28 hari terakhir" if data_penuh.jumlah_hari >= 56 else "Semua data"
    rentang = st.selectbox("Rentang tanggal", list(pilihan), index=list(pilihan).index(bawaan))
    if pilihan[rentang] == -1:
        nilai = st.date_input("Dari - sampai", (awal_data, akhir_data), min_value=awal_data, max_value=akhir_data,
                              format="DD/MM/YYYY")
        awal, akhir = (nilai[0], nilai[-1]) if isinstance(nilai, tuple) and nilai else (awal_data, akhir_data)
    elif pilihan[rentang] is None:
        awal, akhir = awal_data, akhir_data
    else:
        awal, akhir = max(awal_data, akhir_data - pd.Timedelta(days=pilihan[rentang] - 1).to_pytimedelta()), akhir_data
    st.caption(f"Data tersedia {A.tanggal_id(awal_data)} s.d. {A.tanggal_id(akhir_data)} "
               f"({data_penuh.jumlah_hari} hari).")

data = A.saring(data_penuh, cabang, awal, akhir)          # untuk Ringkasan, Tren, Produk, Pola Belanja
data_kini = A.saring(data_penuh, cabang)                    # kondisi terbaru: Stok, Prediksi, Harga, Saran

# ---------------------------------------------------------------- kepala halaman

st.title("Dasbor Penjualan SRC Alfiamart")
st.caption(f"Sumber: {data_penuh.sumber} · Cabang: {', '.join(A.NAMA_CABANG[c] for c in cabang)} · "
           f"{A.tanggal_id(awal)} s.d. {A.tanggal_id(akhir)}")
if sumber == "Data demo":
    st.warning("**DATA DEMO (SIMULASI).** Data yang sama dengan data demo di aplikasi web, dibuat oleh program, "
               "bukan penjualan asli SRC Alfiamart. Transaksi yang dibuat di aplikasi saat demo tidak ikut tampil "
               "di sini.", icon=":material/warning:")
elif data_penuh.simulasi:
    st.warning("**DATA SIMULASI.** Angka di dasbor ini dibuat oleh program untuk uji coba, bukan penjualan asli "
               "SRC Alfiamart. Pola yang terlihat (hari ramai, efek harga, stok) sengaja dimasukkan ke data. "
               "Pilih **Upload file** di panel kiri untuk memakai data asli.", icon=":material/warning:")
elif sumber == "Data asli":
    st.info("**DATA ASLI** dari laporan program kasir. Laporan per nota tidak memuat rincian barang, jadi tab "
            "**Produk** dan **Harga** baru terisi setelah ada export transaksi dari aplikasi. Pilih **Simulasi 6 bulan** "
            "untuk melihat contoh semua fitur.", icon=":material/info:")
if data_penuh.peringatan:
    with st.expander(f"{len(data_penuh.peringatan)} catatan tentang file", icon=":material/warning:"):
        for p in data_penuh.peringatan:
            st.write(f"- {p}")
if data.nota.empty:
    st.error("Tidak ada transaksi pada cabang dan rentang tanggal yang dipilih.")
    st.stop()

def tampil_stok_laporan(stok_lap: pd.DataFrame) -> None:
    """Tab Stok untuk laporan stok program kasir (tanpa penjualan per produk)."""
    r = A.ringkasan_stok_laporan(stok_lap)
    st.caption(f"Sumber: laporan stok program kasir, posisi pada {A.tanggal_id(r['tanggal'])}. Laporan ini tidak "
               "memuat penjualan per produk, jadi yang bisa dinilai adalah **kualitas catatan stok** dan **modal yang "
               "tertahan**, belum kapan stok habis. Saran restock per produk butuh export transaksi + produk dari "
               "aplikasi.")
    k = st.columns(4)
    k[0].metric("Produk di laporan", A.ribuan(r["produk"]), border=True)
    k[1].metric("Stok minus", f"{A.ribuan(r['minus'])} ({A.persen(r['minus_pct'], False)})", border=True,
                help="Barang tercatat terjual lebih banyak dari yang tercatat masuk. Angka stoknya tidak bisa dipercaya.")
    k[2].metric("Nilai stok (harga beli)", A.rupiah(r["nilai_positif"]), border=True,
                help="Jumlah stok x harga beli untuk produk berstok positif, yaitu modal yang tertahan di rak.")
    k[3].metric("Nilai stok minus", A.rupiah(r["nilai_minus"]), border=True)
    if r["minus_pct"] > 5:
        st.warning(f"**{A.persen(r['minus_pct'], False)} produk stoknya minus.** Barang terjual tanpa barang masuk "
                   "tercatat, jadi angka stok di program kasir belum bisa dipakai untuk saran restock. Perlu stok "
                   "opname dan pencatatan barang masuk.", icon=":material/warning:")

    kiri, kanan = st.columns([3, 2])
    with kiri:
        atas = r["terbesar"].iloc[::-1]
        st.markdown(f"**20 produk dengan nilai stok terbesar** ({A.ribuan(r['produk_80'])} produk menyimpan 80% "
                    "nilai stok)")
        fig = go.Figure(go.Bar(y=atas["produk"], x=atas["nilai_stok"] / 1e6, orientation="h",
                               marker_color=WARNA_CABANG["alfiamart1"], customdata=np.c_[atas["nilai_stok"], atas["stok"]],
                               text=[A.rupiah_singkat(v) for v in atas["nilai_stok"]], textposition="outside",
                               cliponaxis=False, hovertemplate="<b>%{y}</b><br>Nilai Rp%{customdata[0]:,.0f}<br>"
                                                               "Stok %{customdata[1]:,.0f}<extra></extra>"))
        fig.update_yaxes(categoryorder="array", categoryarray=list(atas["produk"]))
        tampil(tata(fig, 560, None).update_xaxes(title="Nilai stok (juta Rp)"))
    with kanan:
        st.markdown("**Stok minus terbesar** (prioritas stok opname)")
        m = r["minus_terbesar"]
        st.dataframe(pd.DataFrame({"Produk": m["produk"], "Stok": m["stok"].round(1), "Satuan": m["satuan"],
                                   "Nilai": m["nilai_stok"].map(A.rupiah)}), hide_index=True, height=560)
    cari = st.text_input("Cari produk di laporan stok", placeholder="mis. minyak, beras, gula")
    if cari:
        hasil = stok_lap[stok_lap["produk"].str.contains(cari, case=False, regex=False)]
        st.dataframe(pd.DataFrame({"Kode": hasil["kode"], "Produk": hasil["produk"], "Stok": hasil["stok"].round(1),
                                   "Satuan": hasil["satuan"], "Harga beli": hasil["harga_beli"].map(
                                       lambda v: A.rupiah(v) if pd.notna(v) else "-"),
                                   "Nilai stok": hasil["nilai_stok"].map(A.rupiah)}), hide_index=True)
        st.caption(f"{len(hasil)} produk cocok.")


tab = st.tabs(["Ringkasan", "Tren & hari ramai", "Produk", "Stok", "Prediksi", "Harga", "Pola belanja",
               "Saran"])


# ---------------------------------------------------------------- Ringkasan

@st.cache_data(show_spinner="Menyusun saran...")
def hitung_saran(_data: A.DataToko, kunci: tuple) -> list[dict]:
    return A.rekomendasi(_data, list(kunci[0]))


saran = hitung_saran(data_kini, (tuple(cabang), data_penuh.sumber, str(data_penuh.tanggal_akhir),
                                 len(data_penuh.nota), float(data_penuh.nota["total"].sum()), data_penuh.ada_produk))

with tab[0]:
    kini, lalu = A.bandingkan_periode(data_penuh, cabang, awal, akhir)

    def delta(kunci: str) -> str | None:
        if not lalu or not lalu.get(kunci):
            return None
        return A.persen((kini[kunci] / lalu[kunci] - 1) * 100) + " vs periode lalu"

    k = st.columns(4)
    k[0].metric("Omzet", A.rupiah(kini["omzet"]), delta("omzet"), border=True)
    k[1].metric("Jumlah nota", f"{kini['nota']:,}".replace(",", "."), delta("nota"), border=True)
    k[2].metric("Rata-rata per nota", A.rupiah(kini["rata_nota"]), delta("rata_nota"), border=True)
    if kini["item"] is not None:
        k[3].metric("Item terjual", f"{kini['item']:,.0f}".replace(",", "."), delta("item"), border=True)
    else:
        k[3].metric("Omzet per hari", A.rupiah(kini["omzet_per_hari"]), border=True)

    if data.jumlah_hari > 1:
        harian = A.omzet_harian(data, per_cabang=False)["total"]
        fig = go.Figure(go.Bar(x=harian.index, y=harian / 1e6, marker_color=WARNA_CABANG["alfiamart1"],
                               customdata=harian, hovertemplate="%{x|%d %b %Y}<br>Rp%{customdata:,.0f}<extra></extra>"))
        tampil(tata(fig, 260, "Omzet harian (juta Rp)"))
    else:
        info_kurang("Data hanya 1 hari, jadi grafik harian belum bisa dibuat.")

    st.subheader("Saran teratas")
    if saran:
        for s in saran[:3]:
            st.markdown(f"**{IKON_PRIORITAS[s['prioritas']]} · {s['judul']}**  \n{s['alasan']}  \n→ {s['tindakan']}")
        st.caption("Saran lengkap ada di tab **Saran**.")
    else:
        info_kurang("Belum ada saran: data terlalu sedikit (butuh export per item, data produk, atau minimal 14 hari).")


# ---------------------------------------------------------------- Tren

with tab[1]:
    pertanyaan("Bagaimana tren omzet tiap cabang, dan hari apa yang paling ramai?")
    if data.jumlah_hari < A.MIN_HARI_TREN:
        info_kurang(f"Tren butuh minimal {A.MIN_HARI_TREN} hari data; rentang ini baru {data.jumlah_hari} hari.")
    else:
        harian = A.omzet_harian(data)
        fig = go.Figure()
        for kode in harian.columns:
            nama, warna = A.NAMA_CABANG[kode], WARNA_CABANG[kode]
            rata7 = harian[kode].rolling(7, min_periods=1).mean()
            fig.add_scatter(x=harian.index, y=harian[kode] / 1e6, mode="lines", line=dict(color=warna, width=1),
                            opacity=0.3, hoverinfo="skip", showlegend=False)
            fig.add_scatter(x=harian.index, y=rata7 / 1e6, mode="lines", line=dict(color=warna, width=2),
                            name=f"{nama} (rata-rata 7 hari)", customdata=np.c_[harian[kode], rata7],
                            hovertemplate=f"<b>{nama}</b><br>Hari itu: Rp%{{customdata[0]:,.0f}}<br>"
                                          "Rata-rata 7 hari: Rp%{customdata[1]:,.0f}<extra></extra>")
        fig.update_layout(hovermode="x unified", showlegend=len(harian.columns) > 1)   # 1 garis: tanpa legenda
        st.markdown("**Omzet harian per cabang**" if len(harian.columns) > 1
                    else f"**Omzet harian ({A.NAMA_CABANG[harian.columns[0]]})**")
        st.caption("Garis tipis = omzet per hari, garis tebal = rata-rata 7 hari terakhir.")
        tampil(tata(fig, 380, "Omzet (juta Rp)"))

        kiri, kanan = st.columns([3, 2])
        with kiri:
            pola = A.pola_hari(data)
            st.markdown("**Rata-rata omzet per hari dalam seminggu**")
            warna = [WARNA_SERI[0] if h == pola["indeks"].idxmax() else NETRAL for h in pola.index]
            fig = go.Figure(go.Bar(x=pola.index, y=pola["rata_omzet"] / 1e6, marker_color=warna,
                                   text=[A.persen(i - 100) for i in pola["indeks"]], textposition="outside",
                                   customdata=np.c_[pola["rata_omzet"], pola["rata_nota"]],
                                   hovertemplate="%{x}<br>Rata-rata Rp%{customdata[0]:,.0f}<br>"
                                                 "%{customdata[1]:,.0f} nota<extra></extra>"))
            tampil(tata(fig, 320, "Omzet (juta Rp)"))
            st.caption("Label = selisih terhadap rata-rata harian. Batang merah = hari paling ramai.")
        with kanan:
            if len(data.daftar_cabang) > 1 and data_kini.jumlah_hari >= 56:
                st.markdown("**Omzet 4 minggu terakhir vs 4 minggu sebelumnya**")
                tumbuh = A.pertumbuhan_cabang(data_kini)
                st.dataframe(pd.DataFrame({
                    "Cabang": tumbuh["cabang"].map(A.NAMA_CABANG),
                    "4 minggu terakhir": tumbuh["omzet_kini"].map(A.rupiah),
                    "4 minggu sebelumnya": tumbuh["omzet_lalu"].map(A.rupiah),
                    "Perubahan": tumbuh["perubahan_pct"].map(A.persen)}), hide_index=True)
            st.dataframe(pd.DataFrame({"Hari": pola.index, "Rata-rata omzet": pola["rata_omzet"].map(A.rupiah),
                                       "Rata-rata nota": pola["rata_nota"].round(0).astype(int),
                                       "Dibanding rata-rata": (pola["indeks"] - 100).map(A.persen)}),
                         hide_index=True)


# ---------------------------------------------------------------- Produk

with tab[2]:
    pertanyaan("Produk apa yang menyumbang omzet terbesar, dan produk apa yang lambat laku?")
    if not data.ada_item:
        info_kurang("Analisis produk butuh export transaksi per item dari aplikasi. Laporan kasir per nota tidak "
                    "mencatat produk apa saja yang terjual.")
    else:
        produk = A.kinerja_produk(data)
        jumlah_a = int((produk["kelas"] == "A").sum())
        st.markdown(f"**{jumlah_a} dari {len(produk)} produk menyumbang ±80% omzet** (kelas A). "
                    "Kelas B = 15% berikutnya, kelas C = 5% terakhir.")
        atas = produk.head(15).iloc[::-1]
        fig = go.Figure()
        for kelas in ["A", "B", "C"]:
            bag = atas[atas["kelas"] == kelas]
            if len(bag):
                fig.add_bar(y=bag["produk"], x=bag["omzet"] / 1e6, orientation="h", name=f"Kelas {kelas}",
                            marker_color=WARNA_KELAS[kelas], text=bag["porsi_pct"].map(lambda v: A.persen(v, False)),
                            textposition="outside", cliponaxis=False, customdata=np.c_[bag["omzet"], bag["qty"]],
                            hovertemplate="<b>%{y}</b><br>Omzet Rp%{customdata[0]:,.0f}<br>"
                                          "%{customdata[1]:,.0f} terjual<extra></extra>")
        fig.update_layout(barmode="overlay")
        fig.update_yaxes(categoryorder="array", categoryarray=list(atas["produk"]))
        st.markdown("**15 produk dengan omzet terbesar**")
        tampil(tata(fig, 470, None).update_xaxes(title="Omzet (juta Rp)").update_layout(margin_r=48))

        lambat = produk[(produk["kelas"] == "C") | (produk["hari_sejak_terjual"].fillna(999) >= 7)]
        st.markdown("**Produk lambat laku** (kelas C atau tidak terjual 7 hari terakhir)")
        st.dataframe(pd.DataFrame({
            "Produk": lambat["produk"], "Kategori": lambat["kategori"], "Terjual": lambat["qty"].astype(int),
            "Per hari": lambat["qty_per_hari"].round(1), "Omzet": lambat["omzet"].map(A.rupiah),
            "Porsi omzet": lambat["porsi_pct"].map(lambda v: A.persen(v, False)),
            "Terakhir terjual": lambat["terakhir_terjual"].map(lambda t: A.tanggal_id(t) if pd.notna(t) else "belum pernah"),
        }), hide_index=True)
        with st.expander("Tabel semua produk"):
            st.dataframe(pd.DataFrame({
                "Kelas": produk["kelas"], "Produk": produk["produk"], "Kategori": produk["kategori"],
                "Terjual": produk["qty"].astype(int), "Omzet": produk["omzet"].map(A.rupiah),
                "Porsi": produk["porsi_pct"].map(lambda v: A.persen(v, False)),
                "Kumulatif": produk["porsi_kumulatif_pct"].map(lambda v: A.persen(v, False))}), hide_index=True)


# ---------------------------------------------------------------- Stok

with tab[3]:
    pertanyaan("Produk apa yang stoknya akan habis dalam 3 hari, dan berapa yang perlu dipesan?")
    if data_kini.ada_stok_laporan and not (data_kini.ada_item and data_kini.ada_produk):
        tampil_stok_laporan(data_kini.stok_laporan)
    elif not (data_kini.ada_item and data_kini.ada_produk):
        info_kurang("Halaman stok butuh export transaksi per item + export produk dari aplikasi, atau laporan stok "
                    "dari program kasir.")
    else:
        stok = A.status_stok(data_kini, cabang)
        st.caption(f"Stok = posisi saat export produk dibuat. Laju jual = rata-rata {A.JENDELA_STOK} hari terakhir "
                   f"(s.d. {A.tanggal_id(data_kini.tanggal_akhir)}), tidak terpengaruh filter tanggal. "
                   f"Saran pesan = kebutuhan {A.TARGET_PERSEDIAAN} hari dikurangi stok.")
        hitung = stok["status"].value_counts()
        kolom = st.columns(5)
        for i, status in enumerate(["Habis", "Kritis", "Menipis", "Aman", "Berlebih"]):
            kolom[i].metric(f"{IKON_STATUS[status]} {status}", int(hitung.get(status, 0)), border=True)

        perlu = stok[stok["status"].isin(["Habis", "Kritis", "Menipis"])]
        st.markdown("**Perlu dipesan**")
        if perlu.empty:
            st.success("Tidak ada produk yang stoknya kurang dari 7 hari.")
        else:
            tabel = pd.DataFrame({
                "Status": perlu["status"].map(lambda s: f"● {s}"),
                "Produk": perlu["produk"], "Cabang": perlu["cabang"].map(A.NAMA_CABANG),
                "Stok": perlu["stok"].astype(int), "Terjual/hari": perlu["terjual_per_hari"].round(1),
                "Cukup (hari)": perlu["hari_tersisa"].round(1), "Saran pesan": perlu["saran_pesan"]})
            st.dataframe(tabel.style.map(lambda v: f"color: {WARNA_TEKS_STATUS[v[2:]]}; font-weight: 600",
                                         subset=["Status"]).format(precision=1, decimal=","),
                         hide_index=True)

        pilih = cabang[0] if len(cabang) == 1 else st.segmented_control(
            "Grafik untuk cabang", cabang, default=cabang[0], format_func=A.NAMA_CABANG.get) or cabang[0]
        bag = stok[stok["cabang"] == pilih].copy()
        bag["tampil"] = bag["hari_tersisa"].clip(upper=60)
        bag = bag.sort_values("tampil", ascending=False)
        fig = go.Figure()
        for status, warna in WARNA_STATUS.items():
            b = bag[bag["status"] == status]
            if len(b):
                teks = [status if status in ("Habis", "Tidak laku") else A.angka(h) + " hari"
                        for h in b["hari_tersisa"]]
                fig.add_bar(y=b["produk"], x=b["tampil"], orientation="h", name=status, marker_color=warna,
                            text=teks, textposition="outside", cliponaxis=False,
                            customdata=np.c_[b["stok"], b["terjual_per_hari"], b["hari_tersisa"]],
                            hovertemplate="<b>%{y}</b><br>Stok %{customdata[0]:,.0f}<br>Terjual %{customdata[1]:.1f}/hari"
                                          "<br>Cukup %{customdata[2]:.1f} hari<extra></extra>")
        # Label garis 3 dan 7 hari ditulis di keterangan, bukan di grafik: di layar HP kedua label bertumpuk.
        for batas in (3, 7):
            fig.add_vline(x=batas, line_width=1, line_dash="dot", line_color=NETRAL)
        fig.update_layout(barmode="overlay")
        fig.update_yaxes(categoryorder="array", categoryarray=list(bag["produk"]))
        st.markdown(f"**Stok cukup untuk berapa hari? ({A.NAMA_CABANG[pilih]})**")
        st.caption("Garis titik-titik = batas 3 hari (kritis) dan 7 hari (menipis). Batang lebih dari 60 hari "
                   "dipotong di 60.")
        # margin kanan memberi ruang label "90,6 hari" di ujung batang (di HP grafiknya sempit)
        tampil(tata(fig, max(360, 22 * len(bag)), None).update_xaxes(title="Cukup untuk berapa hari", range=[0, 68])
               .update_layout(margin_r=64))


# ---------------------------------------------------------------- Prediksi

with tab[4]:
    pertanyaan("Berapa perkiraan omzet 7 hari ke depan, dan seberapa akurat perkiraannya?")
    if data_kini.jumlah_hari < A.MIN_HARI_PREDIKSI:
        info_kurang(f"Prediksi butuh minimal {A.MIN_HARI_PREDIKSI} hari data (2 minggu untuk belajar + minimal "
                    f"2 minggu untuk menguji). Data ini baru {data_kini.jumlah_hari} hari.")
    else:
        deret = A.deret_omzet(data_kini)
        r = hitung_ramalan(deret)
        depan = r["masa_depan"]
        tujuh = deret.iloc[-7:].sum()
        k = st.columns(3)
        k[0].metric("Perkiraan omzet 7 hari ke depan", A.rupiah(depan["prediksi"].sum()),
                    A.persen((depan["prediksi"].sum() / tujuh - 1) * 100) + " vs 7 hari terakhir", border=True)
        k[1].metric("Rata-rata meleset per hari (MAE)", A.rupiah(r["tabel"].loc[r["model"], "MAE"]),
                    border=True, help=f"Diukur dengan uji mundur: model menebak {r['lipatan']} minggu terakhir yang sudah "
                                      "diketahui jawabannya.")
        k[2].metric("Model terpilih", r["model"].split(" (")[0], border=True, help=r["model"])

        uji = r["detail"][r["detail"]["model"] == r["model"]]
        lalu = deret.iloc[-56:]
        fig = go.Figure()
        fig.add_scatter(x=lalu.index, y=lalu / 1e6, mode="lines", name="Omzet aktual",
                        line=dict(color=WARNA_CABANG["alfiamart1"], width=2), customdata=lalu,
                        hovertemplate="Aktual Rp%{customdata:,.0f}<extra></extra>")
        fig.add_scatter(x=uji["tanggal"], y=uji["prediksi"] / 1e6, mode="lines", name="Tebakan saat uji mundur",
                        line=dict(color=WARNA_CABANG["alfiamart2"], width=2, dash="dot"), customdata=uji["prediksi"],
                        hovertemplate="Tebakan Rp%{customdata:,.0f}<extra></extra>")
        fig.add_scatter(x=list(depan.index) + list(depan.index[::-1]),
                        y=list(depan["atas"] / 1e6) + list(depan["bawah"][::-1] / 1e6), fill="toself", mode="lines",
                        fillcolor="rgba(37,99,235,0.15)", line=dict(width=0), name="Rentang 80%", hoverinfo="skip")
        fig.add_scatter(x=depan.index, y=depan["prediksi"] / 1e6, mode="lines+markers", name="Prediksi 7 hari",
                        line=dict(color=WARNA_CABANG["alfiamart2"], width=2), marker=dict(size=8),
                        customdata=np.c_[depan["prediksi"], depan["bawah"], depan["atas"]],
                        hovertemplate="Prediksi Rp%{customdata[0]:,.0f}<br>(Rp%{customdata[1]:,.0f} - "
                                      "Rp%{customdata[2]:,.0f})<extra></extra>")
        fig.update_layout(hovermode="x unified")
        st.markdown(f"**Omzet harian {', '.join(A.NAMA_CABANG[c] for c in cabang)}: 8 minggu terakhir dan "
                    "7 hari ke depan**")
        tampil(tata(fig, 400, "Omzet (juta Rp)"))

        kiri, kanan = st.columns([3, 2])
        with kiri:
            st.markdown(f"**Perbandingan model (uji mundur {r['lipatan']} x 7 hari)**")
            t = r["tabel"]
            st.dataframe(pd.DataFrame({
                "Model": t.index, "MAE": t["MAE"].map(A.rupiah), "RMSE": t["RMSE"].map(A.rupiah),
                "MAPE": t["MAPE_pct"].map(lambda v: A.persen(v, False)),
                "Vs naif musiman": t["lebih_baik_dari_naif_musiman_pct"].map(
                    lambda v: ("lebih baik " if v >= 0 else "lebih buruk ") + A.persen(abs(v), False))}),
                hide_index=True)
            st.caption("MAE = rata-rata selisih tebakan per hari. RMSE = seperti MAE tetapi lebih menghukum meleset "
                       "besar. MAPE = selisih dalam persen. Model dengan MAE terkecil dipakai untuk prediksi.")
        with kanan:
            st.markdown("**Prediksi per hari**")
            st.dataframe(pd.DataFrame({
                "Tanggal": [f"{A.NAMA_HARI[t.day_of_week]}, {A.tanggal_id(t)}" for t in depan.index],
                "Prediksi": depan["prediksi"].map(A.rupiah),
                "Rentang 80%": [f"{A.rupiah_singkat(b)} - {A.rupiah_singkat(a)}"
                                for b, a in zip(depan["bawah"], depan["atas"])]}), hide_index=True)
        if r["lipatan"] < 4:
            st.caption(f"Catatan: data baru {len(deret)} hari, jadi uji mundur hanya {r['lipatan']} x 7 hari. Urutan "
                       "model bisa berubah setelah data bertambah; anggap prediksi ini perkiraan kasar.")
        if data_penuh.simulasi:
            st.caption("Catatan: pada data simulasi, model regresi unggul karena data memang dibuat dari pola hari, "
                       "gajian, dan tren yang sama. Pada data asli, urutan model bisa berbeda.")

        # Feature engineering: pengaruh tiap kelompok fitur pada model regresi (ablation), uji mundur yang sama
        st.markdown(f"**Pengaruh fitur pada model regresi (uji mundur {r['lipatan']} x 7 hari)**")
        st.caption("Fitur regresi dibuat dari tanggal: **hari** (Senin–Minggu), **gajian** (tanggal muda 25–2 dan "
                   "tanggal tua 15–20), dan **tren** (lama sejak awal data). Model dilatih ulang dengan kombinasi "
                   "fitur yang berbeda lalu diuji dengan cara yang sama seperti tabel di atas.")
        uf = hitung_uji_fitur(deret)
        st.dataframe(pd.DataFrame({
            "Fitur": uf.index, "Jumlah kolom": uf["jumlah_kolom"], "MAE": uf["MAE"].map(A.rupiah),
            "MAPE": uf["MAPE_pct"].map(lambda v: A.persen(v, False)),
            "Vs hari saja": [("acuan" if nama == "Hari saja" else
                              ("lebih baik " if v <= 0 else "lebih buruk ") + A.persen(abs(v), False))
                             for nama, v in uf["perubahan_MAE_vs_hari_saja_pct"].items()]}),
            hide_index=True)
        terbaik_fitur = uf["MAE"].idxmin()
        lengkap = "Hari + gajian + tren (dipakai)"
        selisih = (uf.loc[lengkap, "MAE"] / uf.loc[terbaik_fitur, "MAE"] - 1) * 100
        if terbaik_fitur == lengkap:
            st.caption("Fitur lengkap paling akurat: setiap kelompok fitur membantu tebakan pada data ini.")
        elif selisih < 3:
            st.caption(f"Selisih antarkombinasi kecil (fitur lengkap hanya {A.persen(selisih, False)} di belakang "
                       f"**{terbaik_fitur}**), jadi pada data ini fitur tambahan belum berpengaruh berarti.")
        else:
            st.caption(f"Pada data ini, kombinasi **{terbaik_fitur}** lebih akurat daripada fitur lengkap. "
                       "Fitur yang tidak membantu biasanya karena datanya belum cukup panjang untuk mempelajari "
                       "polanya (misalnya efek gajian butuh beberapa kali tanggal muda).")


# ---------------------------------------------------------------- Harga

with tab[5]:
    pertanyaan("Setelah harga suatu produk naik atau turun, apakah jumlah terjualnya berubah?")
    if not data_kini.ada_item:
        info_kurang("Analisis harga butuh export transaksi per item (harga jual tercatat per item).")
    else:
        dampak = A.dampak_harga(data_kini)
        if dampak.empty:
            info_kurang("Belum ada perubahan harga yang bisa dianalisis (butuh minimal 14 hari sebelum dan 7 hari "
                        "sesudah perubahan).")
        else:
            st.caption("Perubahan harga dibaca dari harga jual di transaksi. Efek dihitung dari porsi produk terhadap "
                       "produk lain, 28 hari sebelum vs sesudah, dan sudah dikoreksi hari dan tanggal gajian. "
                       "**Belum jelas** = rentang efeknya masih melewati 0, jadi bisa saja kebetulan.")
            ikon = {"turun jelas": "↓ Turun jelas", "naik jelas": "↑ Naik jelas", "belum jelas": "– Belum jelas"}
            warna_ikon = {"↓": "#B51A22", "↑": "#047857", "–": "#475569"}
            tabel = pd.DataFrame({
                "Tanggal": dampak["tanggal"].map(A.tanggal_id), "Produk": dampak["produk"],
                "Harga": [f"{A.rupiah(a)} → {A.rupiah(b)}" for a, b in zip(dampak["harga_lama"], dampak["harga_baru"])],
                "Perubahan harga": dampak["perubahan_harga_pct"].map(A.persen),
                "Terjual/hari sebelum → sesudah": [f"{a:.1f} → {b:.1f}".replace(".", ",")
                                                  for a, b in zip(dampak["qty_sebelum"], dampak["qty_sesudah"])],
                "Efek harga": dampak["efek_pct"].map(A.persen),
                "Rentang 95%": [f"{A.persen(b)} s.d. {A.persen(a)}" for b, a in zip(dampak["bawah_pct"], dampak["atas_pct"])],
                "Kesimpulan": dampak["kesimpulan"].map(ikon)})
            st.dataframe(tabel.style.map(lambda v: f"color: {warna_ikon.get(str(v)[:1], TINTA)}; font-weight: 600",
                                         subset=["Kesimpulan"]), hide_index=True)

            label = [f"{r.produk} ({A.tanggal_id(r.tanggal)})" for r in dampak.itertuples()]
            i = st.selectbox("Lihat grafik", range(len(label)), format_func=lambda j: label[j])
            u = dampak.iloc[i]
            it = data_kini.item
            sku_id = it.loc[it["sku"] == u["sku"], "produk_id"].iloc[0]
            rentang_h = pd.date_range(u["tanggal"] - pd.Timedelta(days=28), min(u["tanggal"] + pd.Timedelta(days=27),
                                                                                data_kini.tanggal_akhir))
            qty = it[it["produk_id"] == sku_id].groupby("tanggal")["qty"].sum().reindex(rentang_h, fill_value=0)
            fig = go.Figure()
            fig.add_bar(x=qty.index, y=qty, marker_color="#CBD5E1", name="Terjual per hari",
                        hovertemplate="%{x|%d %b}<br>%{y:,.0f} terjual<extra></extra>")
            fig.add_scatter(x=qty.index, y=qty.rolling(7, min_periods=1).mean(), mode="lines",
                            line=dict(color=WARNA_CABANG["alfiamart1"], width=2), name="Rata-rata 7 hari",
                            hovertemplate="Rata-rata 7 hari %{y:,.1f}<extra></extra>")
            fig.add_vline(x=u["tanggal"], line_width=1, line_dash="dot", line_color=NETRAL)
            fig.update_layout(hovermode="x unified")
            # Keterangan harga ditulis di luar grafik: anotasi teks di dalam grafik membuat sumbu tanggal melebar
            # jauh melewati data terakhir, terutama di layar HP.
            st.caption(f"Garis titik-titik = {A.tanggal_id(u['tanggal'])}, harga {A.rupiah(u['harga_lama'])} → "
                       f"{A.rupiah(u['harga_baru'])}.")
            tampil(tata(fig, 340, f"Terjual ({u['produk']})"))


# ---------------------------------------------------------------- Pola belanja

with tab[6]:
    pertanyaan("Berapa rata-rata belanja per nota, dan metode bayar apa yang paling sering dipakai?")
    pb = A.pola_belanja(data)
    k = st.columns(4)
    k[0].metric("Rata-rata per nota", A.rupiah(pb["rata"]), border=True)
    k[1].metric("Median per nota", A.rupiah(pb["median"]), border=True,
                help="Separuh nota nilainya di bawah angka ini. Lebih mewakili pembeli biasa daripada rata-rata.")
    k[2].metric("10% nota terbesar di atas", A.rupiah(pb["p90"]), border=True)
    if pb["rata_item"] is not None:
        k[3].metric("Rata-rata item per nota", A.angka(pb["rata_item"]), border=True)

    kiri, kanan = st.columns(2)
    with kiri:
        st.markdown("**Sebaran nilai nota**")
        sb = pb["sebaran"]
        fig = go.Figure(go.Bar(x=sb.index.astype(str), y=sb["persen"], marker_color=WARNA_CABANG["alfiamart1"],
                               text=sb["persen"].map(lambda v: A.persen(v, False)), textposition="outside",
                               customdata=sb["nota"], hovertemplate="%{x}<br>%{customdata:,.0f} nota "
                                                                    "(%{y:.1f}%)<extra></extra>"))
        tampil(tata(fig, 320, "Porsi nota (%)"))
    with kanan:
        mb = A.metode_bayar(data_kini)
        warna_mb = {"tunai": WARNA_SERI[0], "qris": WARNA_SERI[1], "transfer": WARNA_SERI[2]}
        nama_mb = {"tunai": "Tunai", "qris": "QRIS", "transfer": "Transfer"}
        if mb.empty:
            st.markdown("**Metode bayar**")
            info_kurang("Metode bayar tidak tercatat di file ini (laporan kasir per nota tidak menyimpannya).")
        elif len(mb) < 2:
            st.markdown("**Porsi metode bayar**")
            porsi = mb.iloc[-1].sort_values()
            fig = go.Figure(go.Bar(y=[nama_mb.get(m, m) for m in porsi.index], x=porsi.values, orientation="h",
                                   marker_color=[warna_mb.get(m, NETRAL) for m in porsi.index],
                                   text=[A.persen(v, False) for v in porsi.values], textposition="outside",
                                   cliponaxis=False, hovertemplate="%{y}: %{x:.1f}%<extra></extra>"))
            tampil(tata(fig, 320, None).update_xaxes(title="Porsi nota (%)"))
        else:
            st.markdown("**Porsi metode bayar per bulan**")
            st.caption("Memakai semua data (tidak terpengaruh filter tanggal) supaya tren bulanannya terlihat.")
            fig = go.Figure()
            for m in mb.columns:
                fig.add_scatter(x=mb.index, y=mb[m], mode="lines+markers+text", name=nama_mb.get(m, m),
                                line=dict(color=warna_mb.get(m, NETRAL), width=2), marker=dict(size=8),
                                text=[""] * (len(mb) - 1) + [A.persen(mb[m].iloc[-1], False)], textposition="middle right",
                                cliponaxis=False,
                                hovertemplate="%{x|%b %Y}: %{y:.1f}%<extra>" + m + "</extra>")
            fig.update_xaxes(tickformat="%b %Y", dtick="M1")
            tampil(tata(fig, 320, "Porsi nota (%)").update_layout(margin_r=40))


# ---------------------------------------------------------------- Saran

with tab[7]:
    st.caption(f"Saran dihitung dari data terbaru (s.d. {A.tanggal_id(data_kini.tanggal_akhir)}) untuk cabang "
               "terpilih, tidak terpengaruh filter tanggal. Setiap saran menyertakan angka buktinya.")
    if not saran:
        info_kurang("Belum ada saran: butuh export transaksi per item, export produk, atau minimal 14 hari data.")
    for prioritas in (1, 2, 3):
        bagian = [s for s in saran if s["prioritas"] == prioritas]
        if not bagian:
            continue
        st.subheader(IKON_PRIORITAS[prioritas])
        for s in bagian:
            with st.container(border=True):
                st.markdown(f"**{s['judul']}** · _{s['topik']}_  \n{s['alasan']}  \n→ **{s['tindakan']}**")
    if saran:
        st.download_button("Unduh saran (CSV)", pd.DataFrame(saran).to_csv(index=False).encode("utf-8"),
                           "saran_srcalfiamart.csv", "text/csv")

st.divider()
st.caption("Omzet = jumlah subtotal item dari transaksi yang tidak dibatalkan; nota = jumlah transaksi; waktu WIB. "
           "Definisi sama dengan ringkasan di web app (ai-service). Dibuat tim Data Science A26-CS165.")
