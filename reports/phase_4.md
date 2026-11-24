# Laporan Fase 4 — Back-end API

Tanggal eksekusi: **3 November 2026**
Status gerbang: **LULUS DENGAN CATATAN — verifikasi dengan MySQL 8 ditunda ke Fase 5**
Pemetaan CRISP-DM: **Deployment** (fase ke-6 dari 6). Lihat `docs/metodologi_crispdm.md`.

> **Catatan label.** API ini melayani model Fase 3 yang dilatih dengan label
> berbasis rating (`label_source=rating_fallback`). Probabilitas dan prediksi yang
> dikembalikan mewarisi keterbatasan tersebut, terutama kelas **netral** yang pada
> data uji memiliki F1 = 0,0000. API **tidak** memperbaiki atau menyembunyikan
> keterbatasan itu; nilai keyakinan selalu ikut dikembalikan.

**Angka kunci:**

| Hal | Nilai |
| --- | --- |
| Endpoint `/api` | 12 (plus `GET /` sebagai informasi) |
| Path pada OpenAPI | 13 |
| Tes API | **34/34 lulus** (`reports/phase_4_pytest.log`) |
| Seluruh tes proyek | **43/43 lulus** (`reports/phase_4_pytest_all.log`) |
| Uji asap HTTP nyata | Lulus pada port 8013 dengan SQLite sementara |
| Basis data produksi | MySQL 8 — **belum diuji**, dijadwalkan Fase 5 |

---

## 1. Lingkup dan batasan fase

Fase 4 membangun lapisan aplikasi yang memakai model Fase 3:

- REST API FastAPI dengan dokumentasi OpenAPI otomatis.
- Autentikasi admin berbasis JWT dan kata sandi bcrypt.
- Prediksi tunggal (publik) dan prediksi massal CSV (admin).
- Riwayat prediksi, daftar/filter ulasan, impor ulasan, statistik, dan info model.
- Format galat seragam `{"detail": "..."}` berbahasa Indonesia.
- Pemuatan model sekali saat aplikasi start, bukan per permintaan.

Yang **tidak** termasuk Fase 4 dan tetap menjadi pekerjaan Fase 5: skema MySQL
(`db/schema.sql`), pembuatan database, migrasi/seed pada MySQL nyata, serta
verifikasi end-to-end terhadap MySQL. Sesuai PRD, Fase 5 adalah "Database MySQL".

## 2. Arsitektur dan struktur berkas

```text
backend/
├── __init__.py
└── app/
    ├── __init__.py
    ├── main.py                 # app factory, lifespan, CORS, router
    ├── config.py               # Settings dari .env (pydantic-settings)
    ├── database.py             # engine, SessionLocal, get_db
    ├── models.py               # ORM: users, models, reviews, predictions
    ├── schemas.py              # skema Pydantic masukan/keluaran
    ├── security.py             # bcrypt, JWT HS256, require_admin
    ├── errors.py               # handler galat seragam
    ├── services/
    │   ├── model_service.py    # muat joblib + model card, prediksi
    │   └── prediction_service.py # model aktif & pencatatan prediksi
    └── routers/
        ├── health.py
        ├── auth.py
        ├── predict.py
        ├── predictions.py
        ├── reviews.py
        ├── stats.py
        └── model.py
scripts/seed_admin.py           # buat akun admin dari .env
tests/conftest.py               # fixture SQLite in-memory
tests/test_api.py               # 34 tes API
```

Pemisahan lapisan: router hanya menangani HTTP dan validasi, `services/` menangani
model dan basis data, `schemas.py` mengatur kontrak JSON, dan `errors.py`
menyeragamkan bentuk galat.

## 3. Daftar endpoint

| Metode | Path | Akses | Keterangan |
| --- | --- | --- | --- |
| GET | `/` | publik | Informasi aplikasi dan tautan dokumentasi |
| GET | `/api/health` | publik | Status aplikasi, basis data, dan model |
| POST | `/api/auth/login` | publik | Login admin, mengembalikan JWT |
| POST | `/api/predict` | publik | Prediksi satu teks (3–1.000 karakter) |
| POST | `/api/predict/batch` | admin | Prediksi massal dari CSV (`text`) |
| GET | `/api/predictions` | admin | Riwayat prediksi, berhalaman |
| DELETE | `/api/predictions/{prediction_id}` | admin | Hapus satu riwayat prediksi |
| GET | `/api/reviews` | admin | Daftar ulasan dengan filter dan pencarian |
| POST | `/api/admin/reviews/import` | admin | Impor ulasan berlabel dari CSV |
| GET | `/api/stats/summary` | admin | Jumlah dan persentase per label |
| GET | `/api/stats/trend` | admin | Tren bulanan per label |
| GET | `/api/stats/top-words` | admin | Kata terbanyak untuk satu label |
| GET | `/api/model/info` | admin | Metadata, metrik, dan status model aktif |

Dokumentasi interaktif: `/docs`; spesifikasi mesin: `/openapi.json`. Verifikasi
OpenAPI menunjukkan **13 path** (12 endpoint `/api` + `/`), sesuai daftar di atas.

### 3.1 Parameter penting

| Endpoint | Parameter | Aturan |
| --- | --- | --- |
| `/api/predictions`, `/api/reviews` | `page`, `page_size` | `page ≥ 1`, `1 ≤ page_size ≤ 100`, default 20 |
| `/api/reviews` | `label` | `positif`/`netral`/`negatif`; label efektif = `label_manual` bila ada, jika tidak `label_pred` |
| `/api/reviews` | `rating` | 1–5 |
| `/api/reviews` | `date_from`, `date_to` | Tanggal ISO `YYYY-MM-DD` |
| `/api/reviews` | `q` | Pencarian pada `content` dan `content_clean`, maksimal 200 karakter |
| `/api/stats/trend` | `granularity` | Hanya `month` (sesuai PRD) |
| `/api/stats/top-words` | `label`, `n` | Label wajib; `1 ≤ n ≤ 100`, default 15 |

## 4. Autentikasi dan otorisasi

- Kata sandi disimpan sebagai hash **bcrypt** (`passlib[bcrypt]`); teks asli tidak
  pernah disimpan atau dicatat di log.
- Login mengembalikan token **JWT HS256** dengan klaim `sub`, `role`, `iat`, `exp`.
  Masa berlaku mengikuti `ACCESS_TOKEN_EXPIRE_MINUTES` (default **480 menit = 8 jam**).
- Bila username tidak ada, sistem tetap menjalankan verifikasi terhadap hash palsu
  agar waktu respons tidak membocorkan keberadaan username.
- Pesan gagal login selalu sama: `"Username atau password salah."`
- Endpoint admin memakai dependency `require_admin`; token tanpa peran admin
  mendapat **403** `"Akses hanya untuk admin."`, token tidak ada/kedaluwarsa
  mendapat **401** dengan pesan Indonesia.
- `POST /api/predict` sengaja **publik** agar pengunjung dapat mencoba model.
  Prediksi tetap dicatat di tabel `predictions` dengan `user_id = NULL`.
  Tidak ada identitas pengulas yang disimpan, sesuai batasan etika data.

**Keterbatasan yang dicatat.** Token tidak dapat dicabut sebelum kedaluwarsa
(tidak ada *blacklist*/refresh token), dan perubahan peran pengguna baru berlaku
setelah token lama habis. Untuk skripsi ini dapat diterima karena hanya ada satu
peran admin; bila dipakai produksi, perlu token revocation.

## 5. Validasi masukan dan batas berkas

| Objek | Aturan |
| --- | --- |
| Teks prediksi | Di-`strip`; minimal **3**, maksimal **1.000** karakter |
| CSV prediksi massal | Wajib kolom `text`; maksimal **5 MB** dan **2.000** baris; UTF-8 (BOM diterima) |
| CSV impor ulasan | Wajib kolom `source_review_id` dan `content`; maksimal **10 MB** dan **10.000** baris |
| Baris impor | `source_review_id` unik (duplikat di berkas maupun basis data dilewati); `rating` 1–5; `label_*` ∈ {positif, netral, negatif}; `confidence` 0–1; `split` ∈ {train, test, none}; `source` ∈ {gplay, appstore} |
| Tanggal impor | ISO 8601, `YYYY-MM-DD HH:MM:SS`, `YYYY-MM-DD`, atau `DD/MM/YYYY`; tanggal ber-zona diubah ke UTC naif |

Baris impor yang tidak valid **tidak menggagalkan seluruh berkas**; baris tersebut
dihitung di `skipped_invalid` dan pesan kesalahannya dikembalikan (maksimal 20
pesan pertama). Baris duplikat dihitung di `skipped_duplicates`.

Impor ulasan mengisi `content_clean` dengan `clean_text()` dari `core/preprocess.py`
bila kolom itu tidak disediakan, sehingga teks yang masuk tetap melalui
pra-pemrosesan yang sama dengan data latih.

## 6. Format galat seragam

Semua galat dikembalikan sebagai `{"detail": "pesan berbahasa Indonesia"}`.

| Kondisi | Status | Contoh pesan |
| --- | --- | --- |
| Validasi Pydantic | 422 | `Teks minimal 3 karakter.` / `Kolom 'text' wajib diisi.` |
| Kredensial salah / token tidak ada | 401 | `Username atau password salah.` / `Token autentikasi diperlukan.` |
| Bukan admin | 403 | `Akses hanya untuk admin.` |
| Path tidak ditemukan | 404 | `Sumber daya tidak ditemukan.` |
| Metode salah | 405 | `Metode HTTP tidak diizinkan.` |
| Berkas/parameter tidak valid | 400 | `CSV wajib memiliki kolom 'text'.` |
| Basis data mati | 503 | `Basis data tidak tersedia. Coba lagi nanti.` |
| Galat tak terduga | 500 | `Terjadi kesalahan pada server.` |

Handler khusus menangkap `IntegrityError` (409), `OperationalError` (503),
`SQLAlchemyError` (500), dan `Exception` (500). Detail teknis hanya masuk log
server; klien tidak menerima jejak tumpukan atau nama tabel.

## 7. Pemuatan model dan prediksi

- `SentimentModelService` memuat `models/sentiment_v1.joblib` dan
  `models/model_card.json` pada **lifespan** aplikasi. Bila berkas gagal dimuat,
  aplikasi tetap start dan `/api/health` melaporkan `model_loaded=false`; endpoint
  prediksi mengembalikan 503 dengan pesan yang jelas.
- Prediksi memakai `clean_text()` yang sama dengan pelatihan, lalu
  `predict_proba` dari pipeline `CalibratedClassifierCV(LinearSVC, cv=5,
  method='sigmoid')`. Probabilitas dibulatkan 6 desimal dan dijamin memuat ketiga
  kelas; `confidence` adalah probabilitas kelas terpilih.
- Bila model tidak punya `predict_proba`, tersedia jalur cadangan softmax atas
  `decision_function`. Jalur ini **tidak dipakai** model saat ini dan belum diuji
  dengan model nyata; dicatat sebagai kode defensif.
- Saat start, model dari `model_card.json` didaftarkan ke tabel `models` bila belum
  ada, lalu ditandai aktif (`is_active=true`). Prediksi menyimpan `model_id` agar
  hasil dapat dilacak ke versi model.
- Prediksi massal memproses baris satu per satu, mencatat yang berhasil, dan
  mengembalikan `results`, `label_counts`, `average_confidence`, serta `failed`
  untuk baris yang tidak valid. Baris gagal tidak menggagalkan seluruh permintaan.

## 8. Lapisan basis data dan deviasi pengujian

Empat tabel ORM disiapkan: `users`, `models`, `reviews`, `predictions`
(lihat `backend/app/models.py`). Tipe dibuat portabel:

- `Enum` native dengan `values_callable` agar MySQL menyimpan nilai huruf kecil
  (`positif`, bukan `POSITIF`), sedangkan SQLite memakai `VARCHAR + CHECK`.
- `JSON` untuk `models.metrics_json`.
- Indeks `idx_reviews_date`, `idx_reviews_pred`, dan `idx_predictions_created`.
- Pengurutan ulasan memakai `CASE` alih-alih `NULLS LAST` karena MySQL tidak
  mendukung sintaks tersebut.

**Deviasi terkontrol:** tes Fase 4 memakai **SQLite in-memory**, bukan MySQL,
karena MySQL baru dipasang pada Fase 5 (PRD). Konsekuensi yang harus diuji ulang
di Fase 5: perilaku `ENUM` native MySQL, kolasi `utf8mb4`, tipe `JSON`, dan
pembuatan indeks. Model ORM sengaja menghindari fungsi khusus MySQL agar query
yang sama dapat diuji di SQLite. Deviasi ini dicatat di `docs/experiment_log.md`.

## 9. Pengujian otomatis

Perintah dan hasil nyata:

```powershell
python -m pytest tests\test_api.py -q   # 34 passed in 6.23s
python -m pytest -q                     # 43 passed in 6.84s
```

Log: `reports/phase_4_pytest.log` dan `reports/phase_4_pytest_all.log`.
Selisih 43 − 34 = 9 adalah tes pra-pemrosesan Fase 2 yang tetap lulus.

Cakupan 34 tes API:

| Kelompok | Jumlah | Contoh yang diverifikasi |
| --- | ---: | --- |
| Kesehatan dan dokumentasi | 3 | `/api/health` ok, 13 path OpenAPI, `/docs` terbuka |
| Autentikasi | 5 | login benar/salah, 401 tanpa token, 403 non-admin, token palsu |
| Prediksi tunggal | 5 | label valid, jumlah probabilitas = 1, teks kosong/terlalu panjang, tercatat di riwayat |
| Prediksi massal | 4 | CSV valid, kolom salah, berkas kosong, wajib admin |
| Riwayat prediksi | 1 | hapus berhasil, hapus ulang → 404 |
| Ulasan | 7 | daftar, filter label/rating/pencarian, paginasi, impor + duplikat, kolom wajib |
| Statistik | 4 | ringkasan, tren bulanan, kata teratas, label tidak valid |
| Info model | 1 | nama model, CV macro-F1 0,6001, aktif di basis data |
| Galat dan CORS | 3 | 404/405 Indonesia, CORS hanya origin front-end |

Tes memakai **model joblib nyata**, bukan model tiruan, sehingga jalur
pra-pemrosesan → `predict_proba` → penyimpanan benar-benar dieksekusi.

**Bug nyata yang ditemukan tes.** Skema keluaran awalnya memakai
`Literal["positif","netral","negatif"]`. Pydantic v2 menolak nilai ORM berupa
`enum.Enum` (`<Label.POSITIF: 'positif'>`) dengan `literal_error`, sehingga enam
tes gagal (500). Perbaikan: `SentimentLabel` didefinisikan sebagai
`str, enum.Enum` di `schemas.py`, yang menerima enum ORM dan tetap menghasilkan
JSON string. Setelah perbaikan 34/34 lulus. Insiden ini dicatat sebagai temuan
teknis, bukan angka yang disembunyikan.

## 10. Uji asap HTTP nyata

Uji ini menjalankan server uvicorn sungguhan pada port **8013** dengan basis data
SQLite berkas sementara (`C:/Users/ASUS/AppData/Local/Temp/opencode/phase4_smoke.db`).
Tujuannya memastikan aplikasi bekerja lewat HTTP, bukan hanya `TestClient`.
Log: `reports/phase_4_smoke_server.log`.

| Langkah | Hasil nyata |
| --- | --- |
| Buat tabel + `seed_admin.py` | 4 tabel; `Akun admin 'admin' dibuat.` |
| `POST /api/auth/login` | `role=admin`, `expires_in=28800` |
| `POST /api/predict` `"aplikasi bagus dan mudah"` | `label=positif`, `confidence=0.937701`, `model_version=linear_svc-v1`, `clean_text='aplikasi bagus mudah'` |
| `GET /api/predictions` | `total=1` |
| `POST /api/admin/reviews/import` | `inserted=1`, `skipped_duplicates=0`, `skipped_invalid=0` |
| `GET /api/reviews` | `total=1`, `source_review_id=smoke-1` |
| `GET /api/stats/summary` | `total=1`, `negatif=1` (sesuai rating 1) |
| `GET /api/model/info` | `name=linear_svc`, `active_in_db=True`, `cv_macro_f1=0.6001` |
| `GET /api/health` | `status=ok`, `database=connected`, `model_loaded=True` |

## 11. Perilaku saat basis data tidak tersedia

Diuji dengan server nyata pada port 8011 tanpa MySQL (kondisi Fase 4):

| Uji | Hasil |
| --- | --- |
| `GET /api/health` | 200, `status=degraded`, `database=disconnected`, `model_loaded=true` |
| `GET /docs` | 200 |
| `GET /openapi.json` | 200 |
| `POST /api/predict` | **503** `{"detail":"Basis data tidak tersedia. Coba lagi nanti."}` |

Artinya aplikasi **tidak crash** tanpa basis data, dokumentasi tetap dapat dibuka,
dan pengguna mendapat pesan yang dapat dipahami. Model tetap dimuat karena
prediksi tidak membutuhkan MySQL; yang gagal adalah pencatatan riwayat, sehingga
permintaan ditolak secara eksplisit alih-alih mengembalikan hasil yang tidak
tercatat.

## 12. Temuan teknis dan keputusan

1. **Enum ORM vs `Literal` Pydantic** — diganti `str, enum.Enum` (lihat bagian 9).
2. **Model dimuat sekali** — mempercepat respons dan menghindari pembacaan joblib
   per permintaan; status pemuatan tersedia di health check.
3. **Registrasi model otomatis** — `model_card.json` menjadi sumber kebenaran
   versi; model lama dinonaktifkan agar hanya satu model aktif.
4. **Prediksi publik tetap dicatat** dengan `user_id=NULL`; tidak ada identitas
   pengguna yang disimpan.
5. **Batas berkas eksplisit** (5 MB/2.000 baris dan 10 MB/10.000 baris) untuk
   mencegah permintaan raksasa; pembacaan masih dilakukan di memori dan perlu
   streaming bila data tumbuh.
6. **Tanpa rate limiting** pada `/api/predict`. Endpoint publik dapat disalahgunakan;
   untuk skripsi ini diterima, tetapi produksi memerlukan pembatasan laju.
7. **SQLite untuk tes** adalah deviasi sadar; bukan pengganti uji MySQL.

## 13. Artefak yang dihasilkan

```text
backend/app/*.py                     # 7 modul inti + 7 router + 2 service
scripts/seed_admin.py                # seed admin dari .env
tests/conftest.py, tests/test_api.py # 34 tes API
reports/phase_4_pytest.log           # 34 passed
reports/phase_4_pytest_all.log       # 43 passed
reports/phase_4_server.log           # server tanpa MySQL (degraded)
reports/phase_4_smoke_server.log     # server dengan SQLite (alur penuh)
```

## 14. Gerbang fase

| Kriteria | Status | Bukti |
| --- | --- | --- |
| Seluruh endpoint PRD tersedia | **LULUS** | 12 endpoint `/api` + `/`; 13 path OpenAPI |
| Autentikasi JWT dan pembatasan admin | **LULUS** | 5 tes auth; login nyata `expires_in=28800` |
| Validasi masukan dan batas berkas | **LULUS** | tes teks, CSV, impor, paginasi |
| Galat seragam berbahasa Indonesia | **LULUS** | tes 404/405/422/401/403/503 |
| Model dimuat saat start dan dipakai | **LULUS** | health `model_loaded=true`; prediksi nyata |
| Prediksi tunggal dan massal | **LULUS** | 5 + 4 tes; uji asap batch impor |
| Riwayat, ulasan, statistik, info model | **LULUS** | 1 + 7 + 4 + 1 tes |
| Tes otomatis lulus | **LULUS** | 34/34 API; 43/43 total |
| Uji asap HTTP nyata | **LULUS** | port 8013, alur login → prediksi → impor → statistik |
| Berjalan penuh di MySQL 8 | **BELUM DIUJI** | dijadwalkan Fase 5 |

**Status: LULUS DENGAN CATATAN.** Seluruh fungsi API yang menjadi lingkup Fase 4
bekerja dan teruji, termasuk lewat HTTP nyata. Catatan utamanya: verifikasi
terhadap MySQL 8, skema `db/schema.sql`, dan `utf8mb4` belum dilakukan karena
memang menjadi lingkup Fase 5. Kontrak API di laporan ini menjadi acuan Fase 6
(front-end).

## 15. Yang harus diselesaikan di Fase 5

1. Menulis `db/schema.sql` yang konsisten dengan `backend/app/models.py`
   (nama enum `user_role`, `sentiment_label`, `review_source`, `review_split`;
   kolom `JSON`; indeks; `utf8mb4_unicode_ci`).
2. Membuat database `sentimen_kai` dan memasang skema.
3. Menjalankan `python scripts\seed_admin.py` pada MySQL nyata.
4. Mengulang uji asap yang sama terhadap MySQL dan memastikan `health=ok`.
5. Menguji teks Indonesia sepanjang 1.000 karakter untuk memastikan `utf8mb4`
   tidak memotong karakter.
6. Bila ada perbedaan perilaku MySQL vs SQLite, memperbaikinya di lapisan ORM
   **tanpa** mengubah kontrak API dan tanpa mengevaluasi ulang model.
