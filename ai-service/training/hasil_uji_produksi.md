# Hasil uji produksi: angka chatbot dan kartu ringkasan (AE-2)

Bukti bahwa jawaban penjualan di produksi sesuai dengan data di database. Diuji lewat website produksi
https://src-alfiamart-full-front.vercel.app pada 19 Des 2026 pukul 17.47 WIB, jadi permintaan melewati jalur yang
sama dengan owner: browser, front-end, back-end Express, layanan AI di Render (https://src-alfiamart.onrender.com),
lalu back-end `/export/*` dan database.

## Cara uji

1. Kunci jawaban dihitung langsung dari `data-science/data/demo/transaksi.csv.gz`, data yang dimuat ke database
   produksi, dengan definisi periode yang sama seperti `app/periods.py`: "kemarin" adalah 18 Des 00.00 sampai
   23.59.59,999 WIB; "hari ini" adalah 19 Des 00.00 sampai jam uji, dibandingkan dengan 18 Des 00.00 sampai jam
   yang sama. Transaksi yang dibatalkan tidak dihitung, seperti di `app/fakta.py`.
2. Pertanyaan penjualan dikirim ke chatbot, lalu kartu ringkasan di dasbor dibuka untuk periode yang sama.
3. Angka di jawaban chatbot dan kartu ringkasan dibandingkan dengan kunci jawaban.

## Hasil

| Periode | Kunci jawaban | Produksi |
|---|---|---|
| Kemarin (18 Des) | 81 transaksi, 228 item, omzet Rp2.924.800, +19,0% (pembanding 17 Des Rp2.458.200) | Sama persis |
| Kemarin per cabang | Alfiamart 1 Rp1.842.000 (138 item); Alfiamart 2 Rp1.082.800 (90 item) | Sama persis |
| Kemarin, 5 terlaris | Indocafe Coffeemix 31; Indomie Goreng 25; clear mentol 9 ml 20; Sampoerna Mild 16 18; MINYAK GORENG MITRA 1L 16 | Sama persis, urutan sama |
| Hari ini s.d. 17.47 | 77 transaksi, 197 item, Rp2.414.400; pembanding 18 Des 00.00–17.47: Rp2.196.900 | 78 transaksi, 198 item, Rp2.422.004, +10,2% |

### Selisih pada "hari ini"

Selisihnya tepat satu transaksi uji dari tim (1 item, Rp7.604, Alfiamart 1) yang tidak ada di data demo:
78 − 77 = 1 transaksi, 198 − 197 = 1 item, dan Rp2.422.004 − Rp2.414.400 = Rp7.604. Transaksi itu sudah dibatalkan
pada 19 Des sore. Angka +10,2% sesuai dengan omzet produksi dan pembanding dari CSV: (Rp2.422.004 − Rp2.196.900) /
Rp2.196.900 = 10,2%. Tanpa transaksi uji, persen dari CSV adalah +9,9%.

## Catatan

- Data demo adalah data **simulasi** berlabel, bukan penjualan asli toko. Nama dan satuan produk mengikuti laporan stok
  asli, tetapi harga, stok, dan jumlah terjual dibuat program (lihat `data-science/data/demo/README.md`).
- Uji ini mencakup angka penjualan. Jawaban harga dan stok (`tanya_produk`, `ubah_harga`) diuji dengan tes otomatis
  memakai data tiruan (`tests/test_chat_flow.py`), dan hasil uji produksinya belum dicatat di file ini.
- Kunci jawaban dihitung ulang dari CSV pada 19 Des tanpa memanggil layanan atau Gemini, dan hasilnya sama dengan
  tabel di atas.

## Bukti lain

| File | Isi |
|---|---|
| [`hasil_rag.md`](hasil_rag.md) | Ketepatan pencarian FAQ, pilihan ambang skor, waktu jawab, dan penilaian jawaban RAG |
| [`hasil_jalur.md`](hasil_jalur.md) | Jalur chat 118 kalimat (sapaan, penjualan, panduan, luar konteks, produk) dan penilaian jawaban sungguhan |
| [`hasil_keandalan_llm.md`](hasil_keandalan_llm.md) | Persen panggilan Gemini yang berhasil dan waktu jawab, dengan dan tanpa hedging |
| [`hasil_luar_konteks.md`](hasil_luar_konteks.md) | 15 pertanyaan di luar urusan toko dan cara bot menanganinya |
