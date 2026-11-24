# Diagnostik v1 pada Label Teks Pilot

Tanggal: 06 November 2026

## Tujuan

Mengukur performa pipeline v1 yang dilatih dengan label rating ketika diuji
pada 300 label yang dibaca dari isi kalimat. Ini diagnostik, bukan model
produksi dan bukan pengganti test set resmi.

## Protokol

- Data latih: 4585 baris dari split latih lama.
- Dikeluarkan: 380 baris yang teksnya sama dengan 300 teks pilot.
- Data uji: 300 ulasan pilot dengan label teks pengguna.
- Test set resmi 1.242 baris tidak dimuat.

## Hasil

| Metrik | Nilai |
| --- | ---: |
| Akurasi | 0.8433 |
| Macro-F1 | 0.5566 |
| Weighted-F1 | 0.8093 |

### Per kelas

| Kelas | Precision | Recall | F1 | Support |
| --- | ---: | ---: | ---: | ---: |
| positif | 0.6049 | 0.9608 | 0.7424 | 51 |
| netral | 0.0000 | 0.0000 | 0.0000 | 28 |
| negatif | 0.9315 | 0.9231 | 0.9273 | 221 |

### Confusion matrix (baris = label teks, kolom = prediksi)

| teks \ prediksi | positif | netral | negatif |
| --- | ---: | ---: | ---: |
| positif | 49 | 0 | 2 |
| netral | 15 | 0 | 13 |
| negatif | 17 | 0 | 204 |

### Pembanding

| Sumber prediksi | Akurasi | Macro-F1 |
| --- | ---: | ---: |
| Pipeline v1 (label rating) | 0.8433 | 0.5566 |
| Proxy rating langsung | 0.4933 | 0.4483 |
| Baseline mayoritas (negatif) | 0.7367 | 0.2828 |

### Per stratum

| Stratum | n | Akurasi | Macro-F1 |
| --- | ---: | ---: | ---: |
| kontradiksi_label | 16 | 0.9375 | 0.5877 |
| negatif_biasa | 57 | 0.9298 | 0.3212 |
| negatif_kontradiktif | 35 | 0.6286 | 0.2667 |
| netral | 100 | 0.8900 | 0.4520 |
| positif_biasa | 57 | 0.8246 | 0.5474 |
| positif_kontradiktif | 35 | 0.7714 | 0.4364 |

## Interpretasi

Pipeline v1 mencapai akurasi 0.8433 dan macro-F1 0.5566 pada label teks.

Namun model **tidak memprediksi netral satu kali pun** (F1 netral 0.0000). Akurasi tinggi sebagian besar karena 221 dari 300 ulasan berlabel negatif dan model memprediksi negatif 219 kali.

Model masih lebih baik daripada proxy rating langsung (macro-F1 0.4483) dan baseline mayoritas (macro-F1 0.2828), jadi ia belajar sesuatu dari teks. Tetapi kelas netral hilang sepenuhnya.

Ini konsisten dengan skor uji resmi v1: F1 netral 0,0000. Artinya kegagalan netral bukan hanya masalah model, tetapi juga masalah label latih yang hampir tidak pernah memberi contoh netral yang jelas.

## Keterbatasan

- Sampel pilot sengaja diperkaya kasus kontradiktif dan rating 3, sehingga
  angka ini bukan estimasi populasi.
- Hanya 300 ulasan dan 28 netral; interval kepercayaan lebar.
- Test set resmi tidak dipakai; hasil ini tidak menggantikan skor uji v1.
- Eksklusi duplikat hanya berdasarkan teks yang dinormalisasi; near-duplicate
  masih mungkin ada.

## Kesimpulan

Diagnostik ini menunjukkan bahwa model berbasis label rating belum mampu
mengenali netral ketika diuji pada label teks, meskipun performa
positif/negatif cukup baik. Untuk memperbaiki kelas netral, diperlukan
label teks yang cukup banyak dan seimbang, bukan sekadar pergantian
algoritma.

Model v1 dan test set resmi tidak diubah.
