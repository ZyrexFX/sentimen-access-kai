# Tanya-Jawab Persiapan Bimbingan Skripsi

Dokumen ini berisi pertanyaan yang paling mungkin muncul dari dosen pembimbing
beserta jawaban singkat dan detail pendukungnya. Semua angka diambil dari
artefak proyek (`models/model_card.json`, `artifacts/metrics/`, laporan fase),
bukan perkiraan.

---

## 0. Jawaban 60 detik

> Penelitian ini membangun sistem analisis sentimen ulasan berbahasa Indonesia
> untuk aplikasi **Access by KAI** ke tiga kelas: positif, netral, dan negatif.
> Data diambil dari Google Play dengan `google-play-scraper`, dibersihkan dengan
> pra-pemrosesan bahasa Indonesia (Sastrawi, kamus slang, penanganan negasi),
> lalu direpresentasikan dengan **TF-IDF** dan diklasifikasikan dengan
> **LinearSVC**. Model dipilih lewat **5-fold cross-validation** dan dievaluasi
> **sekali** pada 1.242 data uji tersegel. Hasil resminya: **akurasi 0,8100;
> macro-F1 0,5635; F1 netral 0,0000**. Target PRD macro-F1 ≥ 0,75 tidak
> tercapai. Penyebab utamanya bukan algoritma, tetapi **label netral berbasis
> rating 3 yang sebagian besar isinya negatif** dan **kelangkaan contoh netral
> yang benar-benar bersih**. Sistemnya sendiri sudah berjalan: API FastAPI,
> front-end React, database MySQL, autentikasi admin, prediksi tunggal dan
> batch, riwayat, serta dashboard statistik.

---

## 1. Identitas penelitian

| Pertanyaan | Jawaban |
| --- | --- |
| Judul/topik | Analisis sentimen ulasan aplikasi Access by KAI |
| Objek | Ulasan Google Play aplikasi Access by KAI |
| Package ID | `com.kai.kaiticketing` |
| Pengembang | PT Kereta Api Indonesia |
| Bahasa teks | Indonesia |
| Jumlah kelas | 3: positif, netral, negatif |
| Metodologi | CRISP-DM |
| Jenis penelitian | Terapan/eksperimental, membangun sistem + evaluasi model |
| Model final | `linear_svc-v1` |
| Target PRD | Macro-F1 ≥ 0,75 |
| Hasil resmi | Macro-F1 0,5635 (target tidak tercapai) |

---

## 2. Pertanyaan tentang masalah dan tujuan

### Q: Apa masalah yang diselesaikan?
**Singkat:** Ulasan Access by KAI sangat banyak, sehingga sulit dibaca manual.
Sistem ini mengklasifikasikan sentimen ulasan secara otomatis agar keluhan dan
pujian bisa dipantau.

**Detail:** Masalahnya bukan hanya “membuat classifier”, tetapi juga
menghasilkan sistem yang bisa dipakai: prediksi teks baru, prediksi batch,
riwayat, dan statistik. Karena itu penelitian mencakup pipeline data, model,
API, dan antarmuka.

### Q: Apa tujuan penelitian?
**Singkat:** Membangun dan mengevaluasi sistem analisis sentimen tiga kelas
untuk ulasan Access by KAI, serta mengukur sejauh mana target macro-F1 0,75
dapat dicapai.

**Detail:** Tujuan teknis: pipeline reproducible, model terpilih lewat CV,
evaluasi sekali pada test set tersegel, dan sistem web yang berfungsi. Tujuan
ilmiah: mengukur kualitas label dan menjelaskan penyebab jika target tidak
tercapai.

### Q: Apa kontribusi penelitian?
**Singkat:** (1) sistem analisis sentimen ujung-ke-ujung untuk Access by KAI;
(2) evaluasi empiris kualitas label rating vs isi teks; (3) bukti bahwa kelas
netral adalah hambatan utama, bukan pilihan algoritma.

**Detail:** Kontribusi bukan “model baru”. Kontribusi ada pada penerapan,
evaluasi yang jujur, dan temuan bahwa label turunan rating tidak setara dengan
sentimen teks. Ini berguna untuk penelitian berikutnya yang ingin memakai
label manual.

### Q: Apa batasan penelitian?
**Singkat:** Satu aplikasi, satu bahasa, satu periode data, label utama dari
rating, dan netral sangat langka.

**Detail:** Keterbatasan lain: ulasan sarkastik/campuran, emoji dibuang,
duplikat teks tidak sepenuhnya dikelompokkan saat split resmi, dan model tidak
di-retrain otomatis. Semua keterbatasan dilaporkan, bukan disembunyikan.

---

## 3. Pertanyaan tentang data

### Q: Data diambil dari mana?
**Singkat:** Google Play Store, aplikasi Access by KAI, memakai
`google-play-scraper`.

**Detail:** Package ID diverifikasi `com.kai.kaiticketing` dan pengembang
“PT. Kereta Api Indonesia”. Pengambilan memakai `lang="id"`, `country="id"`,
urut terbaru, dengan jeda acak 1–2 detik dan checkpoint agar bisa dilanjutkan.

### Q: Berapa jumlah datanya?
**Singkat:** 10.000 ulasan mentah; setelah deduplikasi dan penyaringan menjadi
6.214; dataset berlabel 6.207; split 4.965 latih dan 1.242 uji.

**Detail:** Penyaringan membuang ulasan kosong, kurang dari 3 kata,
non-Indonesia, dan bahasa ambigu. Dari 10.000, sebanyak 3.205 dibuang karena
terlalu pendek, 219 karena non-Indonesia, dan 362 karena bahasa ambigu;
sisanya 6.214. Dari jumlah itu, 6.207 masuk ke dataset berlabel yang dipakai
(selisih 7 baris tersaring saat validasi label/import).

### Q: Apa saja kolom yang disimpan?
**Singkat:** `reviewId`, `content`, `score`, `at`, `thumbsUpCount`,
`appVersion`.

**Detail:** Tidak ada nama, email, atau identitas pengulas. Ini keputusan
privasi: data publik tetap diambil tanpa identitas.

### Q: Bagaimana distribusi rating dan label?
**Singkat:** Rating: 1=2.764, 2=517, 3=524, 4=374, 5=2.035. Label: negatif
3.281, positif 2.403, netral 523.

**Detail:** Distribusi tidak seimbang; negatif mendominasi. Ini alasan memakai
`class_weight="balanced"` dan macro-F1, bukan accuracy saja.

### Q: Berapa rentang waktu data?
**Singkat:** 21 Desember 2025 sampai 1 November 2026 (rentang data yang
terkumpul).

**Detail:** Karena ulasan aplikasi berubah dari waktu ke waktu, model ini
mencerminkan kondisi pada rentang tersebut, bukan kondisi selamanya.

### Q: Bagaimana pembagian train/test?
**Singkat:** 80/20, stratified by label, `random_state=42`: 4.965 latih dan
1.242 uji. ID split disimpan di `data/splits/split_ids.csv`.

**Detail:** Stratified berarti proporsi kelas di train dan test dijaga.
Test set dievaluasi sekali dan ditandai di
`artifacts/metrics/final_evaluation_done.json`; `ml/evaluate.py` menolak
dijalankan ulang tanpa `--force`.

### Q: Apakah ada duplikat teks?
**Singkat:** Ada. Setelah normalisasi, 259 baris latih duplikat dan 89 dari
1.242 baris uji (7,2%) teksnya juga muncul di latih.

**Detail:** Ini keterbatasan validitas. Split resmi dibuat per `id`, bukan per
teks, sehingga duplikat bisa melintasi train/test. Eksperimen lanjutan memakai
`StratifiedGroupKFold` dengan grup teks untuk mengurangi kebocoran. Untuk
perbaikan, split seharusnya dibuat group-aware sejak awal dan test set baru
disegel.

### Q: Apakah data uji pernah dipakai untuk tuning?
**Singkat:** Tidak. Tuning hanya pada data latih dengan 5-fold CV. Data uji
dipakai sekali oleh `ml/evaluate.py`.

**Detail:** v2 dan v3 adalah eksperimen terpisah yang tidak memuat test set
resmi. Ini penting untuk menghindari data snooping.

---

## 4. Pertanyaan tentang labeling

### Q: Labelnya dari mana?
**Singkat:** Label utama berasal dari rating: 1–2 negatif, 3 netral, 4–5
positif (`rating_fallback`). Ini bukan label manual seluruh dataset.

**Detail:** Model card mencatat `label_source: rating_fallback` dan
`manual_labeling: false`. Pelabelan manual 300 ulasan dilakukan sebagai pilot
diagnostik, bukan untuk melatih model final.

### Q: Kenapa tidak melabeli manual semua data?
**Singkat:** 6.207 ulasan terlalu banyak untuk dilabeli manual dalam lingkup
waktu skripsi; rating dipakai sebagai jalur cadangan yang didokumentasikan.

**Detail:** PRD menyediakan jalur cadangan rating dengan persetujuan. Keterbatasan
ini diakui, dan kualitasnya diukur lewat pilot 300 ulasan.

### Q: Seberapa cocok label rating dengan isi teks?
**Singkat:** Hanya **49,33%** cocok; Cohen's kappa **0,2433** (rendah).

**Detail:** Pada pilot 300, 94 dari 104 ulasan rating 3 ternyata negatif menurut
teks. Artinya “bintang 3 = netral” tidak valid untuk sebagian besar kasus.

### Q: Kalau kappa rendah, kenapa model tetap dilatih?
**Singkat:** Karena rating adalah label yang tersedia untuk seluruh data.
Kualitasnya diukur dan dilaporkan sebagai keterbatasan; model tetap dievaluasi
secara jujur pada label yang sama.

**Detail:** Penelitian tidak mengklaim label rating sempurna. Justru temuan
kappa rendah menjadi salah satu kontribusi: label rating bukan pengganti label
sentimen teks.

### Q: Apakah ada uji reliabilitas manusia?
**Singkat:** Ada. 60 ulasan dilabeli dua orang; agreement **95,00%**, Cohen's
kappa **0,9249** (sangat baik).

**Detail:** Ini menunjukkan tugas pelabelan teks bisa konsisten jika dilakukan
manusia. Kontrasnya dengan kappa rating vs teks 0,2433 menunjukkan masalahnya
ada pada definisi label rating, bukan pada ketidakmampuan manusia menilai teks.

### Q: Apa itu Cohen's kappa?
**Singkat:** Ukuran kesepakatan yang mengoreksi kebetulan. 1 = sempurna,
0 = sama dengan kebetulan.

**Detail:** Kappa 0,2433 tergolong *fair*; 0,9249 tergolong *almost perfect*.
Ini angka penting untuk menjelaskan kualitas label.

### Q: Apakah label netral dari rating 3 bisa diperbaiki?
**Singkat:** Sudah dicoba: 305 kandidat rating 3 dilabeli ulang berdasarkan
teks. Hasilnya 290 negatif, 12 netral, 3 positif.

**Detail:** Setelah 37 label netral direview ulang, hasilnya 24 negatif,
1 positif, 12 tetap netral. Namun pemeriksaan lebih ketat menunjukkan 8 dari 12
masih memuat keluhan eksplisit; yang benar-benar tanpa polaritas hanya sekitar
3–4. Ini memperkuat kesimpulan bahwa netral sangat langka.

### Q: Kalau semua rating 3 dijadikan netral, apakah akurasi naik?
**Singkat:** Tidak. Itu justru skema v1 yang sudah ada: akurasi 0,8100,
macro-F1 0,5635, F1 netral 0.

**Detail:** Model tetap tidak memprediksi netral karena teks rating 3 sebagian
besar negatif. Memaksa prediksi netral menurunkan akurasi: Logistic Regression
mendapat F1 netral 0,1908 tetapi akurasinya turun ke 0,7480.

### Q: Apakah netral sebaiknya didefinisikan lebih ketat, misalnya hanya pertanyaan?
**Singkat:** Tidak menolong. Dari 305 kandidat, 40 mengandung tanda tanya;
39 di antaranya negatif dan 1 berlabel netral tetapi isinya “sudah tidak bisa”.
Praktis tidak ada netral murni berbentuk pertanyaan.

**Detail:** Definisi yang lebih ketat mengurangi contoh netral, sedangkan
model justru membutuhkan lebih banyak contoh netral. Yang dibutuhkan adalah
definisi yang lebih luas dan data yang cukup, bukan lebih sempit.

---

## 5. Pertanyaan tentang pra-pemrosesan

### Q: Apa langkah pra-pemrosesan?
**Singkat:** Tujuh langkah: lowercase; hapus URL/mention/hashtag/emoji/angka/
tanda baca; normalisasi huruf berulang; normalisasi slang; gabungkan negasi;
hapus stopword; stemming Sastrawi.

**Detail:** Semua langkah ada di `core/preprocess.py` dan dipakai baik oleh
pelatihan maupun API, sehingga teks saat prediksi diperlakukan sama seperti
saat training.

### Q: Kenapa negasi dipertahankan?
**Singkat:** Karena “bisa” dan “tidak bisa” memiliki polaritas berbeda.
Negasi digabung dengan kata berikutnya, misalnya `tidak_bisa`.

**Detail:** Stopword Sastrawi membuang banyak kata, tetapi kata negasi
(`tidak`, `bukan`, `belum`, `jangan`, `kurang`, `tanpa`) dikecualikan agar tidak
hilang.

### Q: Kenapa memakai Sastrawi?
**Singkat:** Sastrawi adalah stemmer dan stopword remover untuk bahasa
Indonesia; membantu menyatukan bentuk kata.

**Detail:** Contoh: “membeli”, “pembelian”, “beli” disatukan. Ini mengurangi
dimensi fitur dan membantu generalisasi.

### Q: Bagaimana menangani slang?
**Singkat:** Memakai kamus slang Indonesia (`data/lexicon/slang_id.csv`) yang
dibangun dari kamus colloquial; “gk” → “tidak”, “gbs” → “tidak bisa”, dan
sebagainya.

**Detail:** Normalisasi dilakukan sebelum negasi dan stemming. Kamus bisa
diperbarui; cache pra-pemrosesan memakai sidik jari kamus agar tidak memakai
cache lama.

### Q: Bagaimana menangani emoji?
**Singkat:** Emoji dihapus. Ini keterbatasan karena emoji kadang membawa
sentimen.

**Detail:** Untuk penelitian lanjutan, emoji bisa diubah menjadi token sentimen
(misalnya `😭` → `sedih`) daripada dibuang.

### Q: Bagaimana menangani sarkasme?
**Singkat:** Tidak ada penanganan khusus; ini keterbatasan.

**Detail:** Sarkasme sulit bagi model bag-of-words. Pendekatan lanjutan bisa
memakai transformer atau fitur konteks, tetapi membutuhkan data berlabel lebih
banyak.

---

## 6. Pertanyaan tentang model dan algoritma

### Q: Algoritma apa yang dipakai?
**Singkat:** **LinearSVC**, yaitu Support Vector Machine linear untuk
klasifikasi. Fiturnya **TF-IDF** unigram dan bigram.

**Detail:** Pipeline: `TfidfVectorizer(ngram_range=(1,2), min_df=5,
max_features=5000)` → `CalibratedClassifierCV(LinearSVC(C=0.1,
class_weight="balanced", max_iter=5000), cv=5, method="sigmoid")`.
LinearSVC dipilih karena memberi macro-F1 CV tertinggi di antara kandidat.

### Q: Apa itu TF-IDF?
**Singkat:** Representasi teks menjadi vektor angka: TF = frekuensi kata,
IDF = seberapa langka kata itu di seluruh dokumen. Kata yang sering muncul di
sedikit dokumen dianggap informatif.

**Detail:** Unigram menangkap kata tunggal; bigram menangkap frasa seperti
“tidak bisa” atau “pelayanan bagus”. `min_df=5` membuang kata yang terlalu
langka; `max_features=5000` membatasi dimensi agar model ringan.

### Q: Apa itu LinearSVC?
**Singkat:** SVM linear yang mencari hyperplane pemisah antar kelas dengan
margin maksimal. Untuk teks berdimensi tinggi, model linear sering kuat dan
cepat.

**Detail:** `C=0.1` mengatur trade-off margin vs kesalahan; nilai kecil membuat
regularisasi lebih kuat. `class_weight="balanced"` memberi bobot lebih pada
kelas minoritas (netral).

### Q: Kalau LinearSVC tidak punya probabilitas, bagaimana dapat confidence?
**Singkat:** Model dibungkus `CalibratedClassifierCV` dengan kalibrasi sigmoid
(Platt scaling), 5-fold, sehingga punya `predict_proba`.

**Detail:** Confidence = probabilitas tertinggi. Ini bukan jaminan kebenaran;
hanya estimasi terkalibrasi.

### Q: Model apa yang dipakai akhirnya?
**Singkat:** `linear_svc-v1`, tersimpan di `models/sentiment_v1.joblib`
(sekitar 0,27 MB), dengan model card `models/model_card.json`.

**Detail:** Model ini yang aktif di API (`.env`:
`MODEL_PATH=models/sentiment_v1.joblib`). v2 dan v3 tidak diaktifkan.

### Q: Kenapa memilih LinearSVC, bukan Logistic Regression?
**Singkat:** Karena aturan pemilihan adalah **macro-F1 CV pada data latih**:
LinearSVC 0,6001 ± 0,0129; Logistic Regression 0,5993 ± 0,0160. Selisihnya
sangat kecil, tetapi LinearSVC unggul tipis.

**Detail:** Pada data uji, Logistic Regression kebetulan lebih tinggi
(0,6088 vs 0,5635), tetapi memilih model berdasarkan data uji setelah melihat
hasil adalah *data snooping*. Karena itu v1 dipertahankan dan LogReg dilaporkan
sebagai pembanding.

### Q: Kenapa tidak memakai IndoBERT atau deep learning?
**Singkat:** Karena fokus penelitian adalah pipeline dan kualitas label, bukan
arsitektur terbaru. Dataset sekitar 6.200 ulasan dengan label berisik belum
ideal untuk transformer, dan tidak ada GPU.

**Detail:** Model linear + TF-IDF adalah baseline yang kuat, cepat, dan
interpretable untuk teks pendek. Eksperimen Random Forest (non-linear) juga
tidak lebih baik (CV 0,5504–0,5684), menunjukkan hambatannya bukan linearitas.
IndoBERT tetap mungkin sebagai *future work*, tetapi membutuhkan label bersih
dan test set baru; belum diuji di penelitian ini, jadi tidak diklaim lebih baik
atau lebih buruk.

### Q: Berapa kandidat model yang dibandingkan?
**Singkat:** Tiga: Multinomial Naive Bayes, LinearSVC, dan Logistic Regression.
Total 90 + 108 + 108 kombinasi hyperparameter, masing-masing 5-fold CV.

**Detail:** Grid meliputi n-gram, `min_df`, `max_features`, alpha/C, dan
`class_weight`. Skor pemilihan: macro-F1.

### Q: Berapa lama training dan inference?
**Singkat:** Model terpilih: fit sekitar 30,5 detik, kalibrasi 0,4 detik.
Inference sekitar 0,17 ms per ulasan pada pengukuran batch data uji.

**Detail:** Angka ini dari `artifacts/metrics/linear_svc.json`. Waktu grid
search total lebih lama karena 306 kombinasi, tetapi masih wajar untuk CPU.

### Q: Apakah model interpretable?
**Singkat:** Ya. Karena linear, bobot fitur bisa dilihat; proyek menyimpan
`artifacts/metrics/top_features.json` dan analisis kesalahan.

**Detail:** Ini kelebihan model linear dibanding transformer untuk kebutuhan
penjelasan di skripsi.

### Q: Apakah model bisa memprediksi teks baru?
**Singkat:** Ya, lewat `POST /api/predict`. Teks dibersihkan dengan
`clean_text`, lalu diprediksi; respons berisi label, confidence, probabilitas,
dan teks bersih.

**Detail:** Batas input 3–1.000 karakter. Prediksi dicatat ke database.

---

## 7. Pertanyaan tentang evaluasi

### Q: Metrik apa yang dipakai?
**Singkat:** Accuracy, macro-F1, weighted-F1, precision/recall/F1 per kelas,
dan confusion matrix. Metrik utama: **macro-F1** sesuai PRD.

**Detail:** Macro-F1 memberi bobot sama untuk setiap kelas, sehingga kelas
netral yang kecil tetap diperhitungkan. Accuracy saja bisa menyesatkan.

### Q: Apa itu macro-F1?
**Singkat:** Rata-rata F1 tiap kelas tanpa mempertimbangkan jumlah sampel.
Setiap kelas punya kontribusi sama.

**Detail:** Jika F1 positif 0,8432, netral 0,0000, negatif 0,8473, maka
macro-F1 = (0,8432 + 0 + 0,8473) / 3 = 0,5635.

### Q: Bagaimana evaluasinya?
**Singkat:** 5-fold stratified CV pada data latih untuk memilih model;
data uji 1.242 dievaluasi sekali.

**Detail:** CV memakai `StratifiedKFold(shuffle=True, random_state=42)`.
Eksperimen lanjutan memakai `StratifiedGroupKFold` karena ada duplikat teks.

### Q: Apakah test set benar-benar tersegel?
**Singkat:** Ya. `ml/evaluate.py` menolak dijalankan ulang karena ada penanda
`final_evaluation_done.json`. v2/v3 tidak memuat test set.

**Detail:** Ini menjaga integritas: tidak ada tuning pada data uji, tidak ada
pemilihan model berdasarkan data uji.

### Q: Apa hasil resmi v1?
**Singkat:** Accuracy 0,8100; macro-F1 0,5635; weighted-F1 0,7741;
F1 positif 0,8432; F1 netral 0,0000; F1 negatif 0,8473.

**Detail:** Confusion matrix netral: 105 netral → 14 diprediksi positif,
91 negatif, 0 netral. Model tidak pernah memprediksi netral.

### Q: Bagaimana hasil model lain di data uji?
**Singkat:** Multinomial NB: accuracy 0,8108; macro-F1 0,5693; F1 netral
0,0187. Logistic Regression: accuracy 0,7480; macro-F1 0,6088; F1 netral
0,1908.

**Detail:** LogReg lebih tinggi macro-F1 karena berani memprediksi netral,
tetapi accuracy-nya turun. Tidak ada yang mencapai 0,75.

### Q: Bagaimana hasil pada label teks pilot?
**Singkat:** v1: accuracy 0,8433; macro-F1 0,5566; F1 netral 0. Rating proxy:
accuracy 0,4933; macro-F1 0,4483.

**Detail:** Ini menunjukkan model jauh lebih baik daripada langsung memakai
rating sebagai prediksi, meskipun tetap gagal di netral.

### Q: Apa baseline-nya?
**Singkat:** Baseline majority (selalu negatif) pada pilot 300: accuracy
0,7367; macro-F1 0,2828. Model v1 mengalahkan baseline ini.

**Detail:** Pada data uji, selalu negatif hanya mendapat accuracy 0,5282 dan
macro-F1 sekitar 0,2304. Jadi model memberi nilai tambah yang jelas.

---

## 8. Pertanyaan tentang hasil dan target 0,75

### Q: Kenapa target macro-F1 0,75 tidak tercapai?
**Singkat:** Karena F1 netral 0,0000. Dengan F1 positif/negatif sekitar 0,845,
macro-F1 maksimum hanya 0,5635; bahkan jika positif/negatif sempurna, tanpa
netral ceiling-nya 0,667.

**Detail:** Untuk mencapai 0,75, F1 netral harus sekitar **0,56**. Model-model
yang diuji berhenti di F1 netral sekitar 0,20. Jadi masalahnya bukan kurang
tuning, tetapi kelas netral tidak terdeteksi.

### Q: Kenapa netral tidak terdeteksi?
**Singkat:** Karena label netral dari rating 3 sebagian besar teksnya negatif
(94 dari 104 pada pilot). Model belajar bahwa teks seperti itu negatif, sehingga
tidak pernah memilih netral.

**Detail:** Setelah relabeling ketat, hanya 12 dari 4.585 baris latih yang
netral (0,26%). Dengan 12 contoh, model tidak punya cukup bukti untuk membentuk
batas kelas netral.

### Q: Apakah sudah mencoba model lain?
**Singkat:** Ya: Multinomial NB, Logistic Regression, Random Forest, two-stage,
word+char TF-IDF, threshold tuning, dan nested CV.

**Detail:** Plafon tanpa label baru sekitar 0,6032 ± 0,0150 dengan F1 netral
0,1980 ± 0,0377. Random Forest lebih rendah (0,5504–0,5684). Tidak ada yang
menembus 0,75.

### Q: Apakah threshold bisa memaksa model memprediksi netral?
**Singkat:** Bisa, tetapi tidak cukup. Threshold tuning memberi macro-F1
0,6056 (optimistis) atau 0,6032 pada nested CV, dengan F1 netral sekitar 0,20.

**Detail:** Memaksa netral menaikkan recall netral tetapi menurunkan precision
dan accuracy. Tidak mencapai 0,75.

### Q: Apakah target 0,75 bisa dicapai dengan data sekarang?
**Singkat:** Tidak. Dengan 12 contoh netral bersih, target F1 netral 0,56 tidak
realistis.

**Detail:** Perlu salah satu: (a) definisi netral lebih luas sehingga kelasnya
cukup besar, atau (b) pelabelan ribuan ulasan tambahan untuk menemukan cukup
contoh netral ketat. Keduanya butuh test set teks baru; test set lama tidak
boleh diubah.

### Q: Apakah penelitian ini gagal?
**Singkat:** Tidak. Target metrik tidak tercapai, tetapi penelitian menjawab
pertanyaan mengapa, membangun sistem yang berfungsi, dan mendokumentasikan
keterbatasan secara jujur. Statusnya “lulus dengan catatan”.

**Detail:** Hasil negatif yang terukur adalah kontribusi ilmiah, asalkan tidak
disamarkan. Yang tidak boleh dilakukan adalah mengubah target setelah melihat
hasil atau mengklaim 0,75 tercapai.

### Q: Apakah accuracy 0,81 bagus?
**Singkat:** Cukup baik untuk tiga kelas, tetapi bukan angka yang bisa
dibanggakan tanpa konteks: tanpa memprediksi netral, ceiling accuracy adalah
0,9155; v1 masih di bawah itu, dan macro-F1 hanya 0,5635.

**Detail:** Accuracy tinggi karena mayoritas data positif/negatif. Metrik
utama tetap macro-F1.

### Q: Kalau LogReg macro-F1-nya lebih tinggi, kenapa tidak dipakai?
**Singkat:** Karena pemilihan model dilakukan sebelum melihat data uji, dan
LogReg kalah tipis di CV (0,5993 vs 0,6001). Mengganti model setelah melihat
skor uji melanggar protokol dan merupakan data snooping.

**Detail:** Lagi pula LogReg tetap jauh dari 0,75 (0,6088) dan accuracy-nya
lebih rendah (0,7480). v1 dipertahankan; LogReg dilaporkan sebagai pembanding.

### Q: Apakah v2 dan v3 dipakai?
**Singkat:** Tidak. Keduanya eksperimen terpisah dan tidak aktif. Model aktif
tetap v1.

**Detail:** v2 = Logistic Regression; v3 = relabeling netral. Keduanya tidak
diaktifkan karena tidak memenuhi target dan tidak mengubah kesimpulan.

---

## 9. Pertanyaan tentang sistem dan teknologi

### Q: Bahasa pemrograman apa yang dipakai?
**Singkat:** **Python 3.11** untuk pengolahan data, ML, dan back-end;
**JavaScript/JSX** untuk front-end; **SQL** untuk database MySQL.

**Detail:** Python dipilih karena ekosistem ML-nya; JavaScript karena React;
SQL karena data relasional (pengguna, ulasan, prediksi).

### Q: Apakah menggunakan framework?
**Singkat:** Ya. scikit-learn (ML), FastAPI (API), React (UI), SQLAlchemy
(ORM), Pydantic (validasi), Vite (build front-end), pytest/httpx/Playwright
(pengujian).

**Detail:** Framework bukan sekadar library: FastAPI menyediakan routing,
validasi, OpenAPI; React menyediakan komponen dan routing; scikit-learn
menyediakan pipeline, CV, dan metrik.

### Q: Sebutkan stack lengkapnya.
**Singkat:**
- Data/ML: pandas, numpy, scikit-learn, joblib, matplotlib, seaborn.
- NLP: PySastrawi, nltk, langdetect.
- Scraping: google-play-scraper.
- Back-end: FastAPI, uvicorn, SQLAlchemy 2, PyMySQL, Pydantic v2, PyJWT,
  passlib/bcrypt.
- Database: MySQL 8 (`utf8mb4`).
- Front-end: React 18, Vite 5, axios, React Router, Recharts.
- Testing: pytest, httpx, Playwright Core.

**Detail:** Versi dikunci di `requirements.txt` dan `frontend/package.json`
agar reproducible.

### Q: Kenapa memakai FastAPI, bukan Flask/Django?
**Singkat:** FastAPI cocok untuk API ML: cepat, mendukung async, validasi
Pydantic, dan dokumentasi OpenAPI otomatis di `/docs`.

**Detail:** Flask/Django juga bisa; pilihan ini bukan klaim superioritas,
tetapi cocok dengan kebutuhan API JSON dan validasi input.

### Q: Kenapa memakai React?
**Singkat:** React memudahkan UI berbasis komponen: halaman prediksi,
dashboard, riwayat, batch, dan info model. Recharts dipakai untuk grafik.

**Detail:** Vite dipakai untuk development/build yang cepat. Front-end
memanggil API lewat axios dan menyimpan token JWT untuk halaman admin.

### Q: Kenapa memakai MySQL?
**Singkat:** Data proyek relasional: pengguna, ulasan, model, dan prediksi.
MySQL 8 mendukung `utf8mb4` untuk teks Indonesia dan transaksi.

**Detail:** Skema ada di `db/schema.sql`; tabel: `users`, `models`, `reviews`,
`predictions`. ORM: SQLAlchemy. Driver: PyMySQL.

### Q: Bagaimana arsitektur sistemnya?
**Singkat:** Front-end React → REST API FastAPI → model service (joblib) dan
MySQL. Autentikasi JWT untuk endpoint admin; prediksi tunggal publik.

**Detail:** Model dimuat sekali saat startup (lifespan), bukan setiap request.
Jika database mati, `/api/health` menjadi `degraded` dan `/api/predict`
mengembalikan 503 dengan pesan Indonesia.

### Q: Endpoint apa saja yang tersedia?
**Singkat:** `/api/health`, `/api/auth/login`, `/api/predict`,
`/api/predict/batch`, `/api/predictions`, `/api/reviews`,
`/api/admin/reviews/import`, `/api/stats/{summary,trend,top-words}`,
`/api/model/info`.

**Detail:** Prediksi tunggal publik; batch, riwayat, impor, statistik, dan info
model khusus admin (JWT).

### Q: Apakah ada antarmuka pengguna?
**Singkat:** Ada. Halaman: Prediksi, Login, Dashboard, Ulasan, Riwayat
Prediksi, Batch, dan Info Model.

**Detail:** Dashboard menampilkan ringkasan label, tren bulanan, dan kata
teratas per label. Halaman model menampilkan model card dan metrik.

### Q: Apakah sistem sudah diuji?
**Singkat:** Ya: 43 tes unit/API (34 API + 9 pra-pemrosesan), 20 skenario
black-box, 11 regresi UI, 7 pemeriksaan README, 20 pemeriksaan konsistensi.

**Detail:** Pengujian mencakup validasi input, autentikasi, prediksi, batch,
impor, statistik, dan kesehatan layanan.

### Q: Apakah memakai Docker/cloud/GPU?
**Singkat:** Tidak. Sistem berjalan lokal: Python, Node, MySQL. Tidak ada
Docker, cloud, atau GPU.

**Detail:** Ini prototype penelitian, bukan deployment produksi. Untuk
produksi perlu hardening keamanan, monitoring, dan deployment.

### Q: Apakah data pengguna disimpan?
**Singkat:** Tidak ada identitas pengulas. Yang disimpan: teks ulasan, rating,
tanggal, versi aplikasi, dan hasil prediksi.

**Detail:** Import ulasan tidak menyimpan nama/email. Ini mengurangi risiko
privasi.

---

## 10. Pertanyaan metodologi

### Q: Apa metodologi penelitiannya?
**Singkat:** CRISP-DM: Business Understanding, Data Understanding, Data
Preparation, Modeling, Evaluation, Deployment.

**Detail:** Pemetaan lengkap ada di `docs/metodologi_crispdm.md`. Fase PRD 0–7
dipetakan ke CRISP-DM; deployment diwujudkan sebagai sistem web lokal.

### Q: Apa itu CRISP-DM?
**Singkat:** Kerangka proses data mining yang berfokus pada siklus: memahami
bisnis, data, menyiapkan data, memodelkan, mengevaluasi, dan men-deploy.

**Detail:** Cocok untuk penelitian terapan karena menekankan iterasi dan
kebutuhan bisnis, bukan hanya algoritma.

### Q: Bagaimana reproducibility-nya?
**Singkat:** Versi library dikunci; `random_state=42`; ID split disimpan; model
card dan metrik disimpan; test set ditandai; skrip dan README tersedia.

**Detail:** Siapa pun dengan data dan environment yang sama dapat mengulang
pelatihan dan evaluasi. Model artifact disimpan dengan joblib.

### Q: Apa ancaman validitasnya?
**Singkat:** Label rating berisik; netral langka; duplikat teks melintasi
split; satu aplikasi; sarkasme/emoji; perubahan data seiring waktu.

**Detail:** Mitigasi: pilot 300 + kappa, test set tersegel, evaluasi sekali,
group-aware CV pada eksperimen lanjutan, analisis kesalahan, dan pelaporan
keterbatasan.

### Q: Apakah hasilnya bisa digeneralisasi?
**Singkat:** Tidak ke semua aplikasi. Hasil berlaku untuk Access by KAI pada
rentang data dan definisi label yang dipakai.

**Detail:** Untuk aplikasi lain, perlu data dan validasi ulang. Model juga
tidak ditujukan untuk bahasa daerah atau bahasa Inggris.

---

## 11. Pertanyaan kritis / jebakan

### Q: “Kalau akurasinya 0,81, berarti modelnya bagus, kan?”
**Jawab:** “Accuracy-nya cukup, tetapi metrik utama penelitian adalah
macro-F1, dan itu 0,5635. Model tidak pernah memprediksi netral; dari 105
netral, 0 terdeteksi. Jadi accuracy 0,81 tidak menunjukkan model memahami
netral.”

### Q: “Kenapa tidak sekadar mengubah label netral supaya skornya naik?”
**Jawab:** “Itu justru yang tidak boleh dilakukan. Label harus berasal dari
isi teks, bukan dari keinginan menaikkan skor. Kami sudah mencoba relabeling
305 kandidat secara jujur; hasilnya hanya 12 netral, dan model tetap gagal.
Mengubah label untuk mengejar metrik adalah pelanggaran integritas.”

### Q: “Apakah test set pernah dipakai untuk memilih model?”
**Jawab:** “Tidak. Model dipilih dari CV data latih. Test set dievaluasi sekali
dan ditandai. LogReg yang lebih tinggi di test tidak dipilih karena itu akan
menjadi data snooping.”

### Q: “Apakah ada kebocoran data?”
**Jawab:** “Ada keterbatasan duplikat: 89 dari 1.242 baris uji (7,2%) teks
ternormalisasinya juga muncul di latih. Split resmi dibuat per ID, bukan per
teks. Eksperimen lanjutan memakai group-aware CV. Untuk perbaikan, split harus
group-aware dan test set baru disegel. Ini saya laporkan sebagai ancaman
validitas.”

### Q: “Kalau ada duplikat, apakah hasil 0,5635 terlalu tinggi?”
**Jawab:** “Mungkin sedikit optimistis, tetapi tidak mengubah kesimpulan.
Group-aware CV pada eksperimen lanjutan berkisar 0,60, dan pada label teks
pilot v1 mendapat 0,5566. Semua angka konsisten di sekitar 0,56–0,60, jauh di
bawah 0,75.”

### Q: “Kenapa tidak memakai IndoBERT? Kan lebih modern.”
**Jawab:** “IndoBERT belum diuji di penelitian ini, jadi saya tidak bisa
mengklaim hasilnya. Alasannya belum dipakai: data dan label belum bersih,
kebutuhan komputasi lebih besar, dan fokus penelitian adalah pipeline serta
kualitas label. Random Forest sebagai model non-linear juga tidak lebih baik,
jadi hambatannya bukan sekadar linearitas. IndoBERT adalah future work dengan
test set baru.”

### Q: “Apakah label manual 300 bisa dipakai untuk melatih model?”
**Jawab:** “Bisa secara teknis, tetapi 300 contoh terlalu kecil dibanding 4.965
data latih, dan tidak cukup untuk kelas netral. Label itu dipakai sebagai
diagnostik untuk mengukur kualitas label rating, bukan untuk model final.”

### Q: “Apa gunanya sistem kalau modelnya tidak mencapai target?”
**Jawab:** “Sistem tetap berguna sebagai alat bantu dan sebagai bukti
pipeline ujung-ke-ujung. Kegagalan target justru menghasilkan temuan penting:
label rating tidak setara dengan sentimen teks. Sistem juga bisa dipakai untuk
mengumpulkan label manual berikutnya.”

### Q: “Apa yang akan Anda lakukan jika penelitian dilanjutkan?”
**Jawab:** “Pertama, memperbaiki definisi netral dan melabeli lebih banyak data
secara manual dengan guideline yang jelas. Kedua, membuat split group-aware
dan test set teks baru. Ketiga, membandingkan model linear dengan IndoBERT
pada label dan test set yang sama. Keempat, menambahkan monitoring dan
retraining berkala.”

### Q: “Apakah penelitian ini hanya memakai rating, bukan sentimen?”
**Jawab:** “Untuk pelatihan model final, ya, label berasal dari rating. Itu
keterbatasan yang diakui. Tetapi saya mengukur dampaknya: kappa rating vs teks
0,2433, dan 94 dari 104 rating 3 ternyata negatif. Jadi penelitian ini justru
menunjukkan bahwa rating bukan pengganti label sentimen.”

### Q: “Apa bedanya penelitian Anda dengan tutorial sentiment analysis?”
**Jawab:** “Penelitian ini punya protokol evaluasi yang ketat: test set
tersegel, pemilihan model via CV, uji reliabilitas manusia, analisis kualitas
label, eksperimen relabeling, dan sistem web lengkap. Fokusnya bukan sekadar
mencapai akurasi tinggi, tetapi mengukur dan menjelaskan batasannya.”

---

## 12. Angka yang harus dihafal

| Angka | Nilai |
| --- | ---: |
| Ulasan mentah | 10.000 |
| Setelah penyaringan | 6.214 |
| Dataset berlabel | 6.207 |
| Train / test | 4.965 / 1.242 |
| Distribusi label all | neg 3.281; pos 2.403; netral 523 |
| Distribusi train | neg 2.625; pos 1.922; netral 418 |
| Distribusi test | neg 656; pos 481; netral 105 |
| CV macro-F1 LinearSVC | 0,6001 ± 0,0129 |
| Test accuracy v1 | 0,8100 |
| Test macro-F1 v1 | 0,5635 |
| Test F1 netral v1 | 0,0000 |
| Test F1 positif / negatif | 0,8432 / 0,8473 |
| Kappa rating vs teks | 0,2433 |
| Agreement rating vs teks | 49,33% |
| Kappa manusia vs manusia | 0,9249 |
| Agreement manusia | 95,00% |
| Rating 3 yang ternyata negatif (pilot) | 94 dari 104 |
| Netral setelah relabeling | 12 dari 4.585 (0,26%) |
| Plafon CV tanpa label baru | 0,6032 ± 0,0150 |
| F1 netral pada plafon | 0,1980 ± 0,0377 |
| Ukuran model | 0,27 MB |
| Inference | ~0,17 ms/ulasan |

---

## 13. Kalimat siap pakai

- “Model final saya **LinearSVC** dengan fitur **TF-IDF** unigram+bigram,
  dilatih dengan scikit-learn, dan disajikan lewat API **FastAPI**.”
- “Bahasa utamanya **Python 3.11**; front-end memakai **JavaScript/React**;
  database **MySQL 8**.”
- “Saya memilih model lewat **5-fold cross-validation** pada data latih, lalu
  mengevaluasi data uji **sekali**.”
- “Hasil resminya **accuracy 0,8100** dan **macro-F1 0,5635**; target 0,75
  tidak tercapai karena **F1 netral 0**.”
- “Penyebabnya bukan algoritma, tetapi **label netral dari rating 3** yang
  sebagian besar isinya negatif; kappa rating vs teks hanya **0,2433**.”
- “Saya sudah mencoba Random Forest, threshold tuning, two-stage, dan
  relabeling; semuanya berhenti di sekitar **0,60**.”
- “Saya tidak mengubah test set atau men-tuning model pada data uji.”
- “Keterbatasan utama: label rating, netral langka, duplikat teks, satu
  aplikasi, dan belum memakai transformer.”

---

## 14. Hal yang sebaiknya tidak diklaim

- Jangan bilang “target 0,75 tercapai”.
- Jangan bilang “model sudah memprediksi netral dengan baik”.
- Jangan bilang “seluruh data dilabeli manual”.
- Jangan bilang “IndoBERT sudah dicoba” (belum).
- Jangan bilang “v1 adalah model terbaik di data uji” (LogReg lebih tinggi,
  tetapi v1 dipilih lewat CV).
- Jangan menyembunyikan duplikat teks atau label rating.
- Jangan menyebut skor CV sebagai skor data uji.

---

## 15. Berkas pendukung yang bisa ditunjukkan

| Berkas | Isi |
| --- | --- |
| `models/model_card.json` | Model card, hyperparameter, metrik, keterbatasan |
| `artifacts/metrics/linear_svc.json` | Metrik resmi v1 di data uji |
| `artifacts/metrics/model_comparison.json` | Perbandingan tiga model |
| `artifacts/metrics/v1_on_text_pilot.json` | Diagnostik pada 300 label teks |
| `artifacts/metrics/v3_neutral_reviewed.json` | Relabeling netral dan hasil v3 |
| `artifacts/metrics/random_forest_diagnostic.json` | Uji Random Forest |
| `reports/final_model_decision.md` | Keputusan final dan alasan |
| `reports/phase_3.md` | Pelatihan dan evaluasi |
| `reports/phase_4.md` | API dan batasan |
| `reports/phase_7.md` | Pengujian menyeluruh |
| `docs/metodologi_crispdm.md` | Pemetaan CRISP-DM |
| `docs/experiment_log.md` | Kronologi eksperimen |
| `db/schema.sql` | Skema database |
