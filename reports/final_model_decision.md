# Keputusan Model Final: v1 (`linear_svc-v1`)

Tanggal: 08 November 2026

## 1. Keputusan

Model yang dipakai sebagai model final skripsi dan produksi adalah **v1
(`linear_svc-v1`)**. Model v2 (Logistic Regression) tidak diaktifkan. Model v3
diagnostik sempat dilatih dengan label netral yang dikoreksi, tetapi tidak
diaktifkan karena tetap tidak mampu memprediksi netral dan tidak mencapai target.
Data uji resmi 1.242 ulasan dan berkas
`artifacts/metrics/final_evaluation_done.json` tidak diubah.

Target PRD **macro-F1 ≥ 0,75 dinyatakan tidak tercapai**. Angka resmi dilaporkan
apa adanya, tanpa mengubah target setelah melihat hasil.

## 2. Hasil resmi v1 pada data uji

| Metrik | Nilai |
| --- | ---: |
| Jumlah data uji | 1.242 |
| Akurasi | 0,8100 |
| Macro-F1 | **0,5635** |
| Weighted-F1 | 0,7741 |
| F1 positif | 0,8432 |
| F1 netral | **0,0000** |
| F1 negatif | 0,8473 |

Model tidak memprediksi kelas netral satu kali pun pada data uji. Dari 105
ulasan netral, tidak ada yang terdeteksi.

Sebagai pembanding, pada data uji yang sama Logistic Regression mencapai
macro-F1 0,6088 dengan F1 netral 0,1908. Ini tetap jauh dari 0,75 dan tidak cukup
untuk mengubah keputusan model.

## 3. Mengapa 0,75 tidak tercapai

### 3.1 Batas matematis macro-F1

Macro-F1 adalah rata-rata F1 tiga kelas. Dengan F1 positif dan negatif sekitar
0,845:

| F1 netral | Macro-F1 |
| ---: | ---: |
| 0,000 | 0,5635 |
| 0,300 | 0,663 |
| 0,450 | 0,713 |
| **0,560** | **0,750** |

Jika F1 netral tetap 0, macro-F1 maksimum hanya **0,667**, bahkan bila positif
dan negatif sempurna. Jadi target 0,75 menuntut F1 netral sekitar 0,56.

### 3.2 Kualitas label, bukan algoritma

Pilot 300 ulasan menunjukkan label rating tidak konsisten dengan isi teks:

| Bukti | Angka |
| --- | ---: |
| Kesesuaian label rating vs label teks | 49,33% |
| Cohen's kappa rating vs teks | **0,2433** |
| Cohen's kappa manusia vs manusia (60 ulasan) | **0,9249** |
| Ulasan rating 3 yang ternyata negatif | 94 dari 104 |
| Ulasan rating 3 yang benar-benar netral | 8 dari 104 |

Manusia dapat sepakat sangat tinggi ketika membaca teks (kappa 0,9249), tetapi
rating tidak mewakili sentimen teks (kappa 0,2433). Karena model dilatih dan
dinilai memakai label rating, model dihukum ketika membaca teks dengan benar
tetapi berbeda dari bintang.

### 3.3 Diagnostik v1 pada label teks

v1 dilatih ulang tanpa 300 teks pilot, lalu diuji pada label teks pilot:

| Metrik | Nilai |
| --- | ---: |
| Akurasi | 0,8433 |
| Macro-F1 | 0,5566 |
| Weighted-F1 | 0,8093 |
| F1 netral | 0,0000 |
| Prediksi netral | 0 dari 300 |

Model lebih baik daripada proxy rating langsung (macro-F1 0,4483) dan baseline
mayoritas (0,2828), jadi model belajar dari teks. Namun kelas netral tetap hilang
karena label netral yang tersedia sebagian besar bukan netral.

### 3.4 Plafon tanpa label baru

Seluruh perbaikan yang mungkin tanpa pelabelan ulang diuji pada split latih saja
(test set tidak dimuat):

| Model | Macro-F1 (OOF) | F1 netral |
| --- | ---: | ---: |
| LinearSVC v1 | 0,5999 | 0,1536 |
| LogReg v2 | 0,6032 | 0,2064 |
| LogReg kata + karakter | 0,6015 | 0,1902 |
| Two-stage netral | 0,5918 | 0,2074 |
| LogReg + threshold (optimistis) | 0,6056 | 0,2112 |
| Two-stage + threshold (optimistis) | 0,5993 | 0,2015 |
| **Nested LogReg + threshold (jujur)** | **0,6032 ± 0,0150** | **0,1980 ± 0,0377** |

Tidak ada metode yang menembus sekitar 0,60. Threshold tuning yang tampak
menaikkan skor ternyata overfitting ambang: pada nested CV hasilnya kembali ke
0,6032. Plafon ini konsisten dengan kualitas label.

### 3.5 Percobaan relabeling netral

Setelah plafon 0,60 terbukti, 305 kandidat netral (rating 3) dari split latih
dilabeli ulang berdasarkan isi teks. Hasil pertama: 266 negatif, 37 netral,
2 positif. Karena 17 dari 37 label netral masih memuat keluhan eksplisit, 37
label itu direview ulang dengan aturan ketat. Hasil review: 24 menjadi negatif,
1 menjadi positif, dan 12 tetap netral.

| Tahap | Hasil |
| --- | ---: |
| Kandidat netral yang dilabeli | 305 teks |
| Label netral setelah review ketat | **12 teks** |
| Baris latih setelah pilot dikeluarkan | 4.585 |
| Proporsi netral di data latih | **0,26%** |
| Macro-F1 uji pilot teks (LinearSVC) | 0,5717 |
| F1 netral uji pilot teks | **0,0000** |
| Netral terdeteksi | 0 dari 28 |

Model tetap tidak memprediksi netral. Kenaikan macro-F1 0,015 dari baseline
berasal dari positif/negatif, bukan netral. Dengan hanya 12 contoh netral,
target F1 netral 0,56 tidak realistis. Ini membuktikan bahwa masalah utamanya
adalah **definisi dan kelangkaan netral**, bukan algoritma atau threshold.

Uji tambahan dengan **Random Forest** (model non-linear) juga tidak mengubah
gambaran: pada label netral ketat, Random Forest hanya mencapai CV macro-F1
0,5684 dengan F1 netral 0,0000 dan 1 prediksi netral, lebih rendah daripada
LinearSVC (0,5998) dan Logistic Regression (0,5981). Pada label rating asli,
Random Forest 0,5504 versus LogReg 0,5995. Random Forest juga 5-6 kali lebih
lambat. Rincian: `reports/random_forest_diagnostic.md`.

## 4. Yang tidak dilakukan

- Tidak mengubah label data uji agar skor naik.
- Tidak men-tuning hiperparameter pada data uji resmi.
- Tidak menyebut skor CV sebagai skor data uji.
- Tidak mengaktifkan v2 atau mengklaim v3.
- Tidak mengevaluasi v3 pada test set resmi.
- Tidak mengisi label netral dari rating secara massal.

## 5. Implikasi untuk skripsi

Temuan utama bukan sekadar "model kurang akurat", tetapi:

1. **Label berbasis rating bukan pengganti label sentimen teks** pada dataset ini.
2. **Kelas netral adalah sumber kegagalan utama**, karena rating 3 banyak berisi
   keluhan.
3. **Perbaikan algoritma tanpa perbaikan label tidak menembus plafon 0,60.**
4. **Dengan definisi ketat, netral hanya 0,26% data latih.** Relabeling 305
   kandidat rating 3 pun hanya menyisakan 12 netral. Jadi target 0,75 tidak dapat
   dicapai hanya dengan memperbaiki label rating 3.

Untuk mencapai 0,75 secara sah, diperlukan salah satu dari dua hal: (a)
melonggarkan definisi netral sehingga kelasnya cukup besar dan dapat dipelajari,
lalu membuat test set teks baru; atau (b) melabeli jauh lebih banyak ulasan
(ribuan hingga puluhan ribu) untuk menemukan cukup contoh netral ketat. Keduanya
adalah *future work* dan tidak diklaim sebagai hasil. Dengan data dan definisi
sekarang, v1 tetap model final yang jujur.

## 6. Rujukan bukti

| Berkas | Isi |
| --- | --- |
| `models/model_card.json` | Metrik resmi v1 dan ketiga kandidat |
| `artifacts/metrics/final_evaluation_done.json` | Penanda evaluasi uji sekali |
| `reports/pilot_label_agreement.md` | Pilot 300, kappa rating vs teks, reliabilitas manusia |
| `reports/v1_text_pilot_diagnostic.md` | Diagnostik v1 pada label teks |
| `reports/v3_cv_experiments.md` | Plafon tanpa label baru |
| `reports/v3_neutral_reviewed.md` | Relabeling 305 netral, review 37, hasil v3 diagnostik |
| `data/labeling/neutral_review_result.json` | Ringkasan transisi label review |
| `docs/experiment_log.md` | Kronologi lengkap keputusan |
| `docs/metodologi_crispdm.md` | Pemetaan kriteria dan keterbatasan |
