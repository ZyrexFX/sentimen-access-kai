# Log Eksperimen

Catatan kronologis keputusan teknis dan hasil eksperimen. Dipakai sebagai bahan
penulisan Bab III dan Bab IV.

---

## 2026-11-02 — Fase 0: Persiapan

**Keputusan 1 — Lokasi proyek.**
Proyek ditempatkan di `03_kode/repo/sentimen-access-kai/` agar mengikuti struktur
folder penulisan ilmiah yang sudah ada (`PI/03_kode/repo` adalah working copy git).
Struktur internal mengikuti PRD bagian 12.

**Keputusan 2 — Versi Python.**
Mesin memiliki Python 3.9 dan 3.11. Proyek memakai **Python 3.11.5** lewat
`py -3.11` sesuai PRD (Python 3.11). Virtual environment dibuat di `.venv/`.

**Keputusan 3 — Versi library dikunci.**
Seluruh versi di `requirements.txt` dikunci agar hasil eksperimen dapat diulang.
Model IndoBERT (transformers/torch) **tidak** dimasukkan ke requirements lokal
karena hanya dijalankan di Google Colab.

**Temuan — package id aplikasi.**
Dugaan awal PRD `com.kai.appkaiaccess` menghasilkan HTTP 404 di Google Play dan
`NotFoundError` dari `google_play_scraper.app()`. Verifikasi dengan
`google_play_scraper.app("com.kai.kaiticketing", lang="id", country="id")`
menghasilkan `title="Access by KAI"`, `developer="PT. Kereta Api Indonesia"`,
`installs="10.000.000+"`. **Package id yang benar: `com.kai.kaiticketing`.**

**Temuan — `search()` google-play-scraper 1.2.7.**
Fungsi `search("Access by KAI")` menemukan aplikasi yang benar tetapi mengembalikan
`appId: None` pada hasil pertama. Karena itu verifikasi package id harus memakai
`app()`, bukan hanya `search()`.

**Lingkungan.**
- Python 3.11.5, pip 26.2.2 (di dalam venv)
- Node.js 20.19.5, npm 9.8.0
- MySQL80 terpasang tetapi **berhenti** saat Fase 0; MySQL XAMPP juga tersedia
- HTTPS ke `play.google.com` dan `pypi.org` berhasil (HTTP 200)

**Hasil.** Lihat `reports/phase_0.md`.

---

## 2026-11-02 — Fase 1: Pengumpulan data

**Keputusan 4 — Sumber dan package id.**
Data diambil dari Google Play dengan package id **`com.kai.kaiticketing`**.
Dugaan PRD `com.kai.appkaiaccess` terbukti 404. Verifikasi pengembang:
PT. Kereta Api Indonesia.

**Keputusan 5 — Batas pengumpulan.**
Diambil 10.000 ulasan terbaru (`Sort.NEWEST`, `lang=id`, `country=id`) dalam
50 batch × 200, jeda acak 1–2 detik, dengan retry maksimum 5 kali. Koleksi berjalan
11:28:20–11:30:02 tanpa kegagalan. Checkpoint disimpan tiap batch.

**Catatan bug yang diperbaiki.**
Percobaan pertama berhenti setelah batch pertama karena `_ContinuationToken`
google-play-scraper 1.2.7 tidak bisa diserialisasi langsung oleh `json.dumps`.
Perbaikan: simpan atribut token ke dict (`token_to_dict`) dan bangun ulang saat
resume. Setelah perbaikan, koleksi diulang dari awal dan berhasil 10.000 ulasan.

**Keputusan 6 — Aturan penyaringan bahasa.**
`langdetect` dengan seed 0. Bahasa dominan `id` → dipakai. Peluang `id` ≥ 0,20
atau teks < 5 kata yang bukan `id` → **ambigu** dan disimpan terpisah, tidak dibuang.
Sisanya dibuang. Alasan: deteksi bahasa pada teks pendek tidak andal; membuangnya
diam-diam akan menghilangkan ulasan Indonesia yang valid.

**Hasil nyata.**
- Mentah: 10.000 ulasan
- Duplikat: 0; kosong: 0
- Dibuang karena < 3 kata: 3.205
- Dibuang karena non-Indonesia: 219
- Ambigu (dipisah): 362
- **Lolos filter: 6.214 ulasan**
- Rentang: 2025-12-21 s/d 2026-11-01
- Rata-rata panjang: 17,10 kata; rata-rata rating 2,74
- Distribusi rating: 1=2.764; 2=517; 3=524; 4=374; 5=2.035

**Keterbatasan yang dicatat.** Dataset hanya mencakup ±10 bulan terbaru dan
6.214 ulasan yang lolos filter; 362 ulasan ambigu belum dipakai.

**Hasil.** Lihat `reports/phase_1.md`.

---

## 2026-11-02 — Fase 2: Pra-pemrosesan dan persiapan pelabelan

**Keputusan 7 — Kamus slang.**
Memakai Colloquial Indonesian Lexicon (nasalsabila/kamus-alay, 15.006 baris) dan
menambahkan 77 istilah khas aplikasi. Repositori tidak punya LICENSE eksplisit;
dipakai untuk riset akademik dengan atribusi dan sitasi IALP 2018. Hasil:
4.365 mapping unik di `data/lexicon/slang_id.csv`.

**Keputusan 8 — Negasi dan stemming.**
Kata negasi dipertahankan, digabung dengan kata sesudahnya, lalu stopword Sastrawi
dihapus. Kata gabungan distem per bagian agar `tidak_menggunakan` tidak berubah
menjadi dua token. Cache stemming disimpan dan otomatis kedaluwarsa bila kamus
berubah (sidik jari SHA-1 kamus disertakan pada kunci cache).

**Hasil pra-pemrosesan.**
- 6.214 baris diproses; rata-rata 17,10 kata → 9,49 token
- 7 baris menjadi kosong (seluruh kata stopword) → pool label 6.207
- Kosakata 5.482 token; 4.491 token negasi gabungan
- 9/9 tes unit lulus

**Keputusan 9 — Sampel pelabelan.**
Sampel acak berstrata 2.000 ulasan (`random_state=42`) dengan saran label dari
rating. Distribusi saran: positif 774 (38,70%), netral 169 (8,45%),
negatif 1.057 (52,85%); rasio 6,26:1. Sampel keandalan 300 ulasan disiapkan
untuk labeler kedua.

**Keputusan 10 — Agent tidak mengisi label.**
`labels.csv` sengaja belum dibuat. Alat pelabelan lokal (`scripts/labeling_tool.py`)
hanya menyimpan label yang diklik pengguna. Cohen's kappa belum dihitung karena
menunggu label pengguna dan labeler kedua.

**Hasil.** Lihat `reports/phase_2.md`. Fase 2 belum selesai (menunggu pelabelan).

---

## 2026-11-02 — Fase 2 (lanjutan): Persetujuan jalur cadangan label rating

**Keputusan 11 — Label berbasis rating disetujui pengguna.**
Pengguna menyatakan pelabelan manual tidak memungkinkan dan memberikan
persetujuan eksplisit untuk memakai label berbasis rating sepenuhnya. Aturan:
rating 1–2 = negatif, 3 = netral, 4–5 = positif. Label ditandai
`label_source=rating_fallback`.

**Hasil.**
- 6.207 ulasan berlabel (7 ulasan kosong dikeluarkan)
- Positif 2.403 (38,71%), netral 523 (8,43%), negatif 3.281 (52,86%)
- Rasio ketidakseimbangan 6,27 : 1
- Cohen's kappa **tidak dapat dihitung** karena tidak ada label manual; dicatat
  sebagai keterbatasan penelitian
- Gate Fase 2: **LULUS DENGAN CATATAN** (deviasi terkontrol)

**Konsekuensi ilmiah.** Seluruh metrik model pada Fase 3 mengukur kemampuan model
meniru label rating, bukan sentimen yang diverifikasi manusia. Ulasan rating 4–5
yang berisi keluhan tetap dilabeli positif. Ini harus dinyatakan di Bab III/IV.

**Hasil.** `data/processed/reviews_labeled.csv`, `data/labeling/labels.csv`,
`artifacts/metrics/phase2_rating_label_stats.json`.

---

## 2026-11-02 — Fase 3: Pemodelan dan evaluasi

**Keputusan 12 — Split tetap 80/20.** Stratified `random_state=42`, disimpan di
`data/splits/split_ids.csv` (4.965 latih / 1.242 uji). TF-IDF di-fit di dalam
pipeline, jadi tidak ada kebocoran dari fold validasi.

**Keputusan 13 — Tuning hanya pada data latih.** GridSearchCV 5-fold
`scoring="f1_macro"`. Kandidat: MultinomialNB 90, LinearSVC 108, Logistic
Regression 108. Data uji tidak dipakai sampai `ml/evaluate.py`.

**Keputusan 14 — `max_iter` LinearSVC dinaikkan 1000 → 5000.** Percobaan pertama
memunculkan `ConvergenceWarning` (liblinear) pada `class_weight=balanced` + `C`
kecil. Karena data uji belum disentuh, pelatihan diulang dengan setelan solver
tersebut; skor CV tidak berubah dan peringatan hilang. Bukan tuning hiperparameter.

**Hasil CV (dasar pemilihan model).**

| Model | CV macro-F1 | Simpangan baku |
| --- | ---: | ---: |
| MultinomialNB | 0,5616 | ±0,0073 |
| LinearSVC | **0,6001** | ±0,0129 |
| Logistic Regression | 0,5993 | ±0,0160 |

Selisih dua model teratas 0,0008, jauh di bawah simpangan baku fold, jadi secara
statistik setara; LinearSVC menang tipis. Kosakata TF-IDF hanya 1.813 fitur pada
konfigurasi terpilih sehingga `max_features` 5k/10k/20k memberi skor identik.

**Keputusan 15 — Kalibrasi LinearSVC.** Model terbaik dibungkus
`CalibratedClassifierCV(estimator=LinearSVC(...), cv=5, method="sigmoid")` agar API
punya `predict_proba`. Kalibrasi 0,42 detik; prediksi kelas tidak berubah.

**Hasil evaluasi data uji (sekali, guard `final_evaluation_done.json`).**

| Model | Akurasi | Macro-F1 | Weighted-F1 | F1 netral |
| --- | ---: | ---: | ---: | ---: |
| MultinomialNB | 0,8108 | 0,5693 | 0,7759 | 0,0187 |
| LinearSVC (terpilih) | 0,8100 | 0,5635 | 0,7741 | 0,0000 |
| Logistic Regression | 0,7480 | 0,6088 | 0,7613 | 0,1908 |

**Temuan.** LinearSVC tidak pernah memprediksi "netral" pada 1.242 ulasan uji,
sehingga F1 netral 0. Target macro-F1 ≥ 0,75 tidak tercapai. Penyebab utama: label
rating bising (mis. "aplikasi jelek aneh" berlabel positif) dan kelas netral kecil
(8,43%) serta ambigu. Logistic Regression lebih tinggi di data uji, tetapi model
**tidak ditukar** karena selisih CV dalam batas noise dan mengganti model setelah
melihat data uji akan melanggar aturan evaluasi sekali.

**Hasil.** `reports/phase_3.md`, `models/sentiment_v1.joblib`,
`models/model_card.json`, `artifacts/metrics/*`, `artifacts/figures/*`.
Gate Fase 3: **LULUS DENGAN CATATAN** (target performa tidak tercapai).

---

## 2026-11-02 — Keputusan metodologi: CRISP-DM

**Keputusan 16 — CRISP-DM menjadi metodologi resmi penelitian (Bab 3).**
Pengguna menetapkan bahwa penulisan ilmiah akan memakai CRISP-DM. Karena itu dibuat
`docs/metodologi_crispdm.md` yang memetakan pekerjaan nyata ke enam fase CRISP-DM,
menambahkan bagian *Business Understanding* yang sebelumnya hanya ada di PRD, dan
mencatat ancaman validitas serta sifat satu siklus penelitian.

**Sifat pemetaan.** Pemetaan disusun **setelah** fase 1–3 selesai. Tidak ada
aktivitas, data, label, model, atau metrik yang diubah agar "terlihat" CRISP-DM.
Pemetaan hanya menamai bukti yang sudah ada dan menutup celah dokumentasi. Hal ini
ditulis eksplisit di dokumen agar tidak menyesatkan pembaca.

**Konsekuensi dokumentasi.**
- `reports/phase_0..3.md` diberi baris "Pemetaan CRISP-DM".
- `README.md` memuat bagian Metodologi dan kolom CRISP-DM pada tabel fase.
- Fase PRD 4–7 dipetakan ke fase Deployment.
- Penelitian dinyatakan **single-pass**; iterasi sah memerlukan data uji baru.

**Yang tidak berubah.** Split, model terpilih, dan seluruh angka fase 3 tetap sama.
Tidak ada evaluasi ulang data uji.

**Hasil.** `docs/metodologi_crispdm.md`; pembaruan `README.md`,
`reports/phase_0..3.md`.

---

## 2026-11-03 — Fase 4: Back-end API

**Keputusan 17 — Struktur API berlapis.**
Router hanya menangani HTTP dan validasi; logika model dan basis data dipindah ke
`backend/app/services/`. Kontrak JSON didefinisikan di `schemas.py`, dan seluruh
galat diseragamkan oleh `errors.py` menjadi `{"detail": "..."}` berbahasa
Indonesia. Model dimuat sekali pada lifespan aplikasi, bukan per permintaan.

**Keputusan 18 — Batas akses.**
`POST /api/predict` dibiarkan publik agar model dapat dicoba tanpa akun, tetapi
setiap prediksi tetap dicatat dengan `user_id=NULL` (tanpa identitas pengguna).
Endpoint riwayat, ulasan, impor, statistik, info model, dan prediksi massal
memerlukan JWT dengan peran admin. Token HS256 berlaku 8 jam; tidak ada
revocation/refresh token — dicatat sebagai keterbatasan.

**Keputusan 19 — Tes API memakai SQLite in-memory.**
MySQL baru dipasang pada Fase 5. Agar endpoint dapat diuji sekarang, tes memakai
SQLite in-memory dengan model ORM portabel (`Enum` native MySQL / `VARCHAR+CHECK`
SQLite, kolom `JSON`). Ini **deviasi terkontrol**, bukan pengganti uji MySQL:
perilaku `ENUM` native, kolasi `utf8mb4`, dan indeks MySQL wajib diuji ulang di
Fase 5. Uji asap HTTP nyata dijalankan pada port 8013 dengan berkas SQLite
sementara untuk memastikan alur login → prediksi → impor → statistik bekerja.

**Keputusan 20 — `Literal` diganti enum di skema Pydantic.**
Enam tes gagal karena `Literal["positif", ...]` menolak nilai ORM
`<Label.POSITIF: 'positif'>` (`literal_error` → 500). Perbaikan: `SentimentLabel`
didefinisikan sebagai `str, enum.Enum`. Ini bug nyata yang ditemukan tes, bukan
perubahan kosmetik.

**Hasil nyata.**
- `tests/test_api.py`: **34 passed** (6,23 s)
- Seluruh proyek: **43 passed** (6,84 s)
- OpenAPI: **13 path** (12 endpoint `/api` + `/`)
- Uji asap port 8013: login `role=admin` `expires_in=28800`; prediksi
  `"aplikasi bagus dan mudah"` → `positif`, keyakinan `0,937701`; impor CSV
  `inserted=1`; statistik `negatif=1`; info model `active_in_db=true`;
  `health=ok`
- Tanpa MySQL (port 8011): `/docs` dan `/openapi.json` 200,
  `health=degraded/disconnected`, prediksi **503** dengan pesan Indonesia
- Gate Fase 4: **LULUS DENGAN CATATAN** (MySQL dijadwalkan Fase 5)

**Hasil.** `reports/phase_4.md`, `reports/phase_4_pytest*.log`,
`reports/phase_4_smoke_server.log`, `backend/app/*`, `tests/test_api.py`.

---

## 2026-11-03 — Fase 5: Database MySQL

**Keputusan 21 — `db/schema.sql` menjadi sumber kebenaran skema.**
Skema ditulis sebagai SQL idempoten (CREATE ... IF NOT EXISTS), bukan
autogenerate. `backend/app/models.py` diselaraskan manual: nama tabel, kolom,
`ENUM`, indeks, unique key, foreign key, dan `CHECK`. Empat tabel: `users`,
`models`, `reviews`, `predictions`. Migrasi berversi (Alembic) belum dipakai;
perubahan skema harus mengubah kedua berkas bersamaan.

**Keputusan 22 — label CSV masuk ke `label_manual`.**
Skema PRD tidak punya kolom `label_source`. Karena label dataset adalah
`rating_fallback` (bukan anotasi manusia), nilai CSV `label` disimpan di
`reviews.label_manual`; `label_pred` dibiarkan `NULL`. Ini mencegah label
referensi disalahartikan sebagai hasil model. Provenance tetap di CSV dan
`models/model_card.json`.

**Keputusan 23 — instance MySQL lokal terpisah dari service.**
Service `MySQL80` berstatus Stopped dan tidak dapat dinyalakan tanpa hak
administrator. Proyek memakai binary MySQL 8.0.36 yang sama dengan datadir
`mysql-data/` di dalam repo, port 3306 loopback, dan akun aplikasi terbatas
`sentimen_app`. Root tanpa password hanya untuk loopback; bukan konfigurasi
produksi.

**Temuan — datadir berawalan titik merusak restart.**
Dengan datadir `.mysql-data/`, inisialisasi berhasil tetapi start/restart gagal:
`Can't create UNDO tablespace innodb_undo_001 since '.\undo_001' already exists`.
Empat percobaan terkontrol menunjukkan pemicunya adalah **nama folder berawalan
titik**, bukan spasi path (path berspasi lulus). Perbaikan: datadir menjadi
`mysql-data/`, ditambah `innodb_undo_log_truncate=OFF` sebagai pengaman. Dua
siklus stop/start berhasil dan data tetap 6.207.

**Hasil nyata.**
- Skema terpasang: 4 tabel, `utf8mb4_unicode_ci`, `CHECK` ditegakkan
  (`ERROR 3819` untuk `rating=9` dan `confidence=1.5`).
- Impor: `inserted=6207 skipped_duplicates=0 skipped_invalid=0`.
- Distribusi: negatif 3.281, positif 2.403, netral 523; train 4.965, test 1.242.
- Registri model: 1 baris `linear_svc` v1 aktif, CV macro-F1 0,6001.
- Uji asap API + MySQL (port 8014): health ok/connected, login admin, prediksi
  positif 0,943334, emoji utuh, 1.000 karakter diterima, 1.001 ditolak 422,
  total ulasan 6.207, tren 12 titik, top words negatif sesuai, model aktif.
- Tes otomatis: **43 passed**.
- Gate Fase 5: **LULUS DENGAN CATATAN**.

**Hasil.** `db/schema.sql`, `db/ERD.png`, `db/README.md`, `db/generate_erd.py`,
`scripts/import_reviews.py`, `scripts/mysql_local.ps1`, `reports/phase_5*.log`,
`reports/phase_5.md`.

---

## 2026-11-04 — Fase 6: Front-end React

**Keputusan 24 — React 18 + Vite, JavaScript/JSX.**
Front-end dibuat sebagai aplikasi satu halaman dengan tujuh rute: prediksi publik,
login, dashboard, ulasan, riwayat, prediksi massal, dan model. React Router DOM
dipakai untuk rute bersarang; `ProtectedRoute` mengalihkan pengguna tanpa sesi ke
`/login` dan mengembalikannya ke alamat asal setelah masuk. Tidak ada TypeScript
pada fase ini agar perubahan tetap kecil dan sesuai pola proyek.

**Keputusan 25 — Token di `localStorage` + `ProtectedRoute`.**
Login menyimpan token JWT, nama pengguna, peran, dan waktu kedaluwarsa. Interceptor
axios menambahkan header `Authorization` dan memanggil logout pada 401 selain
endpoint login. Ini memenuhi kebutuhan demo akademik, tetapi dicatat sebagai
keterbatasan: belum ada refresh token, pencabutan token, atau perlindungan XSS
khusus. Prediksi publik tetap berjalan tanpa akun dan disimpan dengan
`user_id=NULL`.

**Keputusan 26 — Pemisahan bundel grafik.**
Awalnya seluruh halaman dimuat langsung; Vite memberi peringatan karena bundel
693 kB. Dashboard dan halaman model diubah menjadi `lazy()`, sehingga Recharts
berada di chunk terpisah dan bundel awal turun menjadi 280,80 kB (gzip 92,80 kB).
Tidak ada peringatan ukuran bundel setelah perubahan.

**Keputusan 27 — Uji UI memakai Playwright Core + Edge.**
Uji end-to-end dijalankan terhadap sistem nyata (MySQL, FastAPI, Vite) pada
viewport 1440×1000 dan 390×844. Kredensial dibaca dari `.env` tanpa dicetak.
Sebelas langkah mencakup prediksi publik, proteksi rute, login gagal/berhasil,
dashboard, filter ulasan, prediksi massal, riwayat, model, logout, dan menu
seluler. Setiap langkah menyimpan status; tangkapan layar disimpan hanya saat
lulus atau saat terjadi kegagalan.

**Keputusan 28 — Data uji dibersihkan setelah pengujian.**
Uji UI membuat prediksi nyata. Setelah uji terakhir, seluruh prediksi artefak
dihapus dari tabel `predictions`; jumlah akhir 0 prediksi, 6.207 ulasan, 1 akun
admin, dan 1 model aktif. Berkas CSV hasil unduhan tetap disimpan sebagai bukti.

**Cacat nyata yang ditemukan dan diperbaiki.**
- Label form login dan filter ulasan tidak terhubung eksplisit; diperbaiki dengan
  `htmlFor`/`id` (sekaligus meningkatkan aksesibilitas).
- Tombol menu seluler tidak memiliki nama aksesibel karena teksnya `aria-hidden`;
  atribut dihapus.
- Pesan 401 login tidak konsisten (bahasa Inggris dari API); UI memetakan 401
  menjadi pesan Indonesia yang seragam.
- Logout sempat memicu `navigate is not defined`; hook yang dihapus tidak lagi
  dipanggil dan pengalihan diserahkan kepada `ProtectedRoute`.
- `.main-content > div` menimpa `display:grid` halaman login sehingga kartu
  bertumpuk; aturan diubah menjadi `:not(.auth-page)`.
- Footer tidak menempel di dasar halaman pendek; `.app-shell` dibuat flex kolom
  dengan `min-height:100vh`.
- Uji penghapusan riwayat rentan balapan; baris diberi `data-prediction-id` dan uji
  menunggu respons DELETE serta GET ulang.

**Hasil nyata.**
- `npm run build`: **lulus**, 920 modul, tanpa peringatan > 500 kB.
- `npm audit --omit=dev`: **0 kerentanan** pada 76 dependensi produksi.
  React Router dinaikkan 6.30.6 → 7.18.5 karena advisories versi 6.
- Uji UI: **11/11 lulus**, 9 tangkapan layar, `status=passed`
  (`artifacts/metrics/phase6_ui_smoke.json`, 2026-11-04T02:39:25Z).
- Filter `tiket` + `negatif`: 1.206 ulasan cocok.
- Prediksi massal 4 baris: 3 berhasil, 1 gagal (`OK` < 3 karakter).
- Halaman model menampilkan CV macro-F1 0,6001; akurasi uji 81,0%; macro-F1
  0,5635; peringatan target tidak terpenuhi.
- Setelah pembersihan: 0 prediksi, 6.207 ulasan, 1 admin, 1 model aktif.
- Gate Fase 6: **LULUS DENGAN CATATAN**.

**Keterbatasan yang dicatat.**
Target macro-F1 0,75 tidak tercapai dan kelas netral tetap gagal (warisan Fase 3);
token di `localStorage`; satu peran admin; prediksi massal sinkron; uji UI baru
satu peramban dan belum ada uji komponen; belum ada konfigurasi produksi
(reverse proxy/TLS); Recharts 2.15.4 sudah tidak aktif dikembangkan.

**Hasil.** `frontend/`, `frontend/scripts/ui_smoke.mjs`,
`artifacts/metrics/phase6_ui_smoke.json`,
`artifacts/metrics/phase6_batch_result.csv`, `docs/figures/phase6-01..09*.png`,
`reports/phase_6.md`.

## 2026-11-04 — Fase 7: Pengujian menyeluruh dan dokumentasi

**Tujuan.** Menutup siklus CRISP-DM: menjalankan ulang seluruh tes, menguji 20
skenario *black-box* pada sistem nyata, mengulang regresi UI tanpa menimpa bukti
Fase 6, memverifikasi README dari lingkungan bersih, dan merekonsiliasi angka
model card, artefak, dokumen, serta MySQL. Data uji **tidak** dievaluasi ulang.

**Alat uji baru.**
- `scripts/run_blackbox.py` — 20 skenario HTTP via httpx terhadap MySQL + API
  nyata; mencatat prediksi yang sudah ada lalu menghapus hanya prediksi yang
  dibuat selama uji.
- `scripts/verify_readme.py` — 7 pemeriksaan statis: path, variabel `.env`,
  skrip/dependensi npm, angka model card, dan jumlah tes.
- `scripts/verify_clean_env.py` — menyalin proyek tanpa `.venv`, `mysql-data`,
  `node_modules`, `dist`, cache, dan `.env`; lalu venv baru, pip, pytest,
  `npm ci`, dan build.
- `scripts/check_consistency.py` — 20 pemeriksaan model card vs artefak vs
  dokumen vs MySQL.
- `frontend/scripts/ui_smoke.mjs` — ditambah `UI_SMOKE_SUMMARY` dan
  `UI_FIGURE_PREFIX` agar bukti Fase 7 tidak menimpa artefak Fase 6.

**Hasil nyata.**
- Tes API: **34 passed**; seluruh tes: **43 passed**
  (`reports/phase_7_pytest_api.log`, `reports/phase_7_pytest.log`).
- *Black-box*: **20/20 lulus**; 4 prediksi dibuat, 4 dihapus, 0 tersisa
  (`artifacts/metrics/phase7_blackbox.json`, 2026-11-04T02:48:57Z).
- Regresi UI: **11/11 lulus**, 9 tangkapan layar `phase7-01..09`, hanya satu
  401 yang diharapkan; 3 prediksi uji dibersihkan
  (`artifacts/metrics/phase7_ui_regression.json`, 2026-11-04T02:51:36Z).
- Pemeriksaan README: **7/7 lulus** (`phase7_readme_static.json`).
- Lingkungan bersih: **6/6 langkah lulus** — venv 16,3 dtk; pip 12,1 dtk;
  requirements 136,1 dtk; 43 tes 20,2 dtk; `npm ci` 10,1 dtk; build 8,6 dtk;
  total ±204,0 dtk (`phase7_clean_env.json`).
- Konsistensi: **20/20 lulus** (`phase7_consistency.json`).
- Build produksi: lulus, 920 modul, tanpa peringatan > 500 kB.
- `npm audit --omit=dev`: **0 kerentanan produksi**; audit penuh 2 kerentanan
  pengembangan (`esbuild` moderate, `vite` high).
- Data akhir: 6.207 ulasan, 0 prediksi, 1 admin, 1 model aktif
  (`linear_svc` v1).
- Hash model, model card, dan penanda evaluasi tidak berubah; evaluasi data uji
  tetap satu kali (2 November 2026).
- Gate Fase 7: **LULUS DENGAN CATATAN**.

**Temuan dan perbaikan.**
- `verify_clean_env.py` gagal mencetak karakter Unicode di konsol cp1252;
  stdout/stderr dipaksa UTF-8 dan kode ANSI dibersihkan. Seluruh langkah uji
  sudah lulus sebelum kegagalan pencetakan.
- `verify_readme.py` memberi negatif palsu untuk `DATABASE_URL` yang ditulis
  sebagai contoh opsional; baris `# KEY=` kini dihitung terdokumentasi.

**Keterbatasan yang dicatat.**
Target macro-F1 0,75 tidak tercapai (0,5635) dan kelas netral tetap gagal
(warisan Fase 3); label berbasis rating, Cohen's kappa tidak tersedia;
kerentanan dependensi pengembangan; token di `localStorage`; satu peran admin;
prediksi massal sinkron; uji UI satu peramban; belum ada konfigurasi produksi
(reverse proxy/TLS); dependensi transitif Python belum dikunci.

**Hasil.** `scripts/run_blackbox.py`, `scripts/verify_readme.py`,
`scripts/verify_clean_env.py`, `scripts/check_consistency.py`,
`artifacts/metrics/phase7_*.json`, `reports/phase_7_pytest*.log`,
`reports/phase_7_blackbox.log`, `docs/figures/phase7-01..09*.png`,
`reports/phase_7.md`; README, `docs/metodologi_crispdm.md`, dan log ini
diperbarui.

---

## 2026-11-06 - Eksperimen v2: model teks tanpa mengubah label

**Konteks.** Pengguna menemukan ulasan bintang 5 yang isinya netral/negatif dan
meminta model menganalisis kalimat, bukan rating. Ditegaskan bahwa rating bukan
fitur inferensi; rating hanya sumber label. Pengguna memilih “ganti model saja,
label tetap rating”.

**Protokol.** Hanya 4.965 baris latih; 1.242 baris uji tidak dimuat. 5-fold
StratifiedKFold, macro-F1, GridSearchCV 37 kombinasi. Kandidat: Logistic
Regression kata, Logistic Regression kata+char, LinearSVC kata, ComplementNB
kata. Ditambah grouped CV dan pembanding v1 pada fold yang sama.

**Hasil.**
- Terpilih Logistic Regression kata (C=1,0; balanced; min_df=2;
  max_features=10.000; sublinear_tf) — CV 0,6031 ± 0,0168, OOF 0,6032.
- v1 pada fold yang sama: CV 0,6001, OOF 0,5999.
- F1 netral naik 0,1536 → 0,2064; recall netral 12,7% → 26,1%; precision
  netral masih 17,1%.
- Akurasi OOF turun 0,7766 → 0,7355 karena v2 lebih sering memprediksi netral.
- Grouped CV: v2 0,6003; v1 0,5904 (v1 lebih diuntungkan duplikat).
- Kenaikan macro-F1 +0,003, lebih kecil dari simpangan baku ±0,0168; belum
  bisa disebut perbaikan nyata.

**Keputusan.** v2 disimpan terpisah dan belum diaktifkan. v1 tetap model
produksi/skripsi. Tidak ada skor data uji untuk v2 dan data uji tidak dievaluasi
ulang.

**Berkas.** `ml/train_v2.py`, `models/sentiment_v2.joblib`,
`models/model_card_v2.json`, `artifacts/metrics/v2_cv_results.json`,
`artifacts/metrics/v2_oof_predictions.csv`,
`reports/model_v2_experiment.md`.

**Keterbatasan.** Label tetap rating-derived; netral masih lemah; perbaikan
belum diuji pada data baru. Perbaikan nyata memerlukan label berbasis teks dan
test set baru yang disegel.


---

## 2026-11-06 - Pilot pelabelan teks 300 ulasan

**Konteks.** Pengguna memilih mengganti label rating dengan label berbasis isi
kalimat dan menyetujui pilot 300 ulasan sebelum relabeling penuh.

**Protokol.** Sampel 300 ulasan unik hanya dari split latih (0 baris uji).
Pelabelan memakai `--blind` sehingga rating disembunyikan. Komposisi: 16 teks
berlabel rating ganda, 57 negatif biasa, 35 negatif kontradiktif, 57 positif
biasa, 35 positif kontradiktif, 100 rating 3.

**Hasil.**
- Kesesuaian rating vs teks 49,33%; Cohen's kappa 0,2433.
- Label teks: negatif 221, positif 51, netral 28; sarkasme 0.
- Rating negatif hampir selalu dikonfirmasi (92/99).
- 94 dari 104 ulasan rating 3 dilabeli negatif.
- 35 dari 97 ulasan rating positif dilabeli negatif.
- Positif kontradiktif hanya 5,71% sesuai; negatif biasa 98,25% sesuai.

**Keputusan.** Bukti awal mendukung relabeling, tetapi skala penuh ditahan sampai
definisi netral dipertegas dan (idealnya) ada kappa antar-manusia. v1 tetap model
produksi; test set resmi tidak disentuh.

**Berkas.** `reports/pilot_label_agreement.md`,
`artifacts/metrics/pilot_label_agreement.json`,
`artifacts/metrics/pilot_label_disagreements.csv`,
`scripts/prepare_labeling_pilot.py`, `scripts/compute_pilot_agreement.py`.

**Keterbatasan.** Sampel diperkaya kasus kontradiktif sehingga kappa adalah
diagnostik, bukan estimasi populasi. Belum ada kappa antar-manusia, sehingga
penyimpangan belum bisa dipisahkan antara rating yang buruk dan ambang netral
pelabel.

---

## 2026-11-06 - Uji kappa antar-manusia 60 ulasan

**Konteks.** Kappa pilot 0,2433 mengukur rating vs teks dan belum memisahkan
kualitas label manusia. Pengguna memilih uji keandalan antar-manusia dan
menetapkan netral = tidak ada polaritas sama sekali.

**Protokol.** 60 ulasan dari pilot, distratifikasi 20 netral / 20 positif /
20 negatif berdasarkan label pilot (bukan sampel acak). Dua pelabel melabeli
ulang secara segar dan terpisah dengan panduan yang sama; rating dikosongkan.
Aturan netral dipertegas: campuran pujian+keluhan bukan netral otomatis.

**Hasil.**
- Kesesuaian antar-manusia 95,00%; Cohen's kappa 0,9249 (target 0,60 terpenuhi).
- Per kelas: positif 95,24%, netral 85,00%, negatif 90,91%.
- Hanya 3 ketidaksesuaian; dua di antaranya teks sangat ambigu, satu ulasan
  campuran yang menurut aturan baru seharusnya negatif.
- Label pilot lama vs label segar: 91,67% (kappa 0,875) dan 90,00% (kappa 0,850).
  Perubahan aturan netral hanya menggeser sedikit label.

**Keputusan.** Label teks dinilai andal. Penyimpangan rating-vs-teks 0,2433
tidak disebabkan pelabel yang tidak konsisten. Relabeling skala penuh dapat
dilanjutkan dengan panduan ini.

**Berkas.** `artifacts/metrics/human_kappa_60.json`,
`artifacts/metrics/human_kappa_60_disagreements.csv`,
`data/labeling/pilot_reliability_60*.csv`,
`scripts/prepare_reliability_subset.py`, `scripts/compute_human_kappa.py`,
`reports/pilot_label_agreement.md`.

**Keterbatasan.** Subset 20/20/20 dan pilot sama-sama bukan sampel acak populasi,
sehingga kappa adalah diagnostik keandalan, bukan estimasi prevalensi. Pelabel 1
adalah orang yang sama dengan pelabel pilot, jadi efek ingatan belum sepenuhnya
hilang.

---

## 2026-11-06 - Relabeling 2.000 dibatalkan; diagnostik v1 pada label teks

**Konteks.** Setelah kappa antar-manusia 0,9249, sampel relabeling 2.000 ulasan
disiapkan. Pengguna membatalkannya karena waktu dan tenaga. Tidak ada label v3
yang tersimpan (0 dari 2.000). Sebagai gantinya dipilih diagnostik memakai 300
label teks yang sudah ada.

**Protokol diagnostik.** Pipeline v1 (TF-IDF kata 1-2 gram, min_df=5,
max_features=5.000; LinearSVC C=0,1 class_weight=balanced; kalibrasi sigmoid
cv=5) dilatih ulang pada split latih lama. Seluruh 300 teks pilot dikeluarkan
(380 baris termasuk duplikat), menyisakan 4.585 baris latih. Uji pada 300 label
teks pilot. Test set resmi 1.242 baris tidak dimuat.

**Hasil.**
- Akurasi 0,8433; macro-F1 0,5566; weighted-F1 0,8093.
- F1 positif 0,7424 (P 0,6049; R 0,9608).
- F1 negatif 0,9273 (P 0,9315; R 0,9231).
- F1 netral 0,0000; model tidak memprediksi netral satu kali pun.
- Proxy rating langsung: akurasi 0,4933; macro-F1 0,4483.
- Baseline mayoritas (negatif): akurasi 0,7367; macro-F1 0,2828.
- Confusion matrix (baris=teks): positif 49/0/2, netral 15/0/13,
  negatif 17/0/204.

**Keputusan.** v1 tetap model produksi dan skripsi. Pilot 300, kappa 0,2433 vs
0,9249, dan diagnostik ini dilaporkan sebagai temuan kualitas label serta
batasan penelitian. Relabeling penuh menjadi future work.

**Berkas.** `ml/diagnose_v1_on_text_pilot.py`,
`artifacts/metrics/v1_on_text_pilot.json`,
`artifacts/metrics/v1_on_text_pilot_predictions.csv`,
`reports/v1_text_pilot_diagnostic.md`,
`data/labeling/v3_2000_metadata.json` (status cancelled).

**Keterbatasan.** Sampel pilot diperkaya kasus kontradiktif dan rating 3; hanya
300 ulasan dan 28 netral; hasil bukan estimasi populasi dan tidak menggantikan
skor uji resmi v1. Eksklusi duplikat hanya berdasarkan teks ternormalisasi,
sehingga near-duplicate masih mungkin ada.

---

## 2026-11-08 - Eksperimen Jalur A: menaikkan macro-F1 tanpa label baru

**Konteks.** Pengguna meminta strategi mencapai target PRD macro-F1 ≥ 0,75 tanpa
pelabelan baru. Diuji threshold tuning, two-stage netral, dan fitur kata+karakter
pada split latih saja.

**Protokol.** 4.965 baris latih; test set resmi 1.242 baris tidak dimuat.
5-fold stratified CV, `random_state=42`. Threshold tuning OOF dilaporkan
optimistis; nested CV dipakai untuk estimasi jujur LR + threshold.

**Hasil OOF.**
- LinearSVC v1: macro-F1 0,5999; F1 netral 0,1536.
- LogReg v2: 0,6032; F1 netral 0,2064.
- LogReg kata+char: 0,6015; F1 netral 0,1902.
- Two-stage: 0,5918; F1 netral 0,2074.
- LogReg + threshold (optimistis): 0,6056; F1 netral 0,2112.
- Two-stage + threshold (optimistis): 0,5993; F1 netral 0,2015.
- Nested LogReg + threshold: 0,6032 ± 0,0150; F1 netral 0,1980 ± 0,0377.

**Kesimpulan.** Tidak ada metode tanpa label baru yang memberi kenaikan berarti.
Plafon tetap sekitar 0,60. Untuk mencapai 0,75, F1 netral harus naik ke sekitar
0,56; itu memerlukan perbaikan label netral dan test set teks baru, bukan
pergantian algoritma atau threshold.

**Berkas.** `ml/experiment_v3_cv.py`, `artifacts/metrics/v3_cv_experiments.json`,
`reports/v3_cv_experiments.md`.

**Keterbatasan.** Semua angka adalah CV pada label rating, bukan skor data uji.
Threshold tuning OOF cenderung optimistis; nested CV adalah estimasi yang lebih
jujur. Test set resmi dan v1 tidak diubah.

---

## 2026-11-08 - Keputusan final: v1 dipertahankan, target 0,75 tidak tercapai

**Keputusan.** Model final skripsi dan produksi tetap **v1 (`linear_svc-v1`)**.
v2 tidak diaktifkan. Tidak ada v3 karena pelabelan ulang dibatalkan. Data uji
resmi, `artifacts/metrics/final_evaluation_done.json`, dan model card v1 tidak
diubah. *(Catatan: setelah entri ini, dilakukan relabeling netral 305 teks dan
v3 diagnostik; lihat entri berikutnya. v3 tetap tidak diaktifkan.)*

**Alasan.** Target PRD macro-F1 >= 0,75 tidak tercapai. Hasil resmi v1: akurasi
0,8100, macro-F1 0,5635, F1 netral 0,0000. Kandidat terbaik di data uji
(Logistic Regression) hanya 0,6088. Pemeriksaan lanjutan menunjukkan penyebab
utamanya kualitas label: kappa rating vs teks 0,2433, sedangkan kappa
antar-manusia 0,9249. Sebanyak 94 dari 104 ulasan rating 3 pada pilot ternyata
negatif. Eksperimen tanpa label baru berhenti pada plafon macro-F1 0,6032 +
0,0150 dengan F1 netral 0,1980 + 0,0377.

**Konsekuensi.** Target 0,75 dilaporkan tidak tercapai apa adanya. Untuk
mencapainya secara sah diperlukan pelabelan ulang teks (khususnya netral) dan
test set teks baru yang disegel; ini dicatat sebagai future work, bukan hasil.

**Berkas.** `reports/final_model_decision.md`; rujukan bukti
`reports/pilot_label_agreement.md`, `reports/v1_text_pilot_diagnostic.md`,
`reports/v3_cv_experiments.md`.

**Keterbatasan.** Semua angka CV bukan skor data uji. Tidak ada klaim bahwa
perbaikan algoritma dapat mencapai 0,75 tanpa perbaikan label.

---

## 2026-11-08 - Relabeling kandidat netral dimulai

**Konteks.** Pengguna menyetujui relabeling teks netral setelah eksperimen
Jalur A menunjukkan plafon macro-F1 sekitar 0,60 dan F1 netral sekitar 0,20.

**Sampel.** Hanya split latih. Kandidat netral = 418 baris berlabel netral
(rating 3); 416 teks unik. Sebanyak 112 baris sudah tercakup pilot 300 dan
memakai label teks pilot. Sisa 305 teks unik disiapkan untuk dilabeli ulang
secara blind (rating dan label lama disembunyikan).

**Berkas.** `scripts/prepare_labeling_neutral.py`,
`data/labeling/neutral_relabel.csv`, `neutral_relabel_key.csv`,
`neutral_relabel_metadata.json`. Label akan disimpan di
`neutral_relabel_labels.csv`.

**Status.** Pelabelan berjalan di `http://127.0.0.1:8771`; 0/305 saat dimulai.
Test set resmi dan model v1 tidak diubah. Pelatihan ulang menunggu label selesai.

---

## 2026-11-08 - Hasil relabeling netral: belum meningkat

**Label.** 305/305 teks selesai dilabeli: negatif 266, netral 37, positif 2.
Setelah 305 label menggantikan label rating, data latih hanya menyisakan 37
contoh netral (0,8%).

**Hasil uji pilot teks (bukan test set resmi).**

| Model | Akurasi | Macro-F1 | F1 netral | Netral benar |
| --- | ---: | ---: | ---: | ---: |
| v1 LinearSVC + label netral koreksi | 0,8567 | 0,5675 | 0,0000 | 0/28 |
| LogReg kata | 0,8333 | 0,5493 | 0,0000 | 0/28 |
| LogReg kata+char | 0,8133 | 0,5357 | 0,0000 | 0/28 |
| Baseline v1 (label rating) | 0,8433 | 0,5566 | 0,0000 | 0/28 |

**Temuan.** Model tetap tidak memprediksi netral. Selain jumlah netral yang
sangat sedikit, 17 dari 37 label netral baru masih memuat keluhan eksplisit
(mis. "agak eror dikit", "lemot banget", "sering eror"). Label pilot juga
serupa: 11 dari 28 netral memuat kata negatif. Artinya label netral belum
konsisten dengan aturan "netral hanya jika tanpa polaritas".

**Keputusan.** Belum ada model v3 final. Perlu keputusan definisi netral dan
peninjauan ulang label. Test set resmi dan v1 tidak diubah.

**Berkas.** `ml/train_v3_neutral_relabel.py`,
`artifacts/metrics/v3_neutral_relabel.json`,
`artifacts/metrics/v3_neutral_relabel_predictions.csv`,
`reports/v3_neutral_relabel.md`.

---

## 2026-11-08 - Review 37 label netral: kelas netral terlalu langka

**Review.** Dari 37 label netral, 25 berubah (24 negatif, 1 positif) dan 12
tetap netral. Distribusi final 305 teks: 290 negatif, 12 netral, 3 positif.

**Pelatihan ulang.** Setelah 380 baris pilot dikeluarkan, data latih 4.585 baris
hanya memuat **12 netral (0,26%)**. Hasil uji pilot teks:

| Model | Akurasi | Macro-F1 | F1 netral | Netral benar |
| --- | ---: | ---: | ---: | ---: |
| v1 LinearSVC + label final | 0,8600 | 0,5717 | 0,0000 | 0/28 |
| LogReg kata | 0,8333 | 0,5486 | 0,0000 | 0/28 |
| LogReg kata+char | 0,8233 | 0,5409 | 0,0000 | 0/28 |
| Baseline v1 (label rating) | 0,8433 | 0,5566 | 0,0000 | 0/28 |

**Temuan.** Model tetap tidak memprediksi netral. Kenaikan macro-F1 0,015
berasal dari positif/negatif, bukan netral. Dengan definisi ketat, kelas netral
terlalu langka untuk dipelajari model 3 kelas; target 0,75 yang menuntut F1
netral sekitar 0,56 tidak realistis.

**Keputusan.** Menunggu keputusan pengguna: berhenti dengan v1 final, atau
melonggarkan definisi netral dan melabeli lebih banyak data. Test set resmi dan
v1 tidak diubah.

**Berkas.** `scripts/prepare_neutral_review.py`,
`scripts/merge_neutral_review.py`, `data/labeling/neutral_relabel_labels_final.csv`,
`data/labeling/neutral_review_changes.csv`,
`data/labeling/neutral_review_result.json`,
`artifacts/metrics/v3_neutral_reviewed.json`,
`reports/v3_neutral_reviewed.md`.

---

## 2026-11-08 - Diagnostik Random Forest

**Tujuan.** Menguji apakah algoritma non-linear (Random Forest) dapat menembus
plafon macro-F1 sekitar 0,60 dan mendeteksi netral.

**Protokol.** Hanya split latih; test set resmi tidak dimuat. 5-fold
StratifiedGroupKFold dengan grup teks ternormalisasi. Dua skenario label:
rating asli (4.965 baris) dan netral ketat (4.585 baris, 12 netral). Semua model
memakai TF-IDF kata yang sama.

**Hasil CV.**

| Skenario | Model | Macro-F1 | F1 netral | Prediksi netral | Waktu |
| --- | --- | ---: | ---: | ---: | ---: |
| rating | LinearSVC | 0,5896 ± 0,0100 | 0,1256 | 275 | 5,0 s |
| rating | LogReg | 0,5995 ± 0,0075 | 0,1974 | 648 | 6,3 s |
| rating | Random Forest | 0,5504 ± 0,0193 | 0,0268 | 43 | 31,4 s |
| netral ketat | LinearSVC | 0,5998 ± 0,0482 | 0,0667 | 13 | 5,4 s |
| netral ketat | LogReg | 0,5981 ± 0,0426 | 0,0571 | 18 | 4,8 s |
| netral ketat | Random Forest | 0,5684 ± 0,0072 | 0,0000 | 1 | 21,8 s |

Uji pilot 300 label teks: LinearSVC 0,5745; LogReg 0,5486; Random Forest
0,5508. Ketiganya mendeteksi 0 dari 28 netral.

**Temuan.** Random Forest lebih rendah 0,03-0,05 macro-F1 dibanding model linear
pada kedua skenario, F1 netralnya 0,0000 pada label ketat, dan 5-6 kali lebih
lambat. Ini menguatkan bahwa hambatan utama adalah definisi dan kelangkaan
netral, bukan bentuk algoritma.

**Berkas.** `ml/diagnose_random_forest.py`,
`artifacts/metrics/random_forest_diagnostic.json`,
`reports/random_forest_diagnostic.md`.
