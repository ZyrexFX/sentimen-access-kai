# Model v3: Relabeling Netral Setelah Review

Tanggal: 08 November 2026

## Protokol

- Data latih: 4585 baris; 380 baris teks pilot dikeluarkan.
- 294 baris kandidat netral diganti label hasil pembacaan teks dan review ulang.
- 37 label netral direview; 25 berubah, 12 tetap netral.
- Test set resmi 1.242 baris **tidak dimuat**.
- 5-fold StratifiedGroupKFold pada data latih.
- Evaluasi utama: 300 label teks pilot (diagnostik, bukan skor resmi).

## Distribusi label latih setelah koreksi

| Label | Jumlah |
| --- | ---: |
| positif | 1766 |
| netral | 12 |
| negatif | 2807 |

## Hasil pada 300 label teks pilot

| Model | Akurasi | Macro-F1 | F1 positif | F1 netral | F1 negatif |
| --- | ---: | ---: | ---: | ---: | ---: |
| v1_linear_svc | 0.8600 | 0.5717 | 0.7778 | 0.0000 | 0.9372 |
| logreg_word | 0.8333 | 0.5486 | 0.7259 | 0.0000 | 0.9199 |
| logreg_word_char | 0.8233 | 0.5409 | 0.7101 | 0.0000 | 0.9124 |
| Baseline v1 (label rating) | 0.8433 | 0.5566 | 0.7424 | 0.0000 | 0.9273 |

## Deteksi netral pada uji pilot

| Model | Precision | Recall | F1 | Netral benar | Prediksi netral |
| --- | ---: | ---: | ---: | ---: | ---: |
| v1_linear_svc | 0.0000 | 0.0000 | 0.0000 | 0 / 28 | 0 |
| logreg_word | 0.0000 | 0.0000 | 0.0000 | 0 / 28 | 0 |
| logreg_word_char | 0.0000 | 0.0000 | 0.0000 | 0 / 28 | 0 |

## CV group-aware pada data latih

| Model | Akurasi | Macro-F1 | F1 positif | F1 netral | F1 negatif |
| --- | ---: | ---: | ---: | ---: | ---: |
| v1_linear_svc | 0.8783 | 0.5793 | 0.8318 | 0.0000 | 0.9061 |
| logreg_word | 0.8750 | 0.6012 | 0.8337 | 0.0667 | 0.9033 |
| logreg_word_char | 0.8766 | 0.5800 | 0.8358 | 0.0000 | 0.9043 |

## OOF pada 305 kandidat netral yang dikoreksi

| Model | Akurasi | Macro-F1 | F1 netral | Netral benar | Prediksi netral |
| --- | ---: | ---: | ---: | ---: | ---: |
| v1_linear_svc | 0.8758 | 0.3670 | 0.0000 | 0 / 12 | 0 |
| logreg_word | 0.8366 | 0.3899 | 0.1250 | 1 / 12 | 4 |
| logreg_word_char | 0.8464 | 0.3517 | 0.0000 | 0 / 12 | 1 |

## Kesimpulan

Setelah review ketat, hanya **12 dari 4.585 baris latih (0,26%)** yang benar-benar
netral. Model tetap **tidak memprediksi netral** pada uji pilot: 0 dari 28 netral
terdeteksi, F1 netral 0,0000. Macro-F1 0,5717 sedikit di atas baseline v1 0,5566,
tetapi kenaikan itu berasal dari positif/negatif, bukan netral.

Ini menunjukkan bahwa dengan definisi "netral hanya jika tanpa polaritas",
kelas netral terlalu langka untuk dipelajari oleh model 3 kelas. Target macro-F1
0,75 menuntut F1 netral sekitar 0,56; dengan 12 contoh latih, angka itu tidak
realistis. Perbaikan berikutnya harus berupa keputusan definisi netral atau
penambahan data netral yang jauh lebih banyak, bukan tuning algoritma.

Angka uji pilot adalah diagnostik dan tidak menggantikan test set resmi yang
tetap tersegel.

Berkas: `artifacts/metrics/v3_neutral_reviewed.json` dan
`artifacts/metrics/v3_neutral_reviewed_predictions.csv`.
