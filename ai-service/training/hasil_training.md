# Hasil training model intent

Dibuat otomatis oleh `training/train_intent.py` pada 2026-12-13T14:24:48+07:00. scikit-learn 1.9.1. **Data sintetis**, jadi performa pada owner sungguhan kemungkinan lebih rendah.

Data: 1242 kalimat train, 318 kalimat test, 60 kalimat challenge set.

## Perbandingan model

| Model | Akurasi test | Macro-F1 test | Akurasi challenge | Waktu per pesan | Ada probabilitas? |
|---|---:|---:|---:|---:|---|
| TF-IDF + Logistic Regression | 86,2% | 0,859 | 91,7% | 2.7 ms | Ya |
| TF-IDF + Linear SVM | 84,9% | 0,844 | 88,3% | 3.0 ms | Tidak |

## Tuning hyperparameter (model LR)

Cross-validation 5-fold per pola kalimat pada data train. Parameter terbaik: `{'fitur__huruf__ngram_range': (2, 4), 'klasifikasi__C': 10.0}`, macro-F1 CV 0,782.

| | Akurasi test | Macro-F1 test |
|---|---:|---:|
| Sebelum tuning (C=1, huruf 2-5) | 85,5% | 0,852 |
| Sesudah tuning | 86,2% | 0,859 |

## F1 per intent (TF-IDF + Logistic Regression, data test)

| Intent | Precision | Recall | F1 | Jumlah |
|---|---:|---:|---:|---:|
| tanya_produk | 0,879 | 0,944 | 0,911 | 54 |
| ubah_harga | 0,794 | 0,893 | 0,840 | 56 |
| cek_penjualan | 0,840 | 0,778 | 0,808 | 54 |
| analisis_bisnis | 0,848 | 0,830 | 0,839 | 47 |
| tanya_panduan | 0,887 | 0,965 | 0,924 | 57 |
| di_luar_konteks | 0,949 | 0,740 | 0,831 | 50 |

## Confusion matrix (data test)

Baris = label asli, kolom = tebakan model.

| asli \ tebakan | tanya_produk | ubah_harga | cek_penjualan | analisis_bisnis | tanya_panduan | di_luar_konteks |
|---|---:|---:|---:|---:|---:|---:|
| tanya_produk | 51 | 1 | 1 | 0 | 1 | 0 |
| ubah_harga | 3 | 50 | 0 | 3 | 0 | 0 |
| cek_penjualan | 1 | 11 | 42 | 0 | 0 | 0 |
| analisis_bisnis | 0 | 0 | 7 | 39 | 0 | 1 |
| tanya_panduan | 0 | 1 | 0 | 0 | 55 | 1 |
| di_luar_konteks | 3 | 0 | 0 | 4 | 6 | 37 |

## Ambang confidence (model LR, data test)

| Ambang | Pesan langsung dijawab | Ketepatan pesan yang dijawab |
|---:|---:|---:|
| 0,4 | 97,8% | 86,8% |
| 0,5 | 88,1% | 89,3% |
| 0,6 | 76,1% | 90,1% |
| 0,7 | 65,4% | 91,8% |

## Kalimat challenge set yang salah ditebak

| Kalimat | Label | Tebakan | Jenis |
|---|---|---|---|
| Td pagi sampe siang ada berapa struk yang keluar? | cek_penjualan | tanya_produk | bahasa_gaul |
| omzet hari ini lebih gede atau lebih kecil dari kemarin? | cek_penjualan | analisis_bisnis | pasangan_sulit |
| omzet bulan ini anjlok dibanding bulan lalu, terus aku harus ngapain biar naik lagi? | analisis_bisnis | cek_penjualan | panjang |
| Is it worth it kalau aku jual paket sembako hemat? | analisis_bisnis | tanya_panduan | bahasa_gaul |
| cara buka toko di Shopee gimana sih? | di_luar_konteks | tanya_panduan | pasangan_sulit |

## Model yang disimpan

`model/intent_model.joblib` (0.5 MB), dilatih ulang dengan seluruh data (1560 kalimat) setelah evaluasi selesai.
