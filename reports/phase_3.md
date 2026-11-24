# Laporan Fase 3 — Pemodelan dan Evaluasi

Tanggal eksekusi: **2 November 2026**
Status gerbang: **LULUS DENGAN CATATAN — target macro-F1 0,75 tidak tercapai**
Pemetaan CRISP-DM: **Modeling** (fase ke-4 dari 6) dan **Evaluation** (fase ke-5). Lihat `docs/metodologi_crispdm.md`.

> **Catatan label.** Seluruh angka di laporan ini diukur terhadap **label berbasis
> rating** (`label_source=rating_fallback`), bukan label manual. Karena itu metrik
> di bawah mengukur seberapa baik model meniru rating pengguna, bukan seberapa baik
> model membaca sentimen yang sudah diverifikasi manusia. Ini keterbatasan utama
> penelitian dan wajib ditulis di Bab III/IV.

**Angka kunci (data uji 1.242 ulasan, dievaluasi satu kali):**

| Hal | Nilai |
| --- | --- |
| Model terpilih (aturan CV) | **LinearSVC** + TF-IDF, CV macro-F1 **0,6001** |
| Macro-F1 data uji model terpilih | **0,5635** |
| Akurasi data uji model terpilih | **0,8100** |
| Macro-F1 tertinggi di data uji | 0,6088 (Logistic Regression) |
| Target PRD | macro-F1 **≥ 0,75** → **TIDAK TERCAPAI** |

---

## 1. Pembagian data

Pembagian dilakukan **sebelum** pelatihan apa pun dan disimpan agar bisa dipakai
ulang oleh IndoBERT:

```text
data/splits/split_ids.csv
```

| Bagian | Jumlah | positif | netral | negatif |
| --- | ---: | ---: | ---: | ---: |
| Latih (80%) | 4.965 | 1.922 | 418 | 2.625 |
| Uji (20%) | 1.242 | 481 | 105 | 656 |
| **Total** | **6.207** | **2.403** | **523** | **3.281** |

`train_test_split(test_size=0.20, stratify=label, random_state=42)`. Proporsi tiap
kelas di kedua bagian sama. Model **tidak pernah** melihat 1.242 ulasan uji selama
tuning.

## 2. Rancangan eksperimen

Setiap percobaan adalah satu `Pipeline` (`TfidfVectorizer` → klasifier) sehingga
TF-IDF di-fit ulang di dalam setiap fold; tidak ada kebocoran data.

Grid yang benar-benar dijalankan:

| Komponen | Nilai |
| --- | --- |
| `ngram_range` | (1,1), (1,2) |
| `min_df` | 2, 3, 5 |
| `max_features` | 5.000, 10.000, 20.000 |
| MultinomialNB `alpha` | 0,1; 0,5; 1,0; 1,5; 2,0 |
| LinearSVC `C` | 0,1; 1,0; 10,0 |
| LinearSVC `class_weight` | None, balanced |
| LogisticRegression `C` | 0,1; 1,0; 10,0 |
| LogisticRegression `class_weight` | None, balanced |
| LogisticRegression `max_iter` | 1000 |
| Validasi silang | `StratifiedKFold(n_splits=5, shuffle=True, random_state=42)` |
| Metrik pemilihan | `scoring="f1_macro"` |

Jumlah kandidat: 90 untuk MultinomialNB, 108 untuk LinearSVC, 108 untuk Logistic
Regression.

**Perbaikan teknis sebelum evaluasi.** Pada percobaan pertama, `LinearSVC` memunculkan
`ConvergenceWarning` (liblinear gagal konvergen pada `class_weight=balanced` + `C`
kecil). Karena data uji belum disentuh, pelatihan diulang dengan `max_iter=5000`
(setelan solver, bukan hiperparameter yang di-tuning). Setelah itu tidak ada lagi
peringatan konvergen dan skor CV identik. Perubahan ini dicatat di
`docs/experiment_log.md`.

## 3. Hasil validasi silang (dasar pemilihan model)

| Model | CV macro-F1 | Simpangan baku | Kandidat | Waktu tuning |
| --- | ---: | ---: | ---: | ---: |
| Multinomial Naive Bayes | 0,5616 | ±0,0073 | 90 | 22,3 s |
| **LinearSVC** | **0,6001** | ±0,0129 | 108 | 30,5 s |
| Logistic Regression | 0,5993 | ±0,0160 | 108 | 35,9 s |

Hiperparameter terbaik tiap model:

| Model | Hiperparameter terbaik |
| --- | --- |
| MultinomialNB | `alpha=0.1`, ngram (1,2), `min_df=3`, `max_features=5000` |
| LinearSVC | `C=0.1`, `class_weight='balanced'`, ngram (1,2), `min_df=5`, `max_features=5000` |
| Logistic Regression | `C=1.0`, `class_weight='balanced'`, `max_iter=1000`, ngram (1,2), `min_df=2`, `max_features=10000` |

Catatan penting: setelah pembersihan agresif (stopword + stemming), kosakata TF-IDF
hanya **1.813 fitur** pada konfigurasi terpilih. Karena itu `max_features` 5.000,
10.000, dan 20.000 menghasilkan skor yang persis sama — batas `max_features` tidak
pernah terpakai. Ini bukan kekeliruan; memang ukuran kosakata sekecil itu.

Selisih LinearSVC dan Logistic Regression hanya **0,0008**, jauh lebih kecil dari
simpangan baku fold-nya (±0,013 dan ±0,016). Artinya keduanya secara statistik
**setara**; LinearSVC menang tipis dan itulah yang dipakai sesuai aturan "pilih
dari CV".

Berkas: `artifacts/metrics/cv_multinomial_nb.json`, `cv_linear_svc.json`,
`cv_logistic_regression.json` (masing-masing memuat 10 kandidat teratas).

## 4. Evaluasi akhir pada data uji (sekali)

Perintah: `python ml\evaluate.py` (log: `reports/phase_3_evaluate.log`). Penjaga
`artifacts/metrics/final_evaluation_done.json` sudah ditulis sehingga skrip
menolak dijalankan ulang tanpa `--force`.

| Model | Akurasi | Precision macro | Recall macro | **Macro-F1** | Weighted-F1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Multinomial Naive Bayes | 0,8108 | 0,7212 | 0,5842 | 0,5693 | 0,7759 |
| **LinearSVC (terpilih)** | **0,8100** | 0,5501 | 0,5833 | **0,5635** | 0,7741 |
| Logistic Regression | 0,7480 | 0,6127 | 0,6110 | **0,6088** | 0,7613 |

### 4.1 Metrik per kelas

| Model | Kelas | Precision | Recall | F1 | Support |
| --- | --- | ---: | ---: | ---: | ---: |
| MultinomialNB | positif | 0,8957 | 0,7859 | 0,8372 | 481 |
| | netral | 0,5000 | 0,0095 | 0,0187 | 105 |
| | negatif | 0,7677 | 0,9573 | 0,8521 | 656 |
| **LinearSVC** | positif | 0,8784 | 0,8108 | 0,8432 | 481 |
| | netral | 0,0000 | 0,0000 | **0,0000** | 105 |
| | negatif | 0,7719 | 0,9390 | 0,8473 | 656 |
| LogisticRegression | positif | 0,8747 | 0,8129 | 0,8427 | 481 |
| | netral | 0,1592 | 0,2381 | 0,1908 | 105 |
| | negatif | 0,8041 | 0,7820 | 0,7929 | 656 |

### 4.2 Confusion matrix

Urutan baris = label sebenarnya, kolom = prediksi; urutan kelas
**positif, netral, negatif**.

| Model | Matriks |
| --- | --- |
| MultinomialNB | `[[378, 0, 103], [17, 1, 87], [27, 1, 628]]` |
| LinearSVC | `[[390, 0, 91], [14, 0, 91], [40, 0, 616]]` |
| LogisticRegression | `[[391, 30, 60], [15, 25, 65], [41, 102, 513]]` |

Gambar:

- `artifacts/figures/confusion_matrix_multinomial_nb.png`
- `artifacts/figures/confusion_matrix_linear_svc.png`
- `artifacts/figures/confusion_matrix_logistic_regression.png`
- `artifacts/figures/perbandingan_metrik_model.png`

### 4.3 Temuan terpenting: kelas netral praktis tidak terdeteksi

Jumlah prediksi per kelas (dijumlahkan dari kolom confusion matrix):

| Model | Prediksi positif | Prediksi netral | Prediksi negatif |
| --- | ---: | ---: | ---: |
| MultinomialNB | 422 | **2** | 818 |
| LinearSVC | 444 | **0** | 798 |
| LogisticRegression | 447 | 157 | 638 |

Model terpilih **tidak pernah** memprediksi "netral" satu kali pun pada 1.242 ulasan
uji, meskipun hiperparameternya memakai `class_weight='balanced'`. Akibatnya F1
kelas netral = 0,0000 dan macro-F1 jatuh drastis. Sebagai pembanding, bila kelas
netral dikeluarkan dari perhitungan (dihitung dari F1 positif dan negatif yang
tersimpan), rata-ratanya adalah:

| Model | Macro-F1 dua kelas (positif & negatif) |
| --- | ---: |
| MultinomialNB | 0,8447 |
| LinearSVC | 0,8453 |
| LogisticRegression | 0,8178 |

Jadi model sebenarnya cukup baik memisahkan positif vs negatif; yang gagal adalah
kelas netral yang hanya 8,43% dan labelnya paling bising (rating 3 sering berisi
keluhan atau pujian campuran).

## 5. Analisis kesalahan (30 ulasan teratas)

Total kesalahan model terpilih: **236 dari 1.242 ulasan (19,00%)**. Tabel lengkap
236 baris ada di `artifacts/metrics/error_analysis_linear_svc.csv`. Berikut 30
baris pertama, diurutkan dari keyakinan model tertinggi (kesalahan paling
"percaya diri"):

| No | Label asli | Prediksi | Keyakinan | Teks bersih (dipotong) | Dugaan penyebab |
| ---: | --- | --- | ---: | --- | --- |
| 1 | positif | negatif | 0,96 | aplikasi jelek aneh | ulasan singkat |
| 2 | netral | positif | 0,94 | bantu mudah guna | ulasan singkat |
| 3 | positif | negatif | 0,93 | warga blitar malang surabaya menang beli tiket weekend jadwal tidak_te… | mengandung negasi |
| 4 | netral | negatif | 0,92 | jelek ngebug | ulasan singkat |
| 5 | negatif | positif | 0,91 | terima kasih kai aplikasi bagus | ulasan singkat |
| 6 | positif | negatif | 0,91 | aplikasi error tidak_bisa jadwal kereta | mengandung negasi |
| 7 | negatif | positif | 0,89 | aplikasiny bagus layan staf kurang_baik cuek | mengandung negasi |
| 8 | netral | positif | 0,89 | aplikasi bagus banget mes mode gelap tolong tambah mode gelap | label rating tidak sesuai isi teks |
| 9 | netral | negatif | 0,88 | aplikasi lag error sih buka tiket beli tidak_bisa sih sebal banget | mengandung negasi |
| 10 | positif | negatif | 0,88 | tolol tugas komitmen bantuin batalin tiket dah maka aplikasi tahun bik… | ambiguitas bahasa |
| 11 | netral | negatif | 0,88 | sih aplikasi suka error kadang beli tiket aplikasi tidak_bisa pakai un… | mengandung negasi |
| 12 | positif | negatif | 0,88 | tidak_bisa sortir | mengandung negasi |
| 13 | positif | negatif | 0,88 | update juni tidak_bisa pilih kursi kursi otomatis tentu sistem kecewa … | mengandung negasi |
| 14 | positif | negatif | 0,87 | batal tiket susah ribet tidak_bisa batal pakai nama aplikasi tidak_bol… | mengandung negasi |
| 15 | positif | negatif | 0,87 | war tiket mudik kota data tumpang lengkap tidak_ada salah tinggal next… | mengandung negasi |
| 16 | positif | negatif | 0,87 | suruh update tidak_bisa | mengandung negasi |
| 17 | netral | negatif | 0,87 | susah upgrade basic | ulasan singkat |
| 18 | netral | negatif | 0,87 | sih aplikasi akun pas login pakai akun tidak_bisa saldo hilang tolong … | mengandung negasi |
| 19 | netral | negatif | 0,87 | aplikasi error tidak_bisa pesan tiket commuter line alas tidak_bisa bo… | mengandung negasi |
| 20 | netral | negatif | 0,86 | upgrade member basic isi biodata susah pesan tiket susah | label rating tidak sesuai isi teks |
| 21 | positif | negatif | 0,86 | tolong baik pesan online tiket mudik tahun tidak_bisa tiket tahun kema… | mengandung negasi |
| 22 | netral | negatif | 0,86 | tolong baik aplikasi perintah login susah | kemungkinan sarkasme / ulasan campuran |
| 23 | netral | negatif | 0,86 | kai beli tiket kreta lokal aplikasi sedia pas pesan gagal not kursi an… | label rating tidak sesuai isi teks |
| 24 | netral | negatif | 0,85 | habis update riwayat beli transaksi hilang data tumpang hilang | ambiguitas bahasa |
| 25 | positif | negatif | 0,85 | bagus refund estimasi tidak_pas syukur jangan_dengar tidak_suka aplika… | mengandung negasi |
| 26 | netral | negatif | 0,85 | kai plis kirim kode otp jam bahka muter muter tolong baik server masal… | label rating tidak sesuai isi teks |
| 27 | positif | negatif | 0,84 | aplikasi ringan ponsel | ulasan singkat |
| 28 | netral | negatif | 0,84 | masuk kode otp email tidak_bisa email deh penuh otp susah looding apkn… | mengandung negasi |
| 29 | netral | negatif | 0,84 | ribet aplikasi | ulasan singkat |
| 30 | positif | negatif | 0,84 | beli asuransi biar full refund eh potong hadehh ubah jadwal tidak_bisa … | mengandung negasi |

Sebaran dugaan penyebab (aturan sederhana, bukan penilaian manual):

| Dugaan penyebab | Jumlah | Porsi |
| --- | ---: | ---: |
| Mengandung negasi | 127 | 53,8% |
| Ulasan singkat | 62 | 26,3% |
| Label rating tidak sesuai isi teks | 22 | 9,3% |
| Ambiguitas bahasa | 13 | 5,5% |
| Kemungkinan sarkasme / ulasan campuran | 12 | 5,1% |
| **Total** | **236** | **100%** |

Contoh paling jelas dari kebisingan label: **"aplikasi jelek aneh"** dan
**"aplikasi error tidak_bisa jadwal kereta"** berlabel **positif** karena
pengulasnya memberi rating 4–5. Model "salah" justru membaca teks dengan benar.
Ini bukti langsung bahwa plafon performa dibatasi kualitas label, bukan semata
keterbatasan model.

## 6. Fitur paling berpengaruh (model terpilih)

Diambil dari rata-rata koefisien `LinearSVC` di dalam `CalibratedClassifierCV`
(5 fold kalibrasi), 15 teratas per kelas:

| Kelas | Fitur (bobot menurun) |
| --- | --- |
| positif | mudah, bantu, bagus, nyaman, keren, cepat, mantap, layan, moga, praktis, kai, terimakasih, oke, mantab, tambah |
| netral | maaf, heran, jaring, henti, refresh, tolong, makan, banyak update, belah, batas, rumit, menu, close, tiket sedia, android |
| negatif | jelek, buruk, tidak_jelas, aneh, tidak_bisa, tidak_ada, kecewa, sulit, parah, jam, susah, aplikasi, error, sistem, sampah |

Arah bobot masuk akal secara linguistik. Fitur kelas netral (mis. `maaf`, `heran`,
`refresh`) sangat jarang muncul sehingga bobotnya tidak cukup kuat mengalahkan
kelas lain saat prediksi — konsisten dengan F1 netral 0.

Berkas: `artifacts/metrics/top_features.json` dan `top_features.csv`.

## 7. Waktu pelatihan dan prediksi

| Model | Waktu tuning (5-fold, 90–108 kandidat) | Kalibrasi | Prediksi 1.242 ulasan | ms/ulasan |
| --- | ---: | ---: | ---: | ---: |
| MultinomialNB | 22,3 s | — | 0,042 s | 0,034 |
| LinearSVC | 30,5 s | 0,42 s | 0,207 s | 0,167 |
| LogisticRegression | 35,9 s | — | 0,062 s | 0,050 |

Semua model jauh di bawah kebutuhan real-time; LinearSVC yang terpilih masih
memproses ±6.000 ulasan/detik pada CPU ini. Waktu diukur di mesin pengembangan
(Windows, CPU), bukan lingkungan produksi.

## 8. Kesimpulan dan alasan model terpilih

Model terpilih adalah **LinearSVC** (`C=0,1`, `class_weight='balanced'`, TF-IDF
ngram 1–2, `min_df=5`) karena memperoleh **CV macro-F1 tertinggi (0,6001)** pada
data latih, sesuai aturan PRD bahwa pemilihan hanya boleh memakai validasi silang.
Model ini dibungkus `CalibratedClassifierCV(cv=5, method='sigmoid')` agar API
memperoleh `predict_proba`; kalibrasi hanya menambah 0,42 detik dan tidak mengubah
prediksi kelas. Pada data uji model ini mencapai akurasi 0,8100, macro-F1 0,5635,
dan weighted-F1 0,7741. Kelemahan utamanya jelas: **tidak pernah memprediksi kelas
netral**, sehingga F1 netral 0 dan macro-F1 tertekan. Logistic Regression sebenarnya
lebih tinggi di data uji (macro-F1 0,6088), tetapi selisih CV keduanya hanya 0,0008
(±0,013–0,016) dan berpindah model setelah melihat data uji akan melanggar aturan
"evaluasi sekali". Karena itu model tidak ditukar; temuan ini dilaporkan apa adanya
sebagai bahan rekomendasi, bukan alasan mengubah hasil.

## 9. Target PRD dan penyebab tidak tercapai

Target **macro-F1 ≥ 0,75 tidak tercapai** (terbaik 0,6088; model terpilih 0,5635).
Penyebab yang dapat dipertanggungjawabkan dari data:

1. **Label bising dari rating.** 22 dari 236 kesalahan berasal dari ulasan
   yang isinya jelas negatif tetapi berlabel positif (mis. "aplikasi jelek aneh").
   Plafon akurasi dibatasi konsistensi rating, bukan kemampuan model.
2. **Kelas netral sangat kecil dan ambigu** (523 ulasan, 8,43%; hanya 105 di data
   uji). Rating 3 dipakai untuk keluhan, pujian setengah hati, dan permintaan fitur
   sekaligus, sehingga kelas ini nyaris tak punya pola linguistik konsisten.
3. **Ketidakseimbangan 6,27 : 1.** `class_weight='balanced'` membantu recall kelas
   minoritas tetapi belum cukup; tanpa penanganan, netral bahkan tidak pernah
   diprediksi.
4. **Teks ulasan pendek.** 26,3% kesalahan berasal dari ulasan ≤ 8 token
   ("aplikasi ringan ponsel", "ribet aplikasi") yang informasi sentimennya minim.
5. **Negasi dominan.** 53,8% kesalahan melibatkan negasi; `combine_negation` sudah
   dipakai, tetapi konteks panjang tetap sulit bagi model bag-of-words.

Rekomendasi (belum dijalankan, di luar lingkup Fase 3): pelabelan manual pada
sampel stratifikasi (khususnya kelas netral), penambahan fitur konteks/IndoBERT,
atau penggabungan netral ke kelas terdekat dengan penjelasan di skripsi.

## 10. Artefak yang dihasilkan

```text
models/sentiment_v1.joblib            pipeline LinearSVC terkalibrasi
models/model_card.json                metadata + seluruh metrik
models/candidates/*.joblib            tiga kandidat
artifacts/metrics/model_comparison.json / .csv
artifacts/metrics/{multinomial_nb,linear_svc,logistic_regression}.json
artifacts/metrics/cv_*.json
artifacts/metrics/error_analysis_linear_svc.csv
artifacts/metrics/top_features.json / .csv
artifacts/metrics/final_evaluation_done.json
artifacts/figures/confusion_matrix_*.png
artifacts/figures/perbandingan_metrik_model.png
docs/figures/fig-02_confusion-*.png
docs/figures/fig-03_perbandingan-metrik-model.png
reports/phase_3_train.log
reports/phase_3_evaluate.log
```

`models/model_card.json` berisi nama model, hiperparameter, tanggal latih, versi
library (scikit-learn 1.5.2, pandas 2.2.3, numpy 1.26.4, joblib 1.4.2, PySastrawi
1.2.0, nltk 3.9.1), jumlah data latih/uji, distribusi kelas, metrik CV dan uji,
serta daftar keterbatasan.

## 11. Gerbang fase

| Kriteria | Status | Bukti |
| --- | --- | --- |
| Split 80/20 stratified tersimpan | **LULUS** | `data/splits/split_ids.csv` |
| Tiga model di-tuning dengan GridSearchCV 5-fold | **LULUS** | 90 + 108 + 108 kandidat |
| Pemilihan model dari CV, bukan data uji | **LULUS** | `selected_by=cv_macro_f1` |
| Data uji dievaluasi sekali | **LULUS** | `final_evaluation_done.json` |
| Metrik lengkap per model tersimpan | **LULUS** | `artifacts/metrics/*.json` |
| Confusion matrix PNG + JSON | **LULUS** | `artifacts/figures/`, field `confusion_matrix` |
| Analisis 30 kesalahan + dugaan penyebab | **LULUS** | `error_analysis_linear_svc.csv` |
| Fitur paling berpengaruh | **LULUS** | `top_features.json` |
| Waktu latih dan prediksi | **LULUS** | tabel bagian 7 |
| Target macro-F1 ≥ 0,75 | **TIDAK TERCAPAI** | 0,6088 (LR) / 0,5635 (terpilih) |

**Status: LULUS DENGAN CATATAN.** Semua prosedur PRD dijalankan dan seluruh hasil
dilaporkan apa adanya. Target performa tidak tercapai; penyebab utama adalah label
berbasis rating yang bising dan kelas netral yang sangat kecil. Fase 4 dapat dimulai
dengan catatan bahwa API harus menampilkan probabilitas keyakinan dan bahwa kelas
netral belum dapat diandalkan.
