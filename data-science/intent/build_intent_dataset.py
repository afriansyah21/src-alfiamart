"""
Generator dataset intent chatbot owner SRC Alfiamart (DATA SINTETIS).

Cara kerja:
1. Kalimat dasar (template) ditulis manual per intent. Satu template = satu group_id.
2. Template diisi slot {produk}, {harga}, {periode}, {periode_depan}, {cabang}
   sehingga entitas otomatis terlabeli.
3. Variasi dibuat dengan augmentasi ringan: huruf kecil, singkatan chat,
   partikel ("dong", "ya", "bot,"), hapus tanda baca, dan typo.
4. Duplikat (setelah dinormalisasi) dibuang.
5. Pembagian train/test dilakukan PER group_id, bukan per baris, supaya variasi
   dari kalimat dasar yang sama tidak bocor ke train dan test sekaligus.

6. Tahap 2 (--kali 2, default): variasi augmentasi ditambah sampai 2x per intent, termasuk
   penggantian sinonim. Variasi baru mengikuti split pola asalnya.

Jalankan dari folder ini:
    python build_intent_dataset.py                               # 1.560 baris (260 per intent)
    python build_intent_dataset.py --kali 1                      # 780 baris (130 per intent)
    python build_intent_dataset.py --produk daftar_produk.csv   # kolom wajib: nama, harga
Format --produk sama dengan file impor aplikasi (frontend/public/contoh-impor.csv).
"""
import argparse
import csv
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
KOLOM = ["id", "text", "intent", "produk", "harga", "periode", "cabang", "group_id", "sumber", "split"]
TEST_RATIO = 0.2  # porsi group_id per intent yang masuk data uji

# Contoh produk toko sembako + harga dasar (rupiah). BUKAN daftar produk asli UMKM;
# ganti lewat --produk begitu ekspor produk asli dari PIC tersedia.
PRODUK_CONTOH = [
    ("gula pasir", 18000), ("gula", 18000), ("minyak goreng", 20000),
    ("minyak goreng 2 liter", 38000), ("beras 5 kg", 75000), ("beras", 15000),
    ("telur ayam", 30000), ("telur", 30000), ("indomie goreng", 3500),
    ("mie instan", 3500), ("kopi sachet", 2000), ("kopi kapal api", 2000),
    ("teh pucuk", 4000), ("aqua 600ml", 4000), ("air galon", 22000),
    ("susu kental manis", 13000), ("susu bubuk", 45000), ("sabun cuci piring", 16000),
    ("sabun mandi", 4500), ("deterjen", 5000), ("gas 3 kg", 22000),
    ("tepung terigu", 13000), ("kecap manis", 10000), ("saos sambal", 9000),
    ("garam", 4000), ("pasta gigi", 12000), ("shampo sachet", 1000),
    ("roti tawar", 16000), ("mentega", 9000), ("biskuit", 8000),
]

# Nilai entitas yang dinormalisasi -> variasi tulisan di kalimat
PERIODE = {
    "hari_ini": ["hari ini", "hr ini"],
    "kemarin": ["kemarin", "kmrn", "kemaren"],
    "7_hari_terakhir": ["7 hari terakhir", "seminggu terakhir", "tujuh hari terakhir"],
    "minggu_ini": ["minggu ini", "mgg ini", "pekan ini"],
    "minggu_lalu": ["minggu lalu", "minggu kemarin", "pekan lalu"],
    "bulan_ini": ["bulan ini", "bln ini"],
    "bulan_lalu": ["bulan lalu", "bulan kemarin", "bln lalu"],
}
PERIODE_DEPAN = {
    "besok": ["besok", "bsk"],
    "minggu_depan": ["minggu depan", "mgg depan", "pekan depan"],
    "bulan_depan": ["bulan depan", "bln depan"],
}
CABANG = {
    "alfiamart1": ["cabang 1", "cabang satu", "toko 1", "alfiamart 1", "cab 1"],
    "alfiamart2": ["cabang 2", "cabang dua", "toko 2", "alfiamart 2", "cab 2"],
}

TEMPLATES = {
    # Harga, stok, dan info produk SAAT INI
    "tanya_produk": [
        "Berapa harga {produk} sekarang?",
        "Harga {produk} berapa ya?",
        "{produk} dijual berapa di toko?",
        "Cek harga {produk} dong",
        "Tolong infoin harga jual {produk}",
        "Sekarang {produk} harganya berapa?",
        "Harga {produk} di sistem udah berapa?",
        "{produk} sekarang dijual berapaan?",
        "Harga eceran {produk} berapa?",
        "Mau tau harga terbaru {produk}",
        "{produk} masih ada stoknya?",
        "Stok {produk} di {cabang} tinggal berapa?",
        "Cek stok {produk} di {cabang}",
        "Di {cabang} {produk} masih ada nggak?",
        "Sisa {produk} di {cabang} berapa?",
        "Stok {produk} masih banyak nggak?",
        "{produk} udah habis belum?",
        "Berapa stok {produk} di semua cabang?",
        "Ada {produk} di daftar produk nggak?",
        "Kode barang {produk} apa?",
        "{produk} masuk kategori apa?",
        "Satuan jual {produk} apa?",
        "Info produk {produk} dong",
        "Coba lihat detail {produk}",
        "Harga {produk} sama di semua cabang kan?",
        "Produk apa aja yang stoknya mau habis di {cabang}?",
        "Produk apa aja yang stoknya kosong?",
        "Ada produk apa aja di kategori sembako?",
    ],
    # Perintah mengubah / membatalkan harga produk tertentu
    "ubah_harga": [
        "Ubah harga {produk} jadi {harga}",
        "Ganti harga {produk} ke {harga}",
        "Tolong naikin harga {produk} jadi {harga}",
        "Turunin harga {produk} ke {harga}",
        "Harga {produk} sekarang {harga} ya, tolong diupdate",
        "Update harga {produk} jadi {harga}",
        "Set harga jual {produk} {harga}",
        "Mulai sekarang {produk} dijual {harga}",
        "{produk} naik jadi {harga}, tolong ubah",
        "Harga {produk} dari pusat jadi {harga}, update ya",
        "Benerin harga {produk}, harusnya {harga}",
        "Koreksi harga {produk} jadi {harga}",
        "{produk} jadi {harga}",
        "Perbarui harga {produk} menjadi {harga}",
        "Harga baru {produk}: {harga}",
        "Bisa tolong ubah harga {produk} jadi {harga}?",
        "Naikkan harga {produk} ke {harga} di semua cabang",
        "Turunkan harga {produk} jadi {harga} buat promo",
        "Harga {produk} salah input, balikin ke {harga}",
        "Ganti harga {produk} dong, jadi {harga}",
        "Tolong ganti harga {produk}",
        "Mau ubah harga {produk}",
        "Harga {produk} perlu diganti nih",
        "Batalin perubahan harga {produk} yang terakhir",
        "Kembalikan harga {produk} ke harga sebelumnya",
        "Undo perubahan harga {produk} tadi",
    ],
    # Minta ANGKA / FAKTA penjualan dan riwayat (transaksi, perubahan harga)
    "cek_penjualan": [
        "Berapa omzet {periode}?",
        "Total penjualan {periode} berapa?",
        "Penjualan {periode} dapet berapa?",
        "Ada berapa transaksi {periode}?",
        "Produk apa yang paling laku {periode}?",
        "Barang paling laris {periode} apa aja?",
        "5 produk terlaris {periode} apa aja?",
        "{produk} kejual berapa {periode}?",
        "Berapa banyak {produk} yang terjual {periode}?",
        "Omzet {cabang} {periode} berapa?",
        "Penjualan di {cabang} {periode} totalnya berapa?",
        "Rata-rata belanja per transaksi {periode} berapa?",
        "Tunjukin riwayat transaksi {periode}",
        "Lihat riwayat transaksi {cabang} {periode}",
        "Transaksi terbesar {periode} berapa?",
        "Total pemasukan {periode} berapa?",
        "Rekap penjualan {periode} dong",
        "Minta laporan penjualan {periode}",
        "Cabang mana yang omzetnya paling gede {periode}?",
        "Jam berapa toko paling rame {periode}?",
        "Berapa transaksi yang dibayar pakai QRIS {periode}?",
        "Metode bayar paling banyak dipakai {periode} apa?",
        "Riwayat perubahan harga {produk}",
        "Kapan terakhir harga {produk} diubah?",
        "Siapa yang terakhir ubah harga {produk}?",
        "Ada perubahan harga apa aja {periode}?",
        "Omzet {periode} sudah tembus sejuta belum?",
    ],
    # Minta PENJELASAN, SARAN, atau PREDIKSI (dijawab LLM + hasil analisis DS)
    "analisis_bisnis": [
        "Kenapa omzet {periode} turun?",
        "Kenapa penjualan {periode} lebih sepi?",
        "Kenapa untung {periode} menurun?",
        "Apa penyebab penjualan {produk} turun {periode}?",
        "Kok {produk} jarang laku sekarang?",
        "Kenapa {cabang} lebih sepi dari cabang lain?",
        "Kenapa omzet {cabang} beda jauh sama cabang lain?",
        "Kenapa transaksi {periode} lebih sedikit dari biasanya?",
        "Apa yang bikin {produk} laris {periode}?",
        "Jelasin kenapa {periode} rame banget",
        "Produk apa yang sebaiknya dinaikin harganya?",
        "Harga {produk} perlu diturunin nggak biar laku?",
        "Rekomendasi harga yang pas buat {produk} berapa?",
        "Apakah naikin harga {produk} bakal bikin penjualan turun?",
        "Saran dong biar penjualan naik",
        "Gimana caranya biar omzet {cabang} naik?",
        "Strategi apa biar {produk} lebih laku?",
        "Perlu bikin promo apa {periode_depan}?",
        "Prediksi penjualan {periode_depan} berapa?",
        "Perkiraan omzet {periode_depan} kira-kira berapa?",
        "{produk} perlu restock berapa buat {periode_depan}?",
        "Produk apa yang perlu distok lebih banyak {periode_depan}?",
        "Produk mana yang kurang laku dan sebaiknya dikurangi stoknya?",
        "Analisis penjualan {periode} dong",
        "Tren penjualan {produk} {periode} gimana?",
        "Ringkasin kondisi toko {periode}",
        "Kasih insight penjualan {periode}",
        "Performa toko {periode} gimana, ada masalah nggak?",
    ],
    # Cara memakai aplikasi / fitur (bot hanya mengarahkan ke dokumen FAQ, tanpa RAG)
    "tanya_panduan": [
        "Gimana cara impor produk dari Excel?",
        "Cara upload file CSV produk gimana?",
        "Format CSV buat impor kolomnya apa aja?",
        "Kalau impor ada baris yang ditolak, kenapa ya?",
        "Cara batalin perubahan harga gimana?",
        "Gimana cara ubah harga lewat aplikasi?",
        "Apa itu pratinjau sebelum simpan harga?",
        "Cara nambah produk baru gimana?",
        "Gimana cara hapus produk?",
        "Cara nonaktifin produk biar nggak muncul di kasir?",
        "Bisa tambah kategori produk baru nggak?",
        "Cara ngatur stok per cabang gimana?",
        "Kalau internet mati, transaksi kasir aman nggak?",
        "Transaksi offline nanti kesinkron sendiri?",
        "Status sinkronisasi gagal itu artinya apa?",
        "Kalau sinkron gagal harus ngapain?",
        "Bedanya status tertunda sama gagal apa?",
        "Gimana cara cek status sinkronisasi?",
        "Kenapa transaksi tadi statusnya tertunda?",
        "Harga yang diubah langsung muncul di kasir nggak?",
        "Kenapa harga di katalog belum berubah?",
        "Katalog pelanggan bisa dibuka lewat HP?",
        "Cara lihat riwayat perubahan harga di menu mana?",
        "Menu dasbor penjualan ada di mana?",
        "Cara baca grafik di dasbor gimana?",
        "Filter di dasbor fungsinya buat apa?",
        "Gimana cara upload data penjualan ke dasbor?",
        "Fitur prediksi penjualan itu dihitung dari mana?",
        "Gimana cara bikin akun kasir baru?",
        "Login kasir pakai apa?",
        "Cara ganti password gimana?",
        "Kenapa kasir nggak bisa buka halaman ubah harga?",
        "Cara install aplikasi kasir di HP gimana?",
        "Data transaksi aman nggak kalau HP kasir mati?",
        "Kok aplikasinya lemot?",
        "Cara pakai chatbot ini gimana?",
        "Bot ini bisa bantu apa aja?",
        "Gimana cara pakai bot lewat Telegram?",
        "Perintah apa aja yang bisa aku kirim ke bot?",
        "Cara export laporan penjualan gimana?",
    ],
    # Di luar usaha toko; termasuk "hard negative" yang mirip intent lain
    # (harga emas/tiket, "kenapa ...", "cara ... gimana", "ubah ...")
    "di_luar_konteks": [
        "Cuaca besok gimana?",
        "Bikinin pantun dong",
        "Siapa presiden Indonesia sekarang?",
        "Harga emas hari ini berapa?",
        "Kurs dollar sekarang berapa?",
        "Harga bitcoin naik nggak?",
        "Harga iPhone terbaru berapa?",
        "Harga tiket pesawat ke Jakarta berapa?",
        "Saham BBCA hari ini naik nggak?",
        "Resep nasi goreng yang enak gimana?",
        "Gimana cara masak rendang?",
        "Cara bikin website gimana?",
        "Ubah bahasa HP ke bahasa Inggris gimana?",
        "Tolong ubah foto ini jadi kartun",
        "Kenapa langit warnanya biru?",
        "Kenapa bensin naik terus?",
        "Kenapa kucingku nggak mau makan?",
        "Rekomendasi film buat nonton malam ini",
        "Skor bola tadi malam berapa?",
        "Siapa yang menang piala dunia terakhir?",
        "Tolong kerjain PR matematika anakku",
        "Ceritain lelucon dong",
        "Terjemahin selamat pagi ke bahasa Inggris",
        "Jadwal sholat hari ini jam berapa?",
        "Berapa ongkir kirim paket ke Surabaya?",
        "Tips diet sehat apa aja?",
        "Tolong tulisin surat lamaran kerja",
        "Lagu yang lagi viral apa?",
        "Kapan lebaran tahun depan?",
        "Rekomendasi tempat liburan di Bali",
        "Apa ibu kota Australia?",
        "Ramalan zodiak hari ini apa?",
        "Berita terbaru hari ini apa?",
        "Kamu suka kopi nggak?",
        "Gimana cara daftar BPJS?",
        "Hitungin 125 kali 48",
        "Cara benerin motor mogok gimana?",
        "Bikinin puisi tentang hujan",
        "Kamu manusia atau robot?",
        "Kenapa HP aku cepet panas?",
    ],
}

# Pola pembeda untuk pasangan intent yang sering tertukar (hasil evaluasi: analisis_bisnis vs cek_penjualan,
# ubah_harga vs cek_penjualan, di_luar_konteks vs tanya_panduan/tanya_produk).
TAMBAHAN_POLA = {
    "analisis_bisnis": [
        "Coba analisa kenapa penjualan {produk} {periode} berubah",
        "Bandingkan penjualan {periode} dengan periode sebelumnya, apa yang beda?",
        "Apa yang menyebabkan omzet {cabang} turun {periode}?",
        "Tolong evaluasi performa toko {periode}",
        "Menurutmu produk apa yang paling potensial buat dinaikin harganya?",
        "Faktor apa yang bikin penjualan {periode} naik?",
        "Apakah {produk} masih layak dijual atau sebaiknya diganti?",
        "Gimana prospek penjualan {periode_depan}?",
        "Berikan rekomendasi stok {produk} untuk {periode_depan}",
        "Kenapa {produk} kurang laku padahal harganya murah?",
        "Jelaskan tren omzet {periode}",
        "Insight apa yang bisa diambil dari penjualan {periode}?",
        "Ada pola menarik nggak di penjualan {periode}?",
        "Menurut data, apa yang perlu aku perbaiki di toko {periode}?",
    ],
    "cek_penjualan": [
        "Berapa persen kenaikan omzet {periode} dibanding sebelumnya?",
        "Produk terlaris {cabang} {periode} apa?",
        "Berapa total item terjual {periode}?",
        "Daftar produk yang terjual {periode}",
        "Kapan harga {produk} terakhir naik?",
        "Harga {produk} sudah berapa kali berubah {periode}?",
        "Lihat riwayat harga {produk}",
        "Tampilkan perubahan harga {periode}",
        "Berapa jumlah nota {periode}?",
        "Nota terkecil dan terbesar {periode} berapa?",
    ],
    "ubah_harga": [
        "Batalkan perubahan harga {produk} tadi",
        "Cancel update harga {produk}",
        "Undo harga {produk}, balikin yang lama",
        "Harga {produk} yang barusan salah, tolong kembalikan",
        "Tolong ubah harga {produk} jadi {harga} untuk semua cabang",
        "Harga {produk} naik jadi {harga} mulai hari ini",
        "Revisi harga {produk} menjadi {harga}",
        "Atur ulang harga {produk} ke {harga}",
    ],
    "tanya_produk": [
        "Harga {produk} per satuan berapa?",
        "Berapa sih harga {produk} di kasir?",
        "Tolong sebutkan harga {produk}",
        "Harga jual {produk} saat ini berapa rupiah?",
        "Cek harga dan stok {produk}",
        "{produk} ready nggak di {cabang}?",
        "Masih ada berapa {produk} di gudang {cabang}?",
    ],
    "tanya_panduan": [
        "Cara melihat grafik penjualan di aplikasi gimana?",
        "Menu stok per cabang ada di mana?",
        "Cara lihat riwayat perubahan harga di aplikasi",
        "Gimana cara kirim ulang transaksi yang gagal sinkron?",
        "Bedanya akun owner dan akun kasir apa?",
        "Cara menambah cabang baru di aplikasi gimana?",
    ],
    "di_luar_konteks": [
        "Cara daftar kartu prakerja gimana?",
        "Gimana cara bikin SIM?",
        "Cara mengurus KTP yang hilang",
        "Bagaimana cara menanam cabai di pot?",
        "Cara install windows gimana?",
        "Berapa harga tiket kereta ke Bandung?",
        "Harga laptop gaming terbaru berapa?",
        "Penjualan mobil listrik di Indonesia gimana tahun ini?",
        "Kenapa harga minyak dunia naik?",
        "Analisis saham teknologi dong",
        "Prediksi cuaca minggu depan gimana?",
        "Tolong cek tagihan listrik rumahku",
        "Bagaimana cara membuka rekening bank online?",
        "Rekomendasi toko bangunan terdekat",
    ],
}
# Kategori cara bertanya yang belum terwakili (hasil analisis kesalahan). Ditulis sebagai kategori umum,
# bukan salinan kalimat data uji, supaya skor evaluasi tetap jujur.
TAMBAHAN_KATEGORI = {
    "tanya_produk": [
        "Kasih tau dong harga {produk} berapa",
        "Info harga {produk} terkini",
        "Pengen tahu {produk} dijual berapa",
        "{produk} berapaan harganya di toko kita?",
        "Boleh minta daftar harga {produk}?",
        "Harga {produk} yang berlaku sekarang berapa?",
        "Tolong cek berapa harga {produk} di aplikasi",
        "Stok sama harga {produk} gimana?",
    ],
    "ubah_harga": [
        "Harga {produk} tolong dijadikan {harga}",
        "Pasang harga {produk} {harga} ya",
        "Harga {produk} aku mau ganti ke {harga}",
        "Jual {produk} dengan harga {harga} mulai sekarang",
    ],
    "cek_penjualan": [
        "Laporan omzet {periode} mana?",
        "Ringkasan angka penjualan {periode}",
        "Minta data penjualan {cabang} {periode}",
        "Berapa pemasukan kotor {periode}?",
        "Catatan perubahan harga {produk} ada?",
        "Histori harga {produk} dong",
    ],
    "analisis_bisnis": [
        "Kenapa {produk} jadi favorit pembeli {periode}?",
        "Apa alasan omzet {periode} berbeda dari biasanya?",
        "Menurutmu apa penyebab {produk} cepat habis?",
        "Kok {cabang} bisa lebih ramai {periode}?",
        "Apa yang bisa dipelajari dari penjualan {periode}?",
        "Strategi harga apa yang cocok buat {produk}?",
    ],
    "tanya_panduan": [
        "Fitur apa saja yang ada di aplikasi ini?",
        "Chatbot ini fungsinya untuk apa?",
        "Ada tutorial pakai aplikasi kasir?",
        "Panduan lengkap aplikasi bisa dibaca di mana?",
        "Bagaimana cara mengganti nama produk di aplikasi?",
        "Gimana cara mengubah stok di aplikasi?",
    ],
    "di_luar_konteks": [
        "Cara bikin paspor gimana?",
        "Gimana cara daftar NPWP online?",
        "Cara mengganti kartu ATM yang hilang",
        "Bagaimana cara memperpanjang STNK?",
        "Tarif ojek online ke bandara berapa?",
        "Biaya servis AC berapa ya?",
        "Harga sewa kos di Jogja berapa?",
        "Kenapa anakku susah tidur?",
        "Kenapa jalanan macet terus?",
        "Gimana cara bikin kue bolu?",
    ],
}
# Topik dokumen FAQ aplikasi (ai-service/knowledge/faq, permintaan Rafiq 12 Des 2026) supaya pertanyaan FAQ tidak
# nyasar ke intent lain. Ditulis ulang dengan kata sendiri, BUKAN salinan judul FAQ, supaya judul FAQ tetap bisa
# dipakai sebagai uji jujur. Pasangan di_luar_konteks memakai kata aplikasi (akun, password, login) untuk aplikasi
# lain, supaya model tidak menganggap semua "cara ... akun/aplikasi" sebagai urusan aplikasi toko.
TAMBAHAN_FAQ = {
    "tanya_panduan": [
        # minta dokumen FAQ / bantuan secara langsung
        "Minta link FAQ dong",
        "FAQ aplikasinya ada di mana?",
        "Kirimin dokumen panduan aplikasi",
        "Ada buku panduan cara pakai aplikasi nggak?",
        "Aku bingung pakai aplikasinya, ada bantuan?",
        "Tutorial pakai aplikasi toko ada nggak?",
        "Help, aku nggak ngerti cara pakai aplikasinya",
        "Buka halaman bantuan aplikasi",
        "Petunjuk pemakaian aplikasi kasir mana?",
        "Ada FAQ buat kasir baru nggak?",
        # akun dan login
        "Login ke aplikasi pakai akun apa?",
        "Kok aku keluar sendiri dari aplikasi, harus login ulang?",
        "Username akun owner bisa diganti nggak?",
        "Akun kasir bisa buka menu apa aja?",
        "Lupa kata sandi akun aplikasi, gimana?",
        "Dasbor analitik di aplikasi isinya apa?",
        # produk dan harga
        "Nulis harga di aplikasi boleh pakai titik nggak?",
        "Harga produk boleh pakai koma atau desimal?",
        "Produk yang dinonaktifkan masih bisa diaktifin lagi?",
        "Mending produk dihapus atau dinonaktifkan aja?",
        "Produk hilang dari kasir padahal belum dihapus, kenapa?",
        "Langkah ubah harga di halaman produk gimana?",
        # riwayat dan pembatalan harga di aplikasi
        "Perubahan harga yang lama bisa dibatalin nggak?",
        "Kenapa cuma perubahan terakhir yang bisa di-undo?",
        "Tombol batalkan di riwayat harga kok nggak bisa diklik?",
        "Muncul tulisan sudah dibatalkan di riwayat harga, maksudnya apa?",
        # impor CSV
        "Impor produk dari CSV, SKU yang sama bakal ditimpa?",
        "Header CSV impor produk harus apa aja?",
        "File xlsx bisa langsung diimpor?",
        "Contoh file CSV buat impor ada nggak?",
        # kasir
        "Cara input penjualan di halaman kasir gimana?",
        "Pas buka kasir pakai akun owner kok disuruh pilih cabang?",
        "Di kasir muncul peringatan stok kurang, maksudnya apa?",
        "Harga di kasir masih harga lama, gimana biar update?",
        "Struk transaksi bisa dicetak dari aplikasi?",
        # mode offline
        "Pas sinyal hilang kasir masih jalan nggak?",
        "Transaksi berstatus menunggu kirim itu kenapa?",
        "Tombol buang di transaksi offline buat apa?",
        "Kalau lagi offline, fitur apa yang nggak bisa dipakai?",
        "Data penjualan waktu internet putus nanti terkirim otomatis?",
        # riwayat transaksi
        "Menu riwayat transaksi ada di mana?",
        "Transaksi yang salah input bisa dibatalin lewat aplikasi?",
        "Kok transaksi yang udah tersimpan nggak bisa diedit?",
        # katalog dan stok
        "Katalog pelanggan itu buat apa?",
        "Cara atur produk yang tampil di katalog gimana?",
        "Halaman buat lihat stok semua cabang di mana?",
        # asisten AI dan cara bertanya ke bot
        "Contoh pertanyaan yang bisa aku kirim ke asisten apa?",
        "Bot bisa langsung ganti harga atau harus konfirmasi dulu?",
        "Kok asistennya malah balik nanya?",
        "Tulisan sumber di bawah jawaban bot artinya apa?",
        "Jawaban cadangan itu maksudnya apa?",
        "Biar bot ngerti, nulis pertanyaannya gimana?",
        "Bot bisa nyambung sama pertanyaan sebelumnya nggak?",
        "Nama produk harus ditulis lengkap ke bot?",
        "Format perintah ganti harga lewat chat kayak apa?",
        "Kalau mau batalin harga lewat bot, ngetiknya gimana?",
        "Cara nyebut cabang dan tanggal ke bot gimana?",
        "Apa aja yang nggak bisa dikerjain asisten?",
        "Muncul pesan error waktu simpan produk, kenapa?",
    ],
    "di_luar_konteks": [
        "Cara bikin akun Gmail baru gimana?",
        "Lupa password Instagram, cara balikinnya?",
        "Gimana cara download aplikasi TikTok?",
        "Login Facebook gagal terus, kenapa ya?",
        "Cara update WhatsApp ke versi terbaru",
        "Aplikasi ojek online mana yang paling murah?",
        "Cara pakai Canva buat bikin poster",
        "Tutorial edit video di CapCut dong",
        "Cara ganti password wifi rumah",
        "Cara daftar akun e-wallet gimana?",
    ],
}
for _sumber in (TAMBAHAN_POLA, TAMBAHAN_KATEGORI, TAMBAHAN_FAQ):
    for _intent, _tambahan in _sumber.items():
        TEMPLATES[_intent] = TEMPLATES[_intent] + _tambahan

# Singkatan gaya chat (kata baku -> pilihan singkatan)
SINGKATAN = {
    "berapa": ["brp"], "harga": ["hrg"], "yang": ["yg"], "tidak": ["tdk", "gak"],
    "nggak": ["ga", "gak", "ngga"], "sudah": ["udah", "sdh"], "udah": ["udh", "dah"],
    "jadi": ["jd"], "minggu": ["mgg"], "bulan": ["bln"], "hari": ["hr"],
    "kemarin": ["kmrn", "kemaren"], "gimana": ["gmn", "gmana"], "bagaimana": ["gimana", "gmn"],
    "tolong": ["tlg"], "dengan": ["dgn"], "untuk": ["utk"], "sekarang": ["skrg", "skrang"],
    "saja": ["aja"], "banget": ["bgt"], "cabang": ["cab"], "transaksi": ["trx"],
    "kenapa": ["knp", "napa"], "bisa": ["bs"], "lagi": ["lg"], "juga": ["jg"],
    "belum": ["blm"], "kalau": ["kalo", "klo"], "sama": ["sm"], "dari": ["dr"],
    "omzet": ["omset"], "dong": ["donk"],
}

SLOT_RE = re.compile(r"\{(\w+)\}")
TOKEN_RE = re.compile(r"^(\W*)(.*?)(\W*)$")


def terbilang(n: int) -> str:
    """Angka -> kata bahasa Indonesia (0 < n < 1.000.000)."""
    satuan = ["", "satu", "dua", "tiga", "empat", "lima", "enam", "tujuh", "delapan",
              "sembilan", "sepuluh", "sebelas"]

    def ekor(sisa):
        return " " + terbilang(sisa) if sisa else ""

    if n < 12:
        return satuan[n]
    if n < 20:
        return satuan[n - 10] + " belas"
    if n < 100:
        return satuan[n // 10] + " puluh" + ekor(n % 10)
    if n < 200:
        return "seratus" + ekor(n - 100)
    if n < 1000:
        return satuan[n // 100] + " ratus" + ekor(n % 100)
    if n < 2000:
        return "seribu" + ekor(n - 1000)
    return terbilang(n // 1000) + " ribu" + ekor(n % 1000)


def harga_baru(dasar: int, rng: random.Random) -> int:
    langkah = 500 if dasar < 10000 else 1000
    return max(langkah, dasar + langkah * rng.choice([-3, -2, -1, 1, 2, 3]))


def tulis_harga(h: int, rng: random.Random) -> str:
    """Satu angka harga ditulis dengan gaya yang berbeda-beda."""
    titik = f"{h:,}".replace(",", ".")
    bentuk = [str(h), titik, f"Rp{titik}", f"Rp {titik}", f"rp{titik}", terbilang(h)]
    ribu, sisa = divmod(h, 1000)
    if sisa == 0:
        bentuk += [f"{ribu}rb", f"{ribu}rb", f"{ribu} ribu", f"{ribu}k"]
    elif sisa == 500:
        bentuk += [f"{ribu},5rb", f"{ribu}.5rb"]
    return rng.choice(bentuk)


def isi_template(tpl: str, produk_list, rng: random.Random):
    slot = set(SLOT_RE.findall(tpl))
    nilai, ent = {}, {"produk": "", "harga": "", "periode": "", "cabang": ""}
    nama, dasar = rng.choice(produk_list)
    if "produk" in slot:
        nilai["produk"] = ent["produk"] = nama
    if "harga" in slot:
        h = harga_baru(dasar, rng)
        nilai["harga"], ent["harga"] = tulis_harga(h, rng), str(h)
    for nama_slot, kamus in (("periode", PERIODE), ("periode_depan", PERIODE_DEPAN)):
        if nama_slot in slot:
            kunci = rng.choice(list(kamus))
            nilai[nama_slot], ent["periode"] = rng.choice(kamus[kunci]), kunci
    if "cabang" in slot:
        kunci = rng.choice(list(CABANG))
        nilai["cabang"], ent["cabang"] = rng.choice(CABANG[kunci]), kunci
    teks = tpl.format(**nilai)
    # Kata milik nama produk dan harga tidak boleh kena singkatan/typo
    lindung = set(nilai.get("produk", "").lower().split()) | set(nilai.get("harga", "").lower().split())
    return teks[0].upper() + teks[1:], ent, lindung


# ---------- Augmentasi (kata milik nama produk tidak pernah diubah) ----------

def aug_partikel(t, rng, _lindung):
    if rng.random() < 0.5:
        return rng.choice(["bot, ", "halo bot, ", "eh bot, "]) + t[0].lower() + t[1:]
    inti = t.rstrip("?.! ")
    return inti + rng.choice([" dong", " ya", " nih"]) + t[len(inti):]


def aug_singkatan(t, rng, lindung):
    hasil = []
    for tok in t.split(" "):
        depan, inti, belakang = TOKEN_RE.match(tok).groups()
        kunci = inti.lower()
        if kunci in SINGKATAN and kunci not in lindung and rng.random() < 0.7:
            ganti = rng.choice(SINGKATAN[kunci])
            inti = ganti.capitalize() if inti[:1].isupper() else ganti
        hasil.append(depan + inti + belakang)
    return " ".join(hasil)


def aug_huruf_kecil(t, _rng, _lindung):
    return t.lower()


def aug_tanda_baca(t, _rng, _lindung):
    t = re.sub(r"[?!]+", "", t)
    return re.sub(r"(?<!\d)[.,:](?!\d)", "", t).strip()  # titik/koma di dalam angka dibiarkan


def aug_typo(t, rng, lindung):
    tok = t.split(" ")
    calon = [i for i, w in enumerate(tok) if w.isalpha() and len(w) >= 4 and w.lower() not in lindung]
    if not calon:
        return t
    i = rng.choice(calon)
    w, j = tok[i], rng.randrange(1, len(tok[i]) - 1)
    op = rng.choice(["tukar", "hapus", "ganda"])
    if op == "tukar":
        w = w[:j] + w[j + 1] + w[j] + w[j + 2:]
    elif op == "hapus":
        w = w[:j] + w[j + 1:]
    else:
        w = w[:j] + w[j] + w[j:]
    tok[i] = w
    return " ".join(tok)


AUGMENTASI = [  # (fungsi, peluang dipakai) -- urutan penting
    (aug_partikel, 0.35), (aug_singkatan, 0.6), (aug_huruf_kecil, 0.7),
    (aug_tanda_baca, 0.5), (aug_typo, 0.3),
]

# Sinonim yang tidak mengubah intent kalimat (dipakai augmentasi tahap 2, --kali > 1).
# Sengaja tidak memuat kata yang artinya bergantung konteks, misalnya "mau" ("stok mau habis").
SINONIM = {
    "ubah": ["ganti", "update"], "ganti": ["ubah"], "naikin": ["naikkan"], "naikkan": ["naikin"],
    "turunin": ["turunkan"], "turunkan": ["turunin"], "batalin": ["batalkan", "cancel"],
    "balikin": ["kembalikan"], "kembalikan": ["balikin"], "benerin": ["perbaiki"],
    "kenapa": ["mengapa", "kok"], "gimana": ["bagaimana"], "bagaimana": ["gimana"],
    "tolong": ["coba", "mohon"], "cek": ["lihat", "periksa"], "lihat": ["cek"],
    "tunjukin": ["tampilkan"], "kasih": ["beri"], "jelasin": ["jelaskan", "terangkan"],
    "ringkasin": ["rangkum"], "laku": ["laris"], "laris": ["laku"], "rame": ["ramai"],
    "sepi": ["lesu"], "omzet": ["pendapatan", "pemasukan"], "penjualan": ["jualan"],
    "barang": ["produk"], "produk": ["barang"], "stok": ["persediaan"], "habis": ["kosong"],
    "sekarang": ["saat ini"], "nggak": ["tidak", "enggak"], "aja": ["saja"],
    "bikin": ["buat"], "nambah": ["menambah", "tambah"], "hapus": ["delete"],
    "saran": ["masukan"], "prediksi": ["perkiraan", "proyeksi"], "perkiraan": ["prediksi"],
    "untung": ["laba", "keuntungan"], "aplikasi": ["app", "apk"], "panduan": ["tutorial", "petunjuk"],
    "bantuan": ["help"],
}


def aug_sinonim(t, rng, lindung):
    hasil = []
    for tok in t.split(" "):
        depan, inti, belakang = TOKEN_RE.match(tok).groups()
        kunci = inti.lower()
        if kunci in SINONIM and kunci not in lindung and rng.random() < 0.6:
            ganti = rng.choice(SINONIM[kunci])
            inti = ganti.capitalize() if inti[:1].isupper() else ganti
        hasil.append(depan + inti + belakang)
    return " ".join(hasil)


AUGMENTASI_TAHAP2 = [(aug_sinonim, 0.6)] + AUGMENTASI


def augmentasi(t, rng, lindung, daftar=AUGMENTASI):
    for _ in range(5):  # ulangi sampai kalimat benar-benar berubah
        baru = t
        for fungsi, peluang in daftar:
            if rng.random() < peluang:
                baru = fungsi(baru, rng, lindung)
        if normalisasi(baru) != normalisasi(t):
            return baru
    return baru


def normalisasi(t: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", "", t.lower())).strip()


# ---------- Bangun dataset ----------

def bangun(produk_list, target, seed, kali=1):
    rng = random.Random(seed)
    baris, sudah_ada = [], set()
    for intent, daftar in TEMPLATES.items():
        grup = [(f"{intent}-{i + 1:02d}", tpl) for i, tpl in enumerate(daftar)]
        per_grup, jumlah, percobaan = Counter(), 0, 0
        while jumlah < target and percobaan < target * 30:
            for gid, tpl in grup:  # bergiliran supaya tiap grup kebagian rata
                if jumlah >= target:
                    break
                percobaan += 1
                punya_slot = bool(SLOT_RE.search(tpl))
                teks, ent, lindung = isi_template(tpl, produk_list, rng)
                if per_grup[gid] == 0:
                    sumber = "template" if punya_slot else "manual"
                elif punya_slot and rng.random() < 0.4:
                    sumber = "template"  # cukup isi ulang slot dengan nilai lain
                else:
                    sumber = "augmentasi"
                    teks = augmentasi(teks, rng, lindung)
                kunci = normalisasi(teks)
                if kunci in sudah_ada:
                    continue
                sudah_ada.add(kunci)
                baris.append({"text": teks, "intent": intent, **ent, "group_id": gid, "sumber": sumber})
                per_grup[gid] += 1
                jumlah += 1

    # Split per group_id, bertingkat per intent
    grup_test = set()
    for intent in TEMPLATES:
        gids = sorted({b["group_id"] for b in baris if b["intent"] == intent})
        rng.shuffle(gids)
        grup_test.update(gids[:max(1, round(len(gids) * TEST_RATIO))])

    # Tahap 2 (--kali > 1): tambah variasi augmentasi dari pola yang sama. Memakai RNG terpisah
    # supaya baris tahap 1 dan pembagian train/test tetap identik dengan --kali 1.
    if kali > 1:
        rng2 = random.Random(seed + 1)
        tambahan = target * (kali - 1)
        for intent, daftar in TEMPLATES.items():
            grup = [(f"{intent}-{i + 1:02d}", tpl) for i, tpl in enumerate(daftar)]
            jumlah, percobaan = 0, 0
            while jumlah < tambahan and percobaan < tambahan * 30:
                for gid, tpl in grup:
                    if jumlah >= tambahan:
                        break
                    percobaan += 1
                    teks, ent, lindung = isi_template(tpl, produk_list, rng2)
                    teks = augmentasi(teks, rng2, lindung, AUGMENTASI_TAHAP2)
                    kunci = normalisasi(teks)
                    if kunci in sudah_ada:
                        continue
                    sudah_ada.add(kunci)
                    baris.append({"text": teks, "intent": intent, **ent, "group_id": gid, "sumber": "augmentasi"})
                    jumlah += 1
            if jumlah < tambahan:
                print(f"Peringatan: {intent} hanya mendapat {jumlah}/{tambahan} variasi unik tambahan")

    for i, b in enumerate(baris, 1):
        b["id"] = f"INT-{i:04d}"
        b["split"] = "test" if b["group_id"] in grup_test else "train"
    return baris


def periksa(baris):
    """Validasi sebelum diserahkan ke tim AE."""
    for b in baris:
        if b["produk"]:
            assert b["produk"].lower() in b["text"].lower(), f"produk hilang dari teks: {b}"
    split_per_grup = defaultdict(set)
    for b in baris:
        split_per_grup[b["group_id"]].add(b["split"])
    bocor = [g for g, s in split_per_grup.items() if len(s) > 1]
    assert not bocor, f"group_id ada di train dan test: {bocor}"
    assert len({normalisasi(b['text']) for b in baris}) == len(baris), "masih ada duplikat"


def baca_produk(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        hasil = [(r["nama"].strip().lower(), int(re.sub(r"\D", "", r["harga"])))
                 for r in csv.DictReader(f) if r.get("nama") and r.get("harga")]
    if not hasil:
        raise SystemExit(f"Tidak ada baris valid (kolom nama, harga) di {path}")
    return hasil


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--produk", help="CSV daftar produk (kolom: nama, harga)")
    ap.add_argument("--target", type=int, default=130, help="jumlah kalimat per intent")
    ap.add_argument("--kali", type=int, default=2,
                    help="pengali jumlah baris per intent lewat augmentasi tahap 2 (2 = default, 1 = tanpa tahap 2)")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default=str(HERE / "intent_dataset.csv"))
    args = ap.parse_args()

    produk_list = baca_produk(args.produk) if args.produk else PRODUK_CONTOH
    baris = bangun(produk_list, args.target, args.seed, args.kali)
    periksa(baris)

    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=KOLOM)
        w.writeheader()
        w.writerows(baris)

    hitung = Counter((b["intent"], b["split"]) for b in baris)
    grup = defaultdict(set)
    for b in baris:
        grup[(b["intent"], b["split"])].add(b["group_id"])
    print(f"{'intent':<18}{'train':>7}{'test':>6}{'total':>7}   grup train/test")
    for intent in TEMPLATES:
        tr, te = hitung[(intent, "train")], hitung[(intent, "test")]
        print(f"{intent:<18}{tr:>7}{te:>6}{tr + te:>7}   {len(grup[(intent, 'train')])}/{len(grup[(intent, 'test')])}")
    print(f"{'TOTAL':<18}{sum(v for (_, s), v in hitung.items() if s == 'train'):>7}"
          f"{sum(v for (_, s), v in hitung.items() if s == 'test'):>6}{len(baris):>7}")
    print("sumber:", dict(Counter(b["sumber"] for b in baris)))
    print("entitas terisi:", {k: sum(1 for b in baris if b[k]) for k in ("produk", "harga", "periode", "cabang")})
    print(f"Tersimpan: {args.out}")


if __name__ == "__main__":
    main()
