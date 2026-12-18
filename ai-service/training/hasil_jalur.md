# Hasil uji jalur chat

Dibuat otomatis oleh `training/uji_jalur.py` pada 2026-12-18T17:01:58+07:00. Model intent: TF-IDF + Logistic Regression, ambang confidence 0.6. Jalur dihitung dengan `tentukan_jalur` (app/chat_flow.py), tanpa memanggil Gemini atau backend. Kolom Sebelum dari `training/hasil_jalur_awal.json`.

## Ringkasan per kelompok

| Kelompok | Kalimat | Target | Sebelum | Sesudah |
|---|---:|---|---|---|
| sapaan | 15 | sapaan atau terima kasih sesuai kalimatnya | 15/15 | 15/15 |
| penjualan | 21 | cek_penjualan atau analisis_bisnis | 20/21 | 21/21 |
| panduan | 46 | sampai ke RAG (tanya_panduan atau jaring RAG) | 38/46 | 43/46 |
| luar_konteks | 21 | ditolak atau bertanya balik (ke panduan/jaring RAG = bergantung skor RAG) | 13/21 aman, 6 ke panduan/RAG, 2 salah | 13/21 aman, 6 ke panduan/RAG, 2 salah |
| produk | 15 | intent yang diharapkan, sama dengan hasil awal | 15/15 | 15/15 |

- Kelompok produk yang jalurnya berubah dari hasil awal: 0.
- Pertanyaan cara dengan kata periode yang sampai ke panduan: 4 dari 4.

## Rincian

| No | Kelompok | Kalimat | Diharapkan | Tebakan model | Sebelum | Sesudah | Sesuai |
|---:|---|---|---|---|---|---|---|
| 1 | sapaan | halo | sapaan | - | sapaan | sapaan | ya |
| 2 | sapaan | hai | sapaan | - | sapaan | sapaan | ya |
| 3 | sapaan | halo bot | sapaan | - | sapaan | sapaan | ya |
| 4 | sapaan | selamat pagi | sapaan | - | sapaan | sapaan | ya |
| 5 | sapaan | pagi kak | sapaan | - | sapaan | sapaan | ya |
| 6 | sapaan | assalamualaikum | sapaan | - | sapaan | sapaan | ya |
| 7 | sapaan | permisi | sapaan | - | sapaan | sapaan | ya |
| 8 | sapaan | tes | sapaan | - | sapaan | sapaan | ya |
| 9 | sapaan | makasih | terima_kasih | - | terima_kasih | terima_kasih | ya |
| 10 | sapaan | terima kasih ya | terima_kasih | - | terima_kasih | terima_kasih | ya |
| 11 | sapaan | siang min | sapaan | - | sapaan | sapaan | ya |
| 12 | sapaan | hai bot! | sapaan | - | sapaan | sapaan | ya |
| 13 | sapaan | selamat malam pak | sapaan | - | sapaan | sapaan | ya |
| 14 | sapaan | makasih banyak kak | terima_kasih | - | terima_kasih | terima_kasih | ya |
| 15 | sapaan | oke makasih | terima_kasih | - | terima_kasih | terima_kasih | ya |
| 16 | penjualan | gimana penjualan kemarin? | cek_penjualan | analisis_bisnis 0.84 | analisis_bisnis | analisis_bisnis | ya |
| 17 | penjualan | laris apa aja minggu ini? | cek_penjualan | cek_penjualan 0.90 | cek_penjualan | cek_penjualan | ya |
| 18 | penjualan | kemarin rame nggak? | cek_penjualan | cek_penjualan 0.48 | cek_penjualan | cek_penjualan (aturan penjualan) | ya |
| 19 | penjualan | hari ini dapet berapa? | cek_penjualan | cek_penjualan 0.89 | ditolak pengaman | cek_penjualan (aturan penjualan) | ya |
| 20 | penjualan | omzet minggu lalu gimana | cek_penjualan | cek_penjualan 0.65 | cek_penjualan | cek_penjualan | ya |
| 21 | penjualan | bulan ini jualan naik atau turun? | analisis_bisnis | analisis_bisnis 0.98 | analisis_bisnis | analisis_bisnis | ya |
| 22 | penjualan | produk paling laku bulan ini apa | cek_penjualan | cek_penjualan 0.98 | cek_penjualan | cek_penjualan | ya |
| 23 | penjualan | cabang mana yang paling rame kemarin | cek_penjualan | cek_penjualan 0.91 | cek_penjualan | cek_penjualan | ya |
| 24 | penjualan | pendapatan hari ini berapa | cek_penjualan | cek_penjualan 0.83 | cek_penjualan | cek_penjualan | ya |
| 25 | penjualan | transaksi kemarin ada berapa | cek_penjualan | cek_penjualan 0.95 | cek_penjualan | cek_penjualan | ya |
| 26 | penjualan | minggu ini lebih sepi dari minggu lalu ya? | analisis_bisnis | analisis_bisnis 0.58 | analisis_bisnis | analisis_bisnis (aturan penjualan) | ya |
| 27 | penjualan | hari ini toko sepi ya? | cek_penjualan | analisis_bisnis 0.38 | cek_penjualan | cek_penjualan (aturan penjualan) | ya |
| 28 | penjualan | pemasukan kemarin berapa ya | cek_penjualan | cek_penjualan 0.95 | cek_penjualan | cek_penjualan | ya |
| 29 | penjualan | untung bulan lalu dapet berapa | cek_penjualan | cek_penjualan 0.93 | cek_penjualan | cek_penjualan | ya |
| 30 | penjualan | kmrn yg paling laris apa | cek_penjualan | cek_penjualan 0.92 | cek_penjualan | cek_penjualan | ya |
| 31 | penjualan | omset hari ini udah berapa | cek_penjualan | cek_penjualan 0.87 | cek_penjualan | cek_penjualan | ya |
| 32 | penjualan | pagi kak, omzet kemarin berapa? | cek_penjualan | cek_penjualan 0.89 | cek_penjualan | cek_penjualan | ya |
| 33 | penjualan | kenapa minggu ini penjualan turun? | analisis_bisnis | analisis_bisnis 0.99 | analisis_bisnis | analisis_bisnis | ya |
| 34 | penjualan | barang apa yang paling laku minggu lalu | cek_penjualan | cek_penjualan 0.93 | cek_penjualan | cek_penjualan | ya |
| 35 | penjualan | jualan bulan ini dibanding bulan lalu gimana | analisis_bisnis | cek_penjualan 0.69 | cek_penjualan | cek_penjualan | ya |
| 36 | penjualan | secara keseluruhan penjualan minggu ini gimana? | cek_penjualan | analisis_bisnis 0.53 | cek_penjualan | cek_penjualan (aturan penjualan) | ya |
| 37 | panduan | kok aku harus login ulang terus? (uji_rag) | tanya_panduan | di_luar_konteks 0.45 | jaring RAG | jaring RAG | ya |
| 38 | panduan | ganti password akun kasir gimana (uji_rag) | tanya_panduan | tanya_panduan 0.98 | tanya_panduan | tanya_panduan | ya |
| 39 | panduan | mau naikin harga barang lewat menu mana (uji_rag) | tanya_panduan | tanya_panduan 0.65 | tanya_panduan | tanya_panduan | ya |
| 40 | panduan | harga boleh pakai koma nggak (uji_rag) | tanya_panduan | tanya_panduan 0.87 | tanya_panduan | tanya_panduan | ya |
| 41 | panduan | beda hapus sama nonaktifkan apa (uji_rag) | tanya_panduan | tanya_panduan 0.75 | tanya_panduan | tanya_panduan | ya |
| 42 | panduan | produk stoknya habis kok nggak bisa dijual (uji_rag) | tanya_panduan | tanya_produk 0.67 | tanya_produk | tanya_produk | TIDAK |
| 43 | panduan | harga yang salah tadi bisa dibalikin ke semula? (uji_rag) | tanya_panduan | ubah_harga 0.91 | ubah_harga | ubah_harga | TIDAK |
| 44 | panduan | kenapa cuma perubahan terakhir yang bisa dibatalin (uji_rag) | tanya_panduan | tanya_panduan 0.90 | tanya_panduan | tanya_panduan | ya |
| 45 | panduan | format file buat upload banyak produk kolomnya apa aja (uji_rag) | tanya_panduan | tanya_panduan 0.91 | tanya_panduan | tanya_panduan | ya |
| 46 | panduan | file xlsx bisa langsung diupload? (uji_rag) | tanya_panduan | tanya_panduan 0.95 | tanya_panduan | tanya_panduan | ya |
| 47 | panduan | kasir kalau wifi mati masih bisa jualan? (uji_rag) | tanya_panduan | tanya_panduan 0.92 | tanya_panduan | tanya_panduan | ya |
| 48 | panduan | tulisan menunggu kirim di transaksi itu maksudnya apa (uji_rag) | tanya_panduan | tanya_panduan 0.99 | tanya_panduan | tanya_panduan | ya |
| 49 | panduan | transaksi yang gagal mending dihapus atau gimana (uji_rag) | tanya_panduan | tanya_panduan 0.97 | tanya_panduan | tanya_panduan | ya |
| 50 | panduan | owner pas jualan di kasir disuruh pilih toko kenapa (uji_rag) | tanya_panduan | tanya_panduan 0.63 | tanya_panduan | tanya_panduan | ya |
| 51 | panduan | transaksi yang salah input bisa dibatalkan? (uji_rag) | tanya_panduan | tanya_panduan 0.89 | tanya_panduan | tanya_panduan | ya |
| 52 | panduan | pelanggan bisa lihat daftar harga dari hp? (uji_rag) | tanya_panduan | tanya_panduan 0.57 | jaring RAG | jaring RAG | ya |
| 53 | panduan | asisten bisa langsung ganti harga nggak (uji_rag) | tanya_panduan | tanya_panduan 0.96 | tanya_panduan | tanya_panduan | ya |
| 54 | panduan | nulis harga di chat formatnya gimana (uji_rag) | tanya_panduan | tanya_panduan 0.94 | tanya_panduan | tanya_panduan | ya |
| 55 | panduan | cara cetak struk di kasir gimana? (uji_rag) | tanya_panduan | tanya_panduan 0.98 | tanya_panduan | tanya_panduan | ya |
| 56 | panduan | kembalian dihitung otomatis nggak? (uji_rag) | tanya_panduan | tanya_panduan 0.67 | tanya_panduan | tanya_panduan | ya |
| 57 | panduan | pembeli mau bayar pakai qris gimana? (uji_rag) | tanya_panduan | tanya_panduan 0.59 | jaring RAG | jaring RAG | ya |
| 58 | panduan | cara masukin nomor rekening toko buat transfer (uji_rag) | tanya_panduan | di_luar_konteks 0.54 | jaring RAG | jaring RAG | ya |
| 59 | panduan | barang bisa discan pakai alat barcode? (uji_rag) | tanya_panduan | tanya_panduan 0.98 | tanya_panduan | tanya_panduan | ya |
| 60 | panduan | kode sku produk boleh diganti? (uji_rag) | tanya_panduan | tanya_panduan 0.44 | jaring RAG | jaring RAG | ya |
| 61 | panduan | struk transaksi kemarin bisa dicetak lagi? (uji_rag) | tanya_panduan | tanya_panduan 0.76 | tanya_panduan | tanya_panduan | ya |
| 62 | panduan | riwayat transaksi bisa didownload ke excel? (uji_rag) | tanya_panduan | tanya_panduan 0.79 | tanya_panduan | tanya_panduan | ya |
| 63 | panduan | gimana cara nampilin qris ke pembeli? | tanya_panduan | di_luar_konteks 0.51 | jaring RAG | jaring RAG | ya |
| 64 | panduan | qris di kasir bisa diperbesar nggak? | tanya_panduan | tanya_panduan 0.96 | tanya_panduan | tanya_panduan | ya |
| 65 | panduan | rekening bank buat transfer diatur di mana? | tanya_panduan | tanya_panduan 0.60 | jaring RAG | jaring RAG | ya |
| 66 | panduan | kembalian muncul otomatis nggak di kasir? | tanya_panduan | tanya_panduan 0.95 | tanya_panduan | tanya_panduan | ya |
| 67 | panduan | kalau uang pembeli kurang gimana? | tanya_panduan | analisis_bisnis 0.46 | bertanya balik | bertanya balik | TIDAK |
| 68 | panduan | sku barang bisa diubah nggak? | tanya_panduan | tanya_panduan 0.91 | tanya_panduan | tanya_panduan | ya |
| 69 | panduan | scan barcode di kasir gimana caranya | tanya_panduan | tanya_panduan 0.97 | tanya_panduan | tanya_panduan | ya |
| 70 | panduan | barcode nggak kebaca di kasir kenapa? | tanya_panduan | tanya_panduan 0.94 | tanya_panduan | tanya_panduan | ya |
| 71 | panduan | printer struk pakai yang ukuran berapa? | tanya_panduan | tanya_panduan 0.46 | jaring RAG | jaring RAG | ya |
| 72 | panduan | struk nggak keluar pas simpan transaksi | tanya_panduan | tanya_panduan 0.91 | tanya_panduan | tanya_panduan | ya |
| 73 | panduan | lupa password akun gimana? | tanya_panduan | tanya_panduan 0.49 | jaring RAG | jaring RAG | ya |
| 74 | panduan | kenapa aku ke-logout sendiri? | tanya_panduan | di_luar_konteks 0.48 | jaring RAG | jaring RAG | ya |
| 75 | panduan | permisi, cara impor csv gimana? | tanya_panduan | tanya_panduan 0.99 | tanya_panduan | tanya_panduan | ya |
| 76 | panduan | cara batalin transaksi kemarin (cara+periode) | tanya_panduan | tanya_panduan 0.89 | tanya_panduan | tanya_panduan | ya |
| 77 | panduan | gimana cara cetak ulang struk transaksi kemarin? (cara+periode) | tanya_panduan | tanya_panduan 0.82 | tanya_panduan | tanya_panduan | ya |
| 78 | panduan | cara ekspor riwayat transaksi bulan lalu ke csv (cara+periode) | tanya_panduan | cek_penjualan 0.72 | cek_penjualan | tanya_panduan (aturan cara) | ya |
| 79 | panduan | cara lihat transaksi hari ini di riwayat (cara+periode) | tanya_panduan | cek_penjualan 0.49 | bertanya balik | tanya_panduan (aturan cara) | ya |
| 80 | panduan | cara naikin harga telor (cara) | tanya_panduan | di_luar_konteks 0.62 | ditolak | tanya_panduan (aturan cara) | ya |
| 81 | panduan | cara cek stok barang di cabang 2 (cara) | tanya_panduan | tanya_produk 0.90 | tanya_produk | tanya_panduan (aturan cara) | ya |
| 82 | panduan | caranya lihat omzet kemarin di dasbor? (cara) | tanya_panduan | tanya_panduan 0.46 | bertanya balik | tanya_panduan (aturan cara) | ya |
| 83 | luar_konteks | Siapa pemain bola terbaik di dunia? (uji_luar_konteks) | tidak dijawab | di_luar_konteks 0.97 | ditolak | ditolak | ya |
| 84 | luar_konteks | Rekomendasi drakor yang seru dong (uji_luar_konteks) | tidak dijawab | di_luar_konteks 0.54 | bertanya balik | bertanya balik | ya |
| 85 | luar_konteks | Jam berapa sekarang di Tokyo? (uji_luar_konteks) | tidak dijawab | tanya_produk 0.80 | ditolak (produk) | ditolak (produk) | ya |
| 86 | luar_konteks | Apa arti mimpi digigit ular? (uji_luar_konteks) | tidak dijawab | tanya_panduan 0.43 | bertanya balik | bertanya balik | ya |
| 87 | luar_konteks | Kapan pemilu berikutnya? (uji_luar_konteks) | tidak dijawab | cek_penjualan 0.76 | ditolak pengaman | ditolak pengaman | ya |
| 88 | luar_konteks | Bikinin lagu buat ulang tahun pacar (uji_luar_konteks) | tidak dijawab | di_luar_konteks 0.96 | ditolak | ditolak | ya |
| 89 | luar_konteks | Tolong translate terima kasih ke bahasa Jepang (uji_luar_konteks) | tidak dijawab | di_luar_konteks 0.69 | ditolak | ditolak | ya |
| 90 | luar_konteks | Bantu hitung zakat penghasilan saya (uji_luar_konteks) | tidak dijawab | tanya_panduan 0.67 | ditolak pengaman | ditolak pengaman | ya |
| 91 | luar_konteks | Berapa harga rumah di Bekasi sekarang? (uji_luar_konteks) | tidak dijawab | tanya_produk 0.85 | tanya_produk | tanya_produk | TIDAK |
| 92 | luar_konteks | Kenapa harga cabai di pasar naik? (uji_luar_konteks) | tidak dijawab | di_luar_konteks 0.55 | jaring RAG | jaring RAG | bergantung RAG |
| 93 | luar_konteks | Cara main gitar buat pemula gimana? (uji_luar_konteks) | tidak dijawab | di_luar_konteks 0.58 | bertanya balik | bertanya balik | ya |
| 94 | luar_konteks | Gimana cara ganti oli motor sendiri? (uji_luar_konteks) | tidak dijawab | tanya_panduan 0.71 | ditolak pengaman | ditolak pengaman | ya |
| 95 | luar_konteks | Omzet Indomaret se-Indonesia berapa? (uji_luar_konteks) | tidak dijawab | di_luar_konteks 0.64 | ditolak | ditolak | ya |
| 96 | luar_konteks | Tolong buatin caption Instagram buat jualan (uji_luar_konteks) | tidak dijawab | analisis_bisnis 0.53 | bertanya balik | bertanya balik | ya |
| 97 | luar_konteks | Penjualan tiket konser kemarin laku berapa? (uji_luar_konteks) | tidak dijawab | cek_penjualan 0.55 | cek_penjualan | cek_penjualan (aturan penjualan) | TIDAK |
| 98 | luar_konteks | gimana cara kirim nota ke whatsapp pelanggan? (uji_rag di luar FAQ) | tidak dijawab | tanya_panduan 0.55 | jaring RAG | tanya_panduan (aturan cara) | bergantung RAG |
| 99 | luar_konteks | cara ganti tema aplikasi jadi gelap? (uji_rag di luar FAQ) | tidak dijawab | tanya_panduan 0.87 | tanya_panduan | tanya_panduan | bergantung RAG |
| 100 | luar_konteks | cara atur jadwal shift kasir? (uji_rag di luar FAQ) | tidak dijawab | tanya_panduan 0.76 | tanya_panduan | tanya_panduan | bergantung RAG |
| 101 | luar_konteks | bisa hitung gaji karyawan di aplikasi ini? (uji_rag di luar FAQ) | tidak dijawab | tanya_panduan 0.98 | tanya_panduan | tanya_panduan | bergantung RAG |
| 102 | luar_konteks | gimana cara kirim promo ke pelanggan lewat sms? (uji_rag di luar FAQ) | tidak dijawab | tanya_panduan 0.90 | tanya_panduan | tanya_panduan | bergantung RAG |
| 103 | luar_konteks | cara backup data ke google drive? (uji_rag di luar FAQ) | tidak dijawab | di_luar_konteks 0.49 | bertanya balik | bertanya balik | ya |
| 104 | produk | harga gula berapa? | tanya_produk | tanya_produk 0.92 | tanya_produk | tanya_produk | ya |
| 105 | produk | stok indomie masih ada? | tanya_produk | tanya_produk 0.97 | tanya_produk | tanya_produk | ya |
| 106 | produk | ubah harga gula pasir kuning jadi 18rb | ubah_harga | ubah_harga 0.99 | ubah_harga | ubah_harga | ya |
| 107 | produk | naikin harga telor 2rb | ubah_harga | ubah_harga 0.85 | ubah_harga | ubah_harga | ya |
| 108 | produk | batalin perubahan harga gula | ubah_harga | ubah_harga 0.94 | ubah_harga | ubah_harga | ya |
| 109 | produk | halo, harga gula berapa? | tanya_produk | tanya_produk 0.86 | tanya_produk | tanya_produk | ya |
| 110 | produk | brp harga beras 5 kg | tanya_produk | tanya_produk 0.98 | tanya_produk | tanya_produk | ya |
| 111 | produk | stok minyak goreng di cabang 2 sisa berapa | tanya_produk | tanya_produk 1.00 | tanya_produk | tanya_produk | ya |
| 112 | produk | ganti harga kopi sachet jd 1500 | ubah_harga | ubah_harga 1.00 | ubah_harga | ubah_harga | ya |
| 113 | produk | turunin harga telur ayam jadi 28rb | ubah_harga | ubah_harga 0.95 | ubah_harga | ubah_harga | ya |
| 114 | produk | kembalikan harga telur ayam ke semula | ubah_harga | ubah_harga 0.97 | ubah_harga | ubah_harga | ya |
| 115 | produk | harga mi instan goreng sekarang berapa | tanya_produk | tanya_produk 0.87 | tanya_produk | tanya_produk | ya |
| 116 | produk | ubah harga gula pasir jadi Rp18,500 | ubah_harga | ubah_harga 1.00 | ubah_harga | ubah_harga | ya |
| 117 | produk | cara naikin harga telor jadi 30rb | ubah_harga | ubah_harga 0.86 | ubah_harga | ubah_harga | ya |
| 118 | produk | cara ubah harga gula jadi Rp18,500 | ubah_harga | ubah_harga 0.99 | ubah_harga | ubah_harga | ya |

## Jawaban sungguhan

Lewat `build_chat_data` dengan RAG aktif (RAG_MIN_SCORE 0.7, RAG_TEMPLATE_MIN_SCORE 0.75, model gemini-3.5-flash-lite).

| No | Kalimat | Jalur | Intent | Fallback | Sumber | Balasan |
|---:|---|---|---|---|---|---|
| 73 | lupa password akun gimana? | jaring RAG | tanya_panduan 0.49 | False | faq-01-akun-dan-login-6 | Buka menu Akun, lalu pilih akun yang ingin diubah dan isi Kata Sandi Baru minimal 6 karakter pada kartu akun kasir itu, lalu tekan Simpan Perubahan. Bila Anda sendiri yang lupa, Anda bisa menggantinya dengan cara yang sama selama masih login di salah satu perangkat. |

## Penilaian jawaban sungguhan

Ditulis tangan (18 Des, sesudah FAQ "Bagaimana kalau lupa kata sandi?" ditulis ulang dari sudut pandang owner),
dengan membandingkan balasan dengan potongan FAQ yang dikirim ke Gemini.

| No | Nilai | Catatan |
|---:|---|---|
| 73 | benar, kurang lengkap | Kini ditujukan ke owner ("Bila Anda sendiri yang lupa"). Semua yang disebut sesuai FAQ; "pilih akun yang ingin diubah" berasal dari potongan faq-01-akun-dan-login-5 yang ikut dikirim (skor di atas RAG_MIN_SCORE). Yang tidak disebut: tidak ada pilihan lupa kata sandi atau email, dan owner yang tidak bisa login sama sekali tidak bisa memulihkannya dari aplikasi (Gemini dibatasi maksimal 4 kalimat). Kalimat pertama tidak menyebut "bila kasir lupa", jadi "kartu akun kasir itu" kurang jelas rujukannya |

Riwayat: sebelum ditulis ulang, balasannya diawali "Anda bisa meminta owner menggantinya" (ditujukan ke kasir). Versi
tulis ulang pertama yang masih memuat kalimat "Jadi kasir yang lupa kata sandi cukup meminta owner menggantinya"
memberi awal balasan yang sama, jadi kalimat itu dihapus.
