# Eksperimen Model Sentimen v2

Tanggal eksekusi: **6 November 2026**
Status: **eksperimen lanjutan di luar Fase 0–7; v2 belum diaktifkan**
Pemetaan CRISP-DM: *Modeling* (perbaikan kandidat model), tanpa *Evaluation* data uji baru.

> **Batas integritas.** Skrip ini **hanya** memakai 4.965 baris data latih.
> Data uji resmi 1.242 baris tidak dimuat, tidak dievaluasi, dan penanda
> `artifacts/metrics/final_evaluation_done.json` tidak diubah. Label tetap
> berasal dari rating (`label_source=rating_fallback`); tidak ada pelabelan
> manual atau pelabelan ulang. Rating **tidak** dipakai sebagai fitur inferensi.

## 1. Latar belakang

Pengguna menemukan banyak ulasan berbintang 5 yang isinya netral atau negatif.
Hal itu benar, tetapi penyebabnya bukan model membaca rating. API hanya menerima
teks; rating dipakai untuk membuat label latih. Karena itu, percobaan ini
memperbaiki **model teks** tanpa mengubah label, sesuai pilihan pengguna
(“ganti model saja, label tetap rating”).

Tujuan percobaan:

1. Menguji apakah fitur teks yang lebih kaya dan model yang berbeda menaikkan
   macro-F1 dibanding v1.
2. Mengukur apakah kelas netral menjadi lebih terdeteksi.
3. Menjaga data uji resmi tetap tersegel.

## 2. Protokol

| Hal | Nilai |
| --- | --- |
| Data latih | 4.965 baris |
| Data uji yang diabaikan | 1.242 baris (tidak dimuat) |
| Baris teks duplikat di data latih | 370 baris |
| Validasi | 5-fold `StratifiedKFold(shuffle=True, random_state=42)` |
| Metrik pemilihan | macro-F1 |
| Pencarian | `GridSearchCV`, 37 kombinasi hyperparameter |
| Pemeriksaan tambahan | `StratifiedGroupKFold` dengan grup = teks bersih ternormalisasi |
| Pembanding | Konfigurasi v1 dilatih ulang pada fold yang sama |
| Data uji dipakai | **tidak** |

Grouped CV dipakai untuk melihat dampak teks duplikat: pada fold biasa, teks
yang sama bisa muncul di latih dan validasi sehingga skor terlihat lebih tinggi.

## 3. Kandidat dan hasil

| Kandidat | Fitur | Kombinasi | CV macro-F1 | OOF macro-F1 | F1 netral (OOF) |
| --- | --- | ---: | ---: | ---: | ---: |
| **Logistic Regression** | TF-IDF kata 1–2 gram, `sublinear_tf`, `min_df` 2–3 | 24 | **0,6031 ± 0,0168** | **0,6032** | **0,2064** |
| Logistic Regression | kata 1–2 gram + char_wb 3–5 gram | 4 | 0,6030 ± 0,0122 | 0,6031 | 0,2004 |
| LinearSVC | TF-IDF kata 1–2 gram | 6 | 0,6026 ± 0,0133 | 0,6024 | 0,1552 |
| ComplementNB | TF-IDF kata 1–2 gram | 3 | 0,5827 ± 0,0111 | 0,5826 | 0,1049 |

Model terpilih menurut CV: **Logistic Regression**.

| Hyperparameter | Nilai |
| --- | --- |
| `clf__C` | 1,0 |
| `clf__class_weight` | `balanced` |
| `tfidf__ngram_range` | (1, 2) |
| `tfidf__min_df` | 2 |
| `tfidf__max_features` | 10.000 |
| `tfidf__sublinear_tf` | `True` |

Fitur karakter tidak menang: selisihnya hanya 0,0001 dan tidak konsisten.
Fitur kata sederhana dengan `sublinear_tf` dan `min_df=2` sudah cukup.

## 4. Metrik per kelas (OOF, data latih)

OOF = prediksi *out-of-fold* untuk seluruh 4.965 baris latih.

| Kelas | Precision | Recall | F1 | Support |
| --- | ---: | ---: | ---: | ---: |
| Positif | 0,8709 | 0,7721 | 0,8185 | 1.922 |
| **Netral** | **0,1708** | **0,2608** | **0,2064** | **418** |
| Negatif | 0,7850 | 0,7844 | 0,7847 | 2.625 |

Confusion matrix (baris = label sebenarnya, kolom = prediksi):

| Sebenarnya \ Prediksi | Positif | Netral | Negatif |
| --- | ---: | ---: | ---: |
| Positif | 1.484 | 129 | 309 |
| Netral | 54 | **109** | 255 |
| Negatif | 166 | 400 | 2.059 |

Model memprediksi netral sebanyak 638 kali; 109 di antaranya benar. Artinya
**recall netral naik dari 12,7% (v1) menjadi 26,1%**, tetapi precision netral
masih rendah (17,1%). Model jadi lebih berani mengatakan “netral”, dengan risiko
ikut menyerap sebagian ulasan positif/negatif.

## 5. Perbandingan dengan v1

Kedua model dilatih ulang pada fold yang sama; v1 tidak memakai skor data uji.

| Metrik | v1 (LinearSVC) | v2 (Logistic Regression) | Selisih |
| --- | ---: | ---: | ---: |
| CV macro-F1 (mean fold) | 0,6001 ± 0,0129 | **0,6031 ± 0,0168** | +0,0030 |
| OOF macro-F1 | 0,5999 | **0,6032** | +0,0033 |
| Akurasi OOF | **0,7766** | 0,7355 | −0,0411 |
| F1 positif | 0,8228 | 0,8185 | −0,0043 |
| F1 netral | 0,1536 | **0,2064** | **+0,0528** |
| F1 negatif | **0,8234** | 0,7847 | −0,0387 |
| Grouped CV macro-F1 | 0,5904 | **0,6003** | +0,0099 |

Catatan penting:

- Kenaikan macro-F1 hanya **+0,003**, jauh lebih kecil dari simpangan baku
  antar-fold (±0,0168). Secara statistik ini belum bisa disebut perbaikan nyata.
- Akurasi turun 4,1 poin persen karena v2 lebih sering memprediksi netral.
  Macro-F1 memilih v2, tetapi akurasi bukan metrik pemilihan.
- Grouped CV v2 (0,6003) lebih tinggi dari v1 (0,5904). Artinya v1 lebih
  diuntungkan oleh teks duplikat antar-fold; v2 lebih stabil terhadap duplikat.
- Recall netral naik dua kali lipat (12,7% → 26,1%), tetapi F1 netral masih
  rendah (0,2064). Kelas netral belum terpecahkan.

## 6. Perubahan perilaku pada contoh nyata

Contoh di bawah bukan data uji; hanya teks demonstrasi.

| Teks | v1 | v2 |
| --- | --- | --- |
| “Aplikasi mudah dipakai, jadwal kereta jelas, dan pembayaran tiket cepat.” | positif (0,7327) | positif (0,5695) |
| “Sering gagal saat bayar dan tiket tidak muncul, sangat mengecewakan.” | negatif (0,8918) | negatif (0,7866) |
| “Aplikasinya biasa saja, fiturnya cukup tetapi tampilan sering membingungkan.” | **positif (0,5994)**, netral 0,1702 | **netral (0,5163)**, positif 0,3319 |
| “Rating lima tapi aplikasi sering error dan tidak bisa login” | negatif (0,8795) | negatif (0,8092) |

Dua hal yang terlihat:

1. Kedua model sama-sama membaca teks, bukan rating. Teks “rating lima tapi
   error” diprediksi negatif oleh keduanya.
2. v2 lebih mampu memisahkan ulasan campuran “biasa saja” sebagai netral.
   Inilah perbaikan yang paling relevan dengan keluhan pengguna, meskipun
   angkanya belum kuat secara agregat.

Fitur paling berpengaruh pada v2 juga masuk akal secara bahasa:

- Negatif: `jelek`, `buruk`, `tidak_jelas`, `kecewa`, `sulit`, `parah`, `aneh`.
- Positif: `mudah`, `bantu`, `bagus`, `nyaman`, `layan`, `mantap`, `cepat`.
- Netral: `mudah bantu`, `jaring`, `refresh`, `tidak_compatible`, `maaf`, `tolong`.

## 7. Mengapa perbaikannya kecil

1. **Label tetap berasal dari rating.** Model belajar meniru rating, lalu dinilai
   terhadap rating. Ketika model membaca teks dengan benar tetapi bertentangan
   dengan bintang, model dihitung salah.
2. **Kontradiksi label.** Sebelumnya terukur 322 ulasan berlabel positif memuat
   kata negatif dan 552 ulasan berlabel negatif memuat kata positif. Ada 19 teks
   identik dengan label berbeda.
3. **Netral kabur.** Rating 3 sering berisi keluhan, bukan “biasa saja”. Model
   tidak punya definisi operasional netral yang konsisten.
4. **Data pendek dan duplikatif.** Median hanya ±7 token; 370 baris latih terlibat
   teks duplikat.
5. **Plafon metrik.** Dengan label seperti ini, macro-F1 sekitar 0,60 adalah
   plafon yang wajar. Mengganti algoritma tidak bisa melampaui kualitas label.

## 8. Keputusan

**v2 belum diaktifkan.** `.env` masih menunjuk `models/sentiment_v1.joblib` dan
`models/model_card.json`. Alasan:

- v2 belum punya skor data uji resmi. Skor CV tidak boleh disebut skor uji.
- Kenaikan CV hanya +0,003 dan diimbangi penurunan akurasi −0,041.
- Mengaktifkan v2 menuntut perubahan `.env`, registri model, tes yang mengharapkan
  `linear_svc-v1`, README, dan pemeriksaan konsistensi. Perubahan itu tidak
  sepadan untuk perbaikan yang belum terbukti di data baru.

Pilihan yang tersedia:

| Pilihan | Konsekuensi |
| --- | --- |
| **Pertahankan v1 sebagai model skripsi** (rekomendasi) | Konsisten dengan evaluasi uji yang sudah disegel; v2 menjadi lampiran eksperimen. |
| Aktifkan v2 sebagai model produksi | Perlu ubah `.env`, registri, tes, dan dokumen; harus jujur bahwa v2 belum diuji pada test set. |
| Perbaiki label teks + test set baru | Satu-satunya jalan untuk mengklaim perbaikan nyata; butuh pelabelan manual dan evaluasi sekali di test set baru. |

## 9. Berkas

| Berkas | Isi |
| --- | --- |
| `ml/train_v2.py` | Skrip eksperimen; hanya memuat split latih |
| `models/sentiment_v2.joblib` | Pipeline v2 terlatih |
| `models/model_card_v2.json` | Model card v2; `test_metrics=null` |
| `artifacts/metrics/v2_cv_results.json` | Semua hasil CV, OOF, grouped CV, top features |
| `artifacts/metrics/v2_oof_predictions.csv` | Prediksi OOF 4.965 baris latih |

Menjalankan ulang:

```powershell
.\.venv\Scripts\python.exe ml\train_v2.py --n-jobs 4
```

## 10. Keterbatasan

- Tidak ada skor data uji untuk v2; angka di laporan ini adalah CV/OOF.
- Label masih rating-derived; Cohen's kappa tetap tidak tersedia.
- Kelas netral masih lemah (F1 0,2064); precision hanya 0,1708.
- Hasil hanya berlaku untuk ulasan Access by KAI dalam rentang data terkumpul.
- Perbandingan v1–v2 memakai data latih yang sama; ini bukan bukti v2 lebih baik
  pada data baru.
