# Diagnostik Random Forest

Tanggal: 08 November 2026

## Protokol

- Hanya split latih; test set resmi 1.242 baris **tidak dimuat**.
- 5-fold StratifiedGroupKFold, grup = teks ternormalisasi.
- Angka di bawah adalah CV, bukan skor test set resmi.

## Skenario `rating`

Label rating asli, seluruh split latih, tanpa eksklusi pilot. (4965 baris)

| Model | Macro-F1 (mean ± std) | F1 netral (mean) | Prediksi netral | Waktu |
| --- | ---: | ---: | ---: | ---: |
| linear_svc | 0.5896 ± 0.0100 | 0.1256 | 275 | 5.0s |
| logreg_word | 0.5995 ± 0.0075 | 0.1974 | 648 | 6.3s |
| random_forest_word | 0.5504 ± 0.0193 | 0.0268 | 43 | 31.4s |

## Skenario `strict_neutral`

Label netral final hasil review; teks pilot dikeluarkan dari latih. (4585 baris)

| Model | Macro-F1 (mean ± std) | F1 netral (mean) | Prediksi netral | Waktu |
| --- | ---: | ---: | ---: | ---: |
| linear_svc | 0.5998 ± 0.0482 | 0.0667 | 13 | 5.4s |
| logreg_word | 0.5981 ± 0.0426 | 0.0571 | 18 | 4.8s |
| random_forest_word | 0.5684 ± 0.0072 | 0.0000 | 1 | 21.8s |

Uji pada 300 label teks pilot (diagnostik):

| Model | Akurasi | Macro-F1 | F1 netral | Netral benar |
| --- | ---: | ---: | ---: | ---: |
| linear_svc | 0.8600 | 0.5745 | 0.0000 | 0 / 28 |
| logreg_word | 0.8333 | 0.5486 | 0.0000 | 0 / 28 |
| random_forest_word | 0.8333 | 0.5508 | 0.0000 | 0 / 28 |

## Catatan

Random Forest tidak mengubah definisi label maupun prevalensi netral.
Jika F1 netral tetap 0,0000, maka kegagalan bukan pada pilihan algoritma.
Berkas angka: `artifacts/metrics/random_forest_diagnostic.json`.
