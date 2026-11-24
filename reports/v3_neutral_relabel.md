# Model v3: Relabeling Teks Netral

Tanggal: 08 November 2026

## Protokol

- Data latih: 4585 baris; 380 baris teks pilot dikeluarkan.
- 269 baris netral diganti label hasil pembacaan teks.
- Test set resmi 1.242 baris **tidak dimuat**.
- 5-fold StratifiedGroupKFold pada data latih.
- Evaluasi utama: 300 label teks pilot (diagnostik, bukan skor resmi).

## Distribusi label latih setelah koreksi

| Label | Jumlah |
| --- | ---: |
| positif | 1765 |
| netral | 37 |
| negatif | 2783 |

## Hasil pada 300 label teks pilot

| Model | Akurasi | Macro-F1 | F1 positif | F1 netral | F1 negatif |
| --- | ---: | ---: | ---: | ---: | ---: |
| v1_linear_svc | 0.8567 | 0.5675 | 0.7656 | 0.0000 | 0.9369 |
| logreg_word | 0.8333 | 0.5493 | 0.7259 | 0.0000 | 0.9220 |
| logreg_word_char | 0.8133 | 0.5357 | 0.7000 | 0.0000 | 0.9070 |
| Baseline v1 (label rating) | 0.8433 | 0.5566 | 0.7424 | 0.0000 | 0.9273 |

## Deteksi netral pada uji pilot

| Model | Precision | Recall | F1 | Netral benar | Prediksi netral |
| --- | ---: | ---: | ---: | ---: | ---: |
| v1_linear_svc | 0.0000 | 0.0000 | 0.0000 | 0 / 28 | 0 |
| logreg_word | 0.0000 | 0.0000 | 0.0000 | 0 / 28 | 1 |
| logreg_word_char | 0.0000 | 0.0000 | 0.0000 | 0 / 28 | 2 |

## CV group-aware pada data latih

| Model | Akurasi | Macro-F1 | F1 positif | F1 netral | F1 negatif |
| --- | ---: | ---: | ---: | ---: | ---: |
| v1_linear_svc | 0.8709 | 0.5760 | 0.8265 | 0.0000 | 0.9015 |
| logreg_word | 0.8707 | 0.5884 | 0.8335 | 0.0294 | 0.9023 |
| logreg_word_char | 0.8718 | 0.5895 | 0.8381 | 0.0282 | 0.9022 |

## OOF pada 305 kandidat netral yang dikoreksi

| Model | Akurasi | Macro-F1 | F1 netral | Netral benar | Prediksi netral |
| --- | ---: | ---: | ---: | ---: | ---: |
| v1_linear_svc | 0.8137 | 0.3409 | 0.0000 | 0 / 37 | 0 |
| logreg_word | 0.7974 | 0.3518 | 0.0476 | 1 / 37 | 5 |
| logreg_word_char | 0.7810 | 0.3447 | 0.0500 | 1 / 37 | 3 |

## Kesimpulan

Koreksi label netral mengubah komposisi kelas secara drastis: mayoritas kandidat
rating 3 ternyata negatif. Setelah koreksi, data latih hanya menyisakan **37
contoh netral (0,8%)**. Akibatnya model tetap **tidak memprediksi netral** pada
uji pilot: 0 dari 28 netral terdeteksi, F1 netral 0,0000. Macro-F1 uji pilot
0,5675, praktis sama dengan baseline v1 0,5566.

Penyebabnya bukan algoritma, tetapi dua hal yang saling terkait:

1. **Kelangkaan netral.** Hanya 37 contoh netral yang tersisa setelah 305 teks
   rating 3 dibaca ulang.
2. **Ketidakkonsistenan label.** Sebanyak 17 dari 37 label netral baru masih
   memuat keluhan eksplisit (mis. "agak eror dikit", "lemot banget", "sering
   eror"). Menurut panduan "netral hanya jika tanpa polaritas", teks seperti itu
   bukan netral. Label pilot juga menunjukkan pola serupa: 11 dari 28 netral
   memuat kata negatif.

Karena itu angka ini **belum layak dijadikan model v3 final**. Diperlukan
keputusan tentang definisi netral dan peninjauan ulang label sebelum pelatihan
berikutnya. Test set resmi tetap tersegel.

Berkas: `artifacts/metrics/v3_neutral_relabel.json` dan
`artifacts/metrics/v3_neutral_relabel_predictions.csv`.
