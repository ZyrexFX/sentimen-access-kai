# Eksperimen CV v3: Menaikkan Macro-F1 Tanpa Label Baru

Tanggal: 08 November 2026

## Protokol

- Data: 4965 baris split latih saja.
- Test set resmi 1.242 baris **tidak dimuat**.
- 5-fold stratified CV, `random_state=42`.
- Metrik utama: macro-F1; metrik pendukung: F1 netral.

## Hasil OOF

| Model | Akurasi | Macro-F1 | F1 positif | F1 netral | F1 negatif |
| --- | ---: | ---: | ---: | ---: | ---: |
| LinearSVC v1 (argmax) | 0.7766 | 0.5999 | 0.8228 | 0.1536 | 0.8234 |
| LogReg v2 (argmax) | 0.7355 | 0.6032 | 0.8185 | 0.2064 | 0.7847 |
| LogReg kata+char (argmax) | 0.7408 | 0.6015 | 0.8255 | 0.1902 | 0.7888 |
| Two-stage (argmax) | 0.7035 | 0.5918 | 0.8212 | 0.2074 | 0.7469 |
| LogReg + threshold (optimistis) | 0.7349 | 0.6056 | 0.8190 | 0.2112 | 0.7867 |
| Two-stage + threshold (optimistis) | 0.7285 | 0.5993 | 0.8233 | 0.2015 | 0.7732 |

## Estimasi jujur: nested CV untuk LogReg + threshold

| Metrik | Mean | Std |
| --- | ---: | ---: |
| Macro-F1 | 0.6032 | 0.0150 |
| Akurasi | 0.7416 | 0.0201 |
| F1 positif | 0.8198 | 0.0063 |
| F1 netral | 0.1980 | 0.0377 |
| F1 negatif | 0.7916 | 0.0185 |

## Kesimpulan

Semua model masih jauh dari target macro-F1 0,75. Penyebab utamanya
tetap F1 netral yang rendah dan label netral yang bising, bukan
kekurangan algoritma. Threshold tuning dan two-stage dapat menaikkan
F1 netral, tetapi tidak cukup untuk mencapai 0,75 tanpa perbaikan label.

Angka ini bukan skor data uji. Test set resmi dan model v1 tidak diubah.
