# Hasil training model intent

Dibuat otomatis oleh `training/train_intent.py` pada 2026-12-07T18:27:18+07:00. scikit-learn 1.9.1. **Data sintetis**, jadi performa pada owner sungguhan kemungkinan lebih rendah.

Data: 1240 kalimat train, 320 kalimat test, 60 kalimat challenge set.

## Perbandingan model

| Model | Akurasi test | Macro-F1 test | Akurasi challenge | Waktu per pesan | Ada probabilitas? |
|---|---:|---:|---:|---:|---|
| TF-IDF + Logistic Regression | 82,8% | 0,824 | 91,7% | 1.7 ms | Ya |
| TF-IDF + Linear SVM | 82,5% | 0,821 | 90,0% | 1.6 ms | Tidak |

## Tuning hyperparameter (model LR)

Cross-validation 5-fold per pola kalimat pada data train. Parameter terbaik: `{'fitur__huruf__ngram_range': (2, 4), 'klasifikasi__C': 10.0}`, macro-F1 CV 0,814.

| | Akurasi test | Macro-F1 test |
|---|---:|---:|
| Sebelum tuning (C=1, huruf 2-5) | 81,6% | 0,810 |
| Sesudah tuning | 82,8% | 0,824 |

## F1 per intent (TF-IDF + Logistic Regression, data test)

| Intent | Precision | Recall | F1 | Jumlah |
|---|---:|---:|---:|---:|
| tanya_produk | 0,817 | 0,891 | 0,852 | 55 |
| ubah_harga | 0,891 | 0,891 | 0,891 | 55 |
| cek_penjualan | 0,869 | 0,964 | 0,914 | 55 |
| analisis_bisnis | 0,764 | 0,737 | 0,750 | 57 |
| tanya_panduan | 0,840 | 0,913 | 0,875 | 46 |
| di_luar_konteks | 0,769 | 0,577 | 0,659 | 52 |

## Confusion matrix (data test)

Baris = label asli, kolom = tebakan model.

| asli \ tebakan | tanya_produk | ubah_harga | cek_penjualan | analisis_bisnis | tanya_panduan | di_luar_konteks |
|---|---:|---:|---:|---:|---:|---:|
| tanya_produk | 49 | 0 | 0 | 0 | 6 | 0 |
| ubah_harga | 3 | 49 | 0 | 3 | 0 | 0 |
| cek_penjualan | 0 | 1 | 53 | 1 | 0 | 0 |
| analisis_bisnis | 6 | 0 | 4 | 42 | 0 | 5 |
| tanya_panduan | 0 | 0 | 0 | 0 | 42 | 4 |
| di_luar_konteks | 2 | 5 | 4 | 9 | 2 | 30 |

## Ambang confidence (model LR, data test)

| Ambang | Pesan langsung dijawab | Ketepatan pesan yang dijawab |
|---:|---:|---:|
| 0,4 | 93,4% | 85,3% |
| 0,5 | 80,9% | 88,8% |
| 0,6 | 63,4% | 91,6% |
| 0,7 | 52,2% | 94,6% |

## Kalimat challenge set yang salah ditebak

| Kalimat | Label | Tebakan | Jenis |
|---|---|---|---|
| Td pagi sampe siang ada berapa struk yang keluar? | cek_penjualan | tanya_produk | bahasa_gaul |
| omzet hari ini lebih gede atau lebih kecil dari kemarin? | cek_penjualan | analisis_bisnis | pasangan_sulit |
| Perkiraan omzet akhir bulan nanti bisa tembus 10 juta ga? | analisis_bisnis | cek_penjualan | pasangan_sulit |
| Is it worth it kalau aku jual paket sembako hemat? | analisis_bisnis | tanya_panduan | bahasa_gaul |
| cara buka toko di Shopee gimana sih? | di_luar_konteks | tanya_panduan | pasangan_sulit |

## Model yang disimpan

`model/intent_model.joblib` (0.5 MB), dilatih ulang dengan seluruh data (1560 kalimat) setelah evaluasi selesai.
