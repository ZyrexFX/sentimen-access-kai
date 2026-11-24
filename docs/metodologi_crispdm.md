# Metodologi CRISP-DM — Bahan Bab 3

Dokumen ini adalah rujukan metodologis resmi proyek dan bahan mentah untuk
**Bab 3 (Metodologi Penelitian)**. Isinya memetakan pekerjaan nyata di repositori
ini ke enam fase **CRISP-DM** (*Cross-Industry Standard Process for Data Mining*),
lengkap dengan artefak bukti, keputusan, dan ancaman validitas.

> **Catatan kejujuran metodologis.** Pekerjaan fase 0–3 mengikuti urutan operasional
> PRD. Keputusan memakai CRISP-DM sebagai metodologi penelitian diambil pada
> **2 November 2026**, setelah fase 1–3 selesai. Pemetaan di bawah **tidak mengubah
> aktivitas apa pun**; yang dilakukan adalah menamai dan menata bukti yang sudah ada,
> lalu menutup celah dokumentasi (terutama *Business Understanding*). Pernyataan ini
> sebaiknya tetap ditulis di Bab 3 agar metodologi tidak terkesan disusun surut
> tanpa dasar.

---

## 3.1 Kerangka metodologi

CRISP-DM dipilih karena:

1. **Berorientasi proses, bukan alat.** Tidak terikat library atau platform, cocok
   untuk penelitian terapan dengan scikit-learn.
2. **Dimulai dari pemahaman bisnis.** Proyek ini berangkat dari kebutuhan memahami
   ulasan pengguna, bukan sekadar bereksperimen algoritma.
3. **Memisahkan Modeling dan Evaluation.** Pemisahan ini mendukung aturan penelitian
   bahwa pemilihan model memakai validasi silang, sedangkan data uji hanya untuk
   evaluasi akhir.
4. **Bersifat iteratif.** Siklus dapat kembali ke Data Understanding/Preparation bila
   kualitas data bermasalah — relevan karena label proyek ini berbasis rating.
5. **Umum dipakai pada penelitian analisis sentimen berbahasa Indonesia**, sehingga
   mudah dipertanggungjawabkan saat sidang.

Enam fase CRISP-DM: *Business Understanding*, *Data Understanding*,
*Data Preparation*, *Modeling*, *Evaluation*, *Deployment*.

> Saat menulis Bab 3, klaim umum tentang CRISP-DM (sejarah, kelebihan, perbandingan
> dengan SEMMA/KDD) perlu disertai sitasi pustaka. Dokumen ini hanya mencatat
> penerapan di proyek, bukan tinjauan teori.

### Pemetaan fase PRD ke CRISP-DM

| Fase PRD | Isi PRD | Fase CRISP-DM | Status |
| --- | --- | --- | --- |
| 0 | Persiapan lingkungan, struktur, dependensi | Di luar CRISP-DM (prasyarat teknis) | Selesai |
| 1 | Pengumpulan dan penyaringan ulasan | Data Understanding | Selesai |
| 2 | Pra-pemrosesan, pelabelan, pembagian data | Data Preparation | Selesai (dengan catatan label) |
| 3 | Pelatihan, tuning, evaluasi sekali | Modeling **dan** Evaluation | Selesai (target tidak tercapai) |
| 4 | Back-end API FastAPI | Deployment | Selesai (dengan catatan) |
| 5 | Database MySQL | Deployment | Selesai (dengan catatan) |
| 6 | Front-end React | Deployment | Selesai (dengan catatan) |
| 7 | Pengujian menyeluruh dan dokumentasi | Evaluation (verifikasi) + Deployment (serah terima) | Selesai (dengan catatan) |

Satu fase PRD tidak selalu sama dengan satu fase CRISP-DM. Fase 3 PRD mencakup dua
fase CRISP-DM sekaligus; fase 4–7 PRD adalah rincian fase Deployment.

---

## 3.2 Business Understanding

### 3.2.1 Masalah bisnis

Aplikasi Access by KAI menerima ulasan dalam jumlah besar di Google Play. Rating
agregat tidak cukup untuk pengambilan keputusan karena:

- Rating tinggi dapat menyembunyikan keluhan spesifik. Pada data proyek ini,
  kelas positif (rating 4–5) tetap memuat kata `tidak_bisa` sebanyak **175 kali**.
- Membaca ribuan ulasan satu per satu tidak efisien dan tidak konsisten.
- Tim pengelola membutuhkan ringkasan sentimen per waktu dan per kata kunci untuk
  memprioritaskan perbaikan.

### 3.2.2 Tujuan bisnis

1. Menyediakan ringkasan sentimen ulasan (positif, netral, negatif) secara otomatis.
2. Mempercepat identifikasi keluhan yang sering muncul.
3. Menyediakan sarana analisis mandiri bagi admin melalui aplikasi web, tanpa perlu
   menjalankan skrip.

### 3.2.3 Tujuan data mining

1. Mengklasifikasikan ulasan berbahasa Indonesia ke tiga kelas sentimen.
2. Membandingkan tiga algoritma klasik dengan ekstraksi fitur TF-IDF:
   Multinomial Naive Bayes, LinearSVC, dan Logistic Regression.
3. Memilih model terbaik **hanya** berdasarkan macro-F1 validasi silang.
4. Menghasilkan model yang dapat mengembalikan probabilitas keyakinan untuk API.

### 3.2.4 Kriteria keberhasilan

| Jenis | Kriteria | Target | Status |
| --- | --- | --- | --- |
| Teknis | Macro-F1 data uji | ≥ 0,75 | **Tidak tercapai** (0,6088 terbaik; 0,5635 model terpilih) |
| Teknis | Tiga model dilatih, di-tuning, dan dibandingkan | 3 model | Tercapai |
| Teknis | Metrik, confusion matrix, model card tersimpan | Lengkap | Tercapai |
| Teknis | API mengembalikan label + probabilitas | Berfungsi | Tercapai (fase 4) |
| Bisnis | Admin dapat memprediksi teks tunggal dan massal | Berfungsi | Tercapai (fase 4–6) |
| Bisnis | Dashboard menampilkan distribusi sentimen dan tren | Berfungsi | Tercapai (fase 6) |
| Proses | Seluruh hasil dapat direproduksi (seed, versi, log) | Ada | Tercapai |
| Proses | Data uji dievaluasi satu kali | Terkunci | Tercapai (`final_evaluation_done.json`) |

Kriteria teknis utama tidak terpenuhi. Sesuai aturan PRD, angka tetap dilaporkan
apa adanya disertai analisis penyebab; target tidak diubah setelah melihat hasil.
Pemeriksaan lanjutan menunjukkan bahwa penyebab utamanya adalah kualitas label
berbasis rating, bukan pilihan algoritma: kappa rating vs teks hanya 0,2433,
sedangkan kappa antar-manusia 0,9249; seluruh eksperimen tanpa label baru
berhenti pada macro-F1 sekitar 0,60 dengan F1 netral sekitar 0,20. Relabeling 305
kandidat netral (rating 3) lalu review ketat hanya menyisakan 12 teks netral
(0,26% data latih), sehingga model tetap tidak dapat memprediksi netral. Model v1
(`linear_svc-v1`) ditetapkan sebagai model final. Bukti lengkap ada di
`reports/pilot_label_agreement.md`, `reports/v1_text_pilot_diagnostic.md`,
`reports/v3_cv_experiments.md`, `reports/v3_neutral_reviewed.md`, dan
`reports/final_model_decision.md`.

### 3.2.5 Pengguna sistem

| Peran | Kebutuhan |
| --- | --- |
| Admin/analis | Memasukkan teks, mengunggah CSV, melihat riwayat, dashboard, info model |
| Pengelola aplikasi (pemangku kepentingan) | Ringkasan sentimen untuk prioritas perbaikan |
| Peneliti | Eksperimen yang dapat diulang dan bukti untuk skripsi |

Sistem tidak menyimpan identitas pengulas; hanya teks, rating, tanggal, versi
aplikasi, dan jumlah *helpful*.

### 3.2.6 Ruang lingkup dan batasan

- Satu objek: ulasan Google Play Access by KAI (`com.kai.kaiticketing`), bahasa
  Indonesia.
- Tiga kelas sentimen; pelabelan sarkasme kompleks di luar cakupan.
- Tanpa scraping terjadwal, tanpa deployment cloud, tanpa aplikasi mobile.
- Data uji hanya sekali; tuning hanya pada data latih.
- Perangkat keras pengembangan: RAM 16 GB, GPU 4 GB (IndoBERT tidak dilatih lokal).

---

## 3.3 Data Understanding

### 3.3.1 Sumber dan teknik pengumpulan

- Sumber: Google Play, aplikasi **Access by KAI** oleh PT Kereta Api Indonesia.
- Package id terverifikasi: **`com.kai.kaiticketing`**. Dugaan pada PRD
  (`com.kai.appkaiaccess`) tidak valid (404).
- Alat: `google_play_scraper`, urutan **terbaru**, `lang="id"`, `country="id"`.
- Batas: 10.000 ulasan (50 batch × 200), jeda acak 1–2 detik, maksimal 5 percobaan
  ulang, checkpoint per batch.
- Waktu koleksi: 2 November 2026, 11:28:20–11:30:02.
- Bukti: `data/raw/gplay_raw.csv`, `data/raw/COLLECTION_INFO.md`,
  `reports/phase_1_collect.log`.

### 3.3.2 Penyaringan

| Tahap | Jumlah |
| --- | ---: |
| Ulasan mentah | 10.000 |
| Duplikat `reviewId` | 0 |
| Ulasan kosong | 0 |
| Ulasan < 3 kata | 3.205 |
| Non-Indonesia | 219 |
| Ambigu (dipisah, tidak dibuang diam-diam) | 362 |
| **Lolos** | **6.214** |

Deteksi bahasa memakai `langdetect` dengan `DetectorFactory.seed = 0`. Ulasan
ambigu disimpan di `data/raw/review_ambiguous_lang.csv` untuk transparansi.

### 3.3.3 Karakteristik dataset

| Statistik | Nilai |
| --- | --- |
| Jumlah ulasan | 6.214 |
| Rentang tanggal | 2025-12-21 s.d. 2026-11-01 (±10 bulan) |
| Rata-rata panjang | 17,10 kata |
| Median panjang | 12 kata |
| Panjang maksimum | 96 kata |
| Rata-rata rating | 2,74 |

Distribusi rating: 1 = 2.764 (44,48%), 2 = 517 (8,32%), 3 = 524 (8,43%),
4 = 374 (6,02%), 5 = 2.035 (32,75%). Grafik: `docs/figures/fig-01_distribusi-rating.png`.

### 3.3.4 Temuan kualitas data

1. **Bias pengambilan sampel.** Data adalah 10.000 ulasan **terbaru**, bukan sampel
   acak seluruh riwayat. Rata-rata rating data (2,74) jauh di bawah skor aplikasi
   saat koleksi (4,80). Dataset karena itu menggambarkan keluhan terkini, bukan
   populasi seluruh ulasan. Ini keterbatasan *external validity*.
2. **Banyak ulasan sangat pendek.** 3.205 dari 10.000 (32%) kurang dari 3 kata dan
   dibuang. Ulasan pendek juga menjadi penyebab 26,3% kesalahan model.
3. **Deteksi bahasa tidak andal pada teks pendek.** 362 ulasan masuk daftar ambigu;
   beberapa jelas berbahasa Indonesia (mis. "aplikasi paling tolol"). Data ini tidak
   dipakai sampai diperiksa manual.
4. **Rating tidak identik dengan sentimen.** Ditemukan pada analisis kesalahan fase 3:
   ulasan seperti "aplikasi jelek aneh" berlabel positif karena rating 4–5.
5. **Ketidakseimbangan kelas.** Setelah pelabelan: negatif 3.281 (52,86%),
   positif 2.403 (38,71%), netral 523 (8,43%); rasio 6,27 : 1.

---

## 3.4 Data Preparation

### 3.4.1 Seleksi dan pembersihan teks

Satu sumber fungsi: `core/preprocess.py`, dipakai identik oleh pelatihan dan API.
Urutan: lowercase → buang URL/mention/hashtag/emoji/angka/tanda baca → normalisasi
huruf berulang → normalisasi slang → gabung negasi (`tidak bisa` → `tidak_bisa`) →
hapus stopword (kecuali kata negasi) → stemming Sastrawi dengan cache.

Kamus slang: 15.006 baris sumber (Colloquial Indonesian Lexicon) + 77 istilah
aplikasi → **4.365 mapping unik** di `data/lexicon/slang_id.csv`.

Pengujian: **9/9 tes unit lulus** (`tests/test_preprocess.py`,
`reports/phase_2_pytest.log`).

### 3.4.2 Pelabelan

Aturan tiga kelas: positif, netral, negatif. Jalur utama PRD adalah pelabelan manual
oleh pengguna; jalur cadangan adalah label dari rating (1–2 negatif, 3 netral,
4–5 positif).

**Yang benar-benar dipakai:** jalur cadangan, atas persetujuan eksplisit pengguna
karena pelabelan manual tidak memungkinkan. Label ditandai
`label_source=rating_fallback`, bukan label manual.

Konsekuensi metodologis:

- Cohen's kappa **tidak dapat dihitung** (tidak ada label manual/pembanding).
- Validitas konstruk menurun: model belajar meniru rating, bukan sentimen yang
  diverifikasi manusia.
- 7 ulasan menjadi kosong setelah pembersihan dan dikeluarkan → **6.207** ulasan
  berlabel final.

### 3.4.3 Pembagian data

`train_test_split(test_size=0.20, stratify=label, random_state=42)` dilakukan
sebelum pelatihan, disimpan di `data/splits/split_ids.csv`.

| Bagian | Jumlah | positif | netral | negatif |
| --- | ---: | ---: | ---: | ---: |
| Latih | 4.965 | 1.922 | 418 | 2.625 |
| Uji | 1.242 | 481 | 105 | 656 |

Pembagian bersifat tetap agar IndoBERT (opsional) memakai data yang persis sama.

---

## 3.5 Modeling

### 3.5.1 Teknik yang dibandingkan

| Model | Peran | Hiperparameter |
| --- | --- | --- |
| Multinomial Naive Bayes | Baseline probabilistik | `alpha` 0,1–2,0 |
| LinearSVC | SVM linear, kuat untuk teks | `C` 0,1/1/10, `class_weight` |
| Logistic Regression | Baseline linear probabilistik | `C`, `class_weight`, `max_iter=1000` |

Ekstraksi fitur: `TfidfVectorizer` dengan `ngram_range` (1,1)/(1,2), `min_df` 2/3/5,
`max_features` 5.000/10.000/20.000. Vectorizer dan klasifier berada dalam satu
`Pipeline` agar TF-IDF di-fit ulang di setiap fold — mencegah kebocoran.

### 3.5.2 Desain eksperimen

- `GridSearchCV`, 5-fold `StratifiedKFold(shuffle=True, random_state=42)`,
  `scoring="f1_macro"`.
- Hanya data latih (4.965) yang dipakai.
- Kandidat: 90 (NB), 108 (LinearSVC), 108 (Logistic Regression).
- Pemilihan model: skor CV tertinggi, bukan skor data uji.

### 3.5.3 Penanganan ketidakseimbangan

`class_weight='balanced'` sebagai cara utama, sesuai PRD. SMOTE tidak dipakai:
opsional, dan menambah kompleksitas tanpa jaminan pada teks TF-IDF yang sangat
jarang. Dampaknya dilaporkan jujur: kelas netral tetap gagal terdeteksi.

### 3.5.4 Kalibrasi

LinearSVC tidak punya `predict_proba`. Model terbaik dibungkus
`CalibratedClassifierCV(cv=5, method="sigmoid")` agar API dapat mengembalikan
probabilitas. Kalibrasi menambah 0,42 detik dan tidak mengubah prediksi kelas.

### 3.5.5 Hasil

| Model | CV macro-F1 | ± |
| --- | ---: | ---: |
| MultinomialNB | 0,5616 | 0,0073 |
| **LinearSVC** | **0,6001** | 0,0129 |
| Logistic Regression | 0,5993 | 0,0160 |

Hiperparameter terpilih LinearSVC: `C=0.1`, `class_weight='balanced'`,
ngram (1,2), `min_df=5`, `max_features=5000`. Kosakata efektif hanya
**1.813 fitur**, sehingga batas `max_features` tidak pernah terpakai.

Selisih LinearSVC dan Logistic Regression hanya 0,0008 — di bawah simpangan baku
fold. Keduanya secara statistik setara; LinearSVC dipilih karena skor CV tertinggi.

Catatan proses: `max_iter` LinearSVC dinaikkan 1000 → 5000 untuk menghilangkan
`ConvergenceWarning` liblinear. Dilakukan sebelum data uji disentuh dan tidak
mengubah skor CV.

---

## 3.6 Evaluation

### 3.6.1 Protokol

- Data uji 1.242 ulasan dievaluasi **satu kali** oleh `ml/evaluate.py`.
- Setelah evaluasi, `artifacts/metrics/final_evaluation_done.json` ditulis dan skrip
  menolak dijalankan ulang tanpa `--force`.
- Model **tidak** diubah setelah melihat skor uji.

### 3.6.2 Hasil

| Model | Akurasi | Macro-F1 | Weighted-F1 | F1 netral |
| --- | ---: | ---: | ---: | ---: |
| MultinomialNB | 0,8108 | 0,5693 | 0,7759 | 0,0187 |
| **LinearSVC (terpilih)** | **0,8100** | **0,5635** | 0,7741 | **0,0000** |
| Logistic Regression | 0,7480 | 0,6088 | 0,7613 | 0,1908 |

Confusion matrix dan grafik: `artifacts/figures/`, salinan aset skripsi di
`docs/figures/`.

### 3.6.3 Analisis kesalahan

236 dari 1.242 ulasan (19,0%) salah. Sebaran dugaan penyebab: negasi 127 (53,8%),
ulasan singkat 62 (26,3%), label rating tidak sesuai isi 22 (9,3%), ambiguitas 13
(5,5%), sarkasme/campuran 12 (5,1%). Tabel 30 baris ada di `reports/phase_3.md`;
236 baris di `artifacts/metrics/error_analysis_linear_svc.csv`.

### 3.6.4 Evaluasi terhadap tujuan bisnis

| Tujuan | Hasil |
| --- | --- |
| Klasifikasi otomatis 3 kelas | Berjalan, tetapi kelas netral tidak pernah diprediksi |
| Ringkasan sentimen untuk admin | Dashboard Fase 6 menampilkan distribusi, tren bulanan, kata terbanyak, dan tabel rincian |
| Identifikasi keluhan | Positif vs negatif cukup baik (F1 ±0,845); netral gagal |
| Transparansi hasil | Metrik, error, fitur, dan keterbatasan terdokumentasi |

### 3.6.5 Ancaman validitas

| Jenis | Ancaman | Status |
| --- | --- | --- |
| Konstruk | Label dari rating, bukan verifikasi isi teks | **Tinggi**; kappa tidak ada |
| Internal | Kebocoran data | Dikendalikan: pipeline di dalam CV, split tetap |
| Internal | Ketidakpastian pemilihan model | Selisih CV 0,0008 < noise; diakui di laporan |
| Eksternal | Satu aplikasi, 10 bulan, 10.000 ulasan terbaru | Dibatasi; bukan populasi umum |
| Eksternal | Hanya bahasa Indonesia, hanya Google Play | Dibatasi |
| Reliabilitas | Tidak ada labeler kedua | Kappa tidak terukur |
| Statistik | Kelas netral hanya 105 ulasan uji | F1 tidak stabil; interval kepercayaan tidak dilaporkan |

---

## 3.7 Deployment (berjalan)

Deployment pada CRISP-DM mencakup penyajian model ke pengguna, bukan hanya unggah
berkas. Status per fase PRD:

1. **Back-end FastAPI** (`backend/app/`) — **selesai**. Model
   `sentiment_v1.joblib` dimuat sekali saat start; endpoint memakai
   `core.preprocess.clean_text` yang sama dan mengembalikan label, probabilitas,
   teks bersih, serta versi model. 34 tes API dan 43 tes proyek lulus.
2. **MySQL 8** (`sentimen_kai`, `utf8mb4`) — **selesai dengan catatan**. Skema
   `db/schema.sql` (4 tabel: `users`, `models`, `reviews`, `predictions`) dipasang
   di MySQL 8.0.36; 6.207 ulasan diimpor; uji asap API terhadap MySQL lulus.
   Catatan: instance lokal non-service dan workaround datadir dijelaskan di
   `reports/phase_5.md` bagian 6.
3. **Front-end React** (`frontend/`) — **selesai dengan catatan**. Tujuh rute
   (prediksi publik, login, dashboard, ulasan, riwayat, prediksi massal, model)
   memakai React 18, Vite, axios, dan Recharts. Rute admin dijaga token JWT;
   dashboard menampilkan distribusi, tren, dan kata terbanyak; halaman ulasan
   mendukung pencarian/filter/paginasi; prediksi massal menerima CSV dan
   mengunduh hasil; halaman model menampilkan metrik serta keterbatasan.
   Uji end-to-end 11/11 lulus pada sistem nyata; 9 tangkapan layar tersimpan di
   `docs/figures/phase6-*.png`. Catatan: target macro-F1 tetap tidak tercapai
   (0,5635) dan ditampilkan apa adanya, token disimpan di `localStorage`, uji
   baru mencakup Edge/Chromium, dan konfigurasi produksi belum disiapkan.
4. **Pengujian menyeluruh** — **selesai** (Fase 7): 43/43 tes unit+API,
   20/20 skenario *black-box* pada MySQL + API nyata, 11/11 regresi UI,
   7/7 pemeriksaan statis README, 6/6 langkah lingkungan bersih, dan 20/20
   pemeriksaan konsistensi model/dokumen/MySQL. Catatan: target macro-F1 tetap
   tidak tercapai (0,5635), uji UI baru satu peramban, dan uji beban/aksesibilitas
   formal tidak termasuk.
5. **Pemeliharaan**: model berversi di tabel `models`, `/api/health` melaporkan
   status model, dan pelatihan ulang dilakukan manual bila data bertambah.
   Scraping terjadwal berada di luar cakupan.

Kriteria deployment untuk back-end, basis data, dan front-end sudah dievaluasi;
ketiganya dinyatakan lulus dengan catatan. Kriteria pengujian menyeluruh sudah
dipenuhi pada Fase 7 dan dinyatakan **LULUS DENGAN CATATAN** (lihat
`reports/phase_7.md`).

---

## 3.8 Iterasi dan posisi penelitian

CRISP-DM bersifat iteratif. Penelitian ini dijalankan **satu siklus (single-pass)**
dengan alasan:

1. Data uji sudah dipakai sekali; mengulang evaluasi pada data yang sama akan
   mencemari hasil.
2. Pelabelan manual tidak tersedia, sehingga jalur perbaikan utama (memverifikasi
   label) tidak dapat ditempuh dalam batas waktu penelitian.
3. Temuan fase Evaluation (label bising, netral gagal) dicatat sebagai keterbatasan
   dan rekomendasi, bukan diputar kembali menjadi eksperimen baru.

Bila penelitian dilanjutkan, iterasi yang sah memerlukan **data uji baru** (misalnya
tambahan ulasan setelah tanggal koleksi) atau protokol validasi berlapis. Ini perlu
ditulis di Bab 3 agar sifat satu siklus tidak dianggap kelalaian.

---

## 3.9 Indeks artefak per fase (untuk lampiran)

| Fase CRISP-DM | Artefak utama |
| --- | --- |
| Business Understanding | Dokumen ini bagian 3.2; PRD §1–3 (kriteria, ruang lingkup) |
| Data Understanding | `reports/phase_1.md`, `artifacts/metrics/phase1_dataset_stats.json`, `docs/figures/fig-01_distribusi-rating.png`, `data/raw/COLLECTION_INFO.md` |
| Data Preparation | `core/preprocess.py`, `data/lexicon/slang_id.csv`, `tests/test_preprocess.py`, `reports/phase_2.md`, `artifacts/metrics/phase2_*.json`, `data/splits/split_ids.csv` |
| Modeling | `ml/train.py`, `artifacts/metrics/cv_*.json`, `models/candidates/*.joblib`, `models/model_card.json` |
| Evaluation | `ml/evaluate.py`, `artifacts/metrics/{model_comparison,*.json,error_analysis_*,top_features}`, `reports/phase_3.md`, `docs/figures/fig-02*`, `fig-03*` |
| Deployment | `backend/app/`, `db/schema.sql`, `db/ERD.png`, `db/README.md`, `scripts/import_reviews.py`, `scripts/mysql_local.ps1`, `frontend/`, `frontend/scripts/ui_smoke.mjs`, `reports/phase_4..7.md`, `scripts/run_blackbox.py`, `scripts/verify_readme.py`, `scripts/verify_clean_env.py`, `scripts/check_consistency.py`, `artifacts/metrics/phase7_*.json` |
| Keputusan & kronologi | `docs/experiment_log.md` |

---

## 3.10 Kalimat kunci untuk Bab 3

Beberapa rumusan yang sudah sesuai fakta dan bisa dipakai/diadaptasi:

- "Penelitian ini menggunakan CRISP-DM sebagai kerangka metodologi karena prosesnya
  dimulai dari pemahaman kebutuhan bisnis dan berakhir pada penyajian model kepada
  pengguna, serta memisahkan pemodelan dari evaluasi."
- "Pemilihan model dilakukan hanya berdasarkan macro-F1 pada validasi silang 5-fold;
  data uji 1.242 ulasan dievaluasi satu kali dan tidak dipakai untuk mengubah
  keputusan model."
- "Label penelitian ini diturunkan dari rating pengguna (1–2 negatif, 3 netral,
  4–5 positif) atas persetujuan eksplisit, sehingga Cohen's kappa tidak dapat
  dihitung. Konsekuensinya, metrik mengukur kesesuaian dengan rating, bukan
  sentimen yang diverifikasi manusia."
- "Target macro-F1 0,75 tidak tercapai; nilai tertinggi 0,6088 (Logistic Regression)
  dan 0,5635 pada model terpilih. Penyebab utama adalah kebisingan label berbasis
  rating dan kelas netral yang kecil serta ambigu."
- "Pemeriksaan kualitas label pada 300 ulasan menghasilkan kappa rating vs teks
  0,2433, jauh di bawah kappa antar-manusia 0,9249; 94 dari 104 ulasan rating 3
  ternyata bermakna negatif. Karena itu model final v1 dipertahankan dan target
  0,75 dilaporkan tidak tercapai tanpa mengubah data uji."
- "Eksperimen tanpa label baru (threshold tuning, two-stage, fitur kata+karakter,
  sampai nested cross-validation) berhenti pada macro-F1 0,6032 ± 0,0150 dengan
  F1 netral 0,1980 ± 0,0377. Plafon ini menunjukkan bahwa perbaikan berikutnya
  harus berupa pelabelan ulang teks, bukan pergantian algoritma."
- "Relabeling 305 kandidat netral dari rating 3 menghasilkan 290 negatif, 12
  netral, dan 3 positif setelah review ketat. Dengan hanya 12 contoh netral
  (0,26% data latih), model tetap tidak memprediksi netral; ini menunjukkan bahwa
  definisi dan kelangkaan netral, bukan algoritma, adalah hambatan utama target
  macro-F1 0,75."
