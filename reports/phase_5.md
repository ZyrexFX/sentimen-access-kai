# Laporan Fase 5 — Database MySQL

Tanggal eksekusi: **3 November 2026**
Status gerbang: **LULUS DENGAN CATATAN**
Pemetaan CRISP-DM: **Deployment** (fase ke-6 dari 6). Lihat `docs/metodologi_crispdm.md`.

> **Catatan label.** Basis data menyimpan label referensi dari rating
> (`label_source=rating_fallback`) di kolom `reviews.label_manual`. Kolom
> `reviews.label_pred` sengaja dibiarkan `NULL` karena bukan hasil prediksi model.
> Tidak ada identitas pengulas (nama, foto, akun) yang disimpan.

**Angka kunci:**

| Hal | Nilai |
| --- | --- |
| Versi MySQL | **8.0.36** (Windows, binary resmi) |
| Database | `sentimen_kai`, `utf8mb4` / `utf8mb4_unicode_ci` |
| Tabel | 4: `users`, `models`, `reviews`, `predictions` |
| Ulasan diimpor | **6.207** (0 duplikat, 0 tidak valid) |
| Distribusi label | negatif 3.281 · positif 2.403 · netral 523 |
| Split | train 4.965 · test 1.242 |
| Model terdaftar | 1 baris (`linear_svc`, `v1`, aktif, CV macro-F1 0,6001) |
| Uji asap API + MySQL | **lulus** (`reports/phase_5_smoke.log`) |
| Tes otomatis | **43/43 lulus** (`reports/phase_5_pytest.log`) |
| ERD | `db/ERD.png` (dibuat dari `db/generate_erd.py`) |

---

## 1. Lingkup dan batasan fase

Fase 5 memindahkan basis data aplikasi dari SQLite sementara (dipakai pada Fase 4)
ke **MySQL 8** yang sesungguhnya. Lingkupnya:

- Menulis `db/schema.sql` sebagai sumber kebenaran skema.
- Menyelaraskan `backend/app/models.py` dengan skema tersebut (nama tabel, kolom,
  `ENUM`, indeks, unique key, foreign key, dan `CHECK`).
- Membuat database `sentimen_kai` dan akun aplikasi dengan hak terbatas.
- Memasang skema, membuat akun admin, dan mengimpor 6.207 ulasan berlabel.
- Menjalankan uji asap HTTP terhadap API yang benar-benar memakai MySQL.
- Menyediakan skrip menyalakan/mematikan instance MySQL lokal untuk pengembangan.

Yang **tidak** termasuk Fase 5: front-end (Fase 6), pengujian menyeluruh dan
dokumentasi akhir (Fase 7), serta perubahan model atau evaluasi ulang data uji.

## 2. Skema basis data

Berkas: [`db/schema.sql`](../db/schema.sql). Skrip bersifat idempoten
(`CREATE ... IF NOT EXISTS`) dan tidak menghapus data. Skrip dijalankan ulang
setelah impor tanpa mengubah jumlah baris (6.207 ulasan, 1 model, 1 pengguna);
log: `reports/phase_5_schema_rerun.log`.

### 2.1 Tabel

| Tabel | Isi | Kunci penting |
| --- | --- | --- |
| `users` | Akun admin/pengguna. Kata sandi selalu hash bcrypt. | PK `id`; UQ `username` |
| `models` | Registri versi model dan metriknya. | PK `id`; UQ (`name`, `version`) |
| `reviews` | Ulasan bersih + label referensi + split. | PK `id`; UQ `source_review_id`; FK `model_id` |
| `predictions` | Riwayat prediksi API. | PK `id`; FK `user_id`, `model_id` |

### 2.2 Tipe dan constraint

- Semua tabel `InnoDB`, `utf8mb4`, `utf8mb4_unicode_ci`.
- Label memakai `ENUM('positif','netral','negatif')`; sumber `ENUM('gplay','appstore')`;
  split `ENUM('train','test','none')`.
- `CHECK` ditegakkan MySQL 8.0.16+:
  - `chk_reviews_rating`: `rating` `NULL` atau 1–5.
  - `chk_reviews_confidence`: `confidence` `NULL` atau 0–1.
  - `chk_predictions_confidence`: `confidence` 0–1.
- Foreign key:
  - `reviews.model_id → models.id` (`ON DELETE SET NULL`).
  - `predictions.user_id → users.id` (`ON DELETE SET NULL`).
  - `predictions.model_id → models.id` (`ON DELETE RESTRICT`).
- Indeks: `idx_reviews_date`, `idx_reviews_pred`, `idx_predictions_created`,
  ditambah indeks otomatis untuk unique key dan foreign key.

### 2.3 ERD

![ERD](../db/ERD.png)

ERD menunjukkan empat entitas dan tiga relasi foreign key. `predictions.user_id`
boleh `NULL` karena prediksi publik tidak memerlukan login.

## 3. Penyiapan MySQL 8

### 3.1 Kondisi mesin

- MySQL Server 8.0.36 sudah terpasang di
  `C:\Program Files\MySQL\MySQL Server 8.0`.
- Service Windows `MySQL80` berstatus **Stopped** dan tidak dapat dinyalakan tanpa
  hak administrator. Karena itu proyek memakai **instance terpisah**:

  - binary: `C:\Program Files\MySQL\MySQL Server 8.0\bin\mysqld.exe`
  - datadir: `mysql-data/` (di dalam repo, *gitignored*)
  - port: `3306`, hanya `127.0.0.1`
  - konfigurasi: `%TEMP%\sentimen-kai-mysql.ini`

  Nama folder datadir **tidak diawali titik**. Ini bukan pilihan gaya: MySQL
  8.0.36 Windows gagal start bila datadir berada di folder seperti
  `.mysql-data` (lihat bagian 6).

  Instance ini tidak menyentuh datadir service bawaan sehingga data pengguna lain
  tetap aman.

### 3.2 Akun

| Akun | Hak | Keterangan |
| --- | --- | --- |
| `root@localhost` | semua | Hanya untuk administrasi lokal; password kosong, bind 127.0.0.1 |
| `sentimen_app@localhost` | `sentimen_kai.*` | Dipakai aplikasi; password acak di `.env` |
| `sentimen_app@127.0.0.1` | `sentimen_kai.*` | Varian host untuk koneksi TCP |

Password `sentimen_app` dibuat acak, disimpan hanya di `.env` (gitignored), dan
tidak pernah ditulis di laporan atau log. Instance root tanpa password hanya
menerima koneksi dari loopback; ini memadai untuk pengembangan lokal tetapi
**bukan** konfigurasi produksi.

### 3.3 Langkah yang dijalankan

Inisialisasi datadir (`scripts\mysql_local.ps1 init`) dan pembuatan akun
`sentimen_app` dilakukan sekali di awal; perintah lengkapnya ada di
[`db/README.md`](../db/README.md). Setelah itu urutan berikut dijalankan:

```powershell
# 1. Nyalakan instance lokal
powershell -ExecutionPolicy Bypass -File scripts\mysql_local.ps1 start

# 2. Pasang skema
Get-Content db\schema.sql -Raw -Encoding UTF8 |
  mysql -h 127.0.0.1 -P 3306 -u root --skip-password --default-character-set=utf8mb4

# 3. Buat akun admin dari .env
.\.venv\Scripts\python.exe scripts\seed_admin.py

# 4. Impor ulasan + split
.\.venv\Scripts\python.exe scripts\import_reviews.py
```

`requirements.txt` ditambah `cryptography==43.0.1` karena PyMySQL memerlukannya
untuk autentikasi `caching_sha2_password` MySQL 8. Tanpa paket itu koneksi gagal
dengan `RuntimeError: 'cryptography' package is required`.

## 4. Impor data

Skrip: `scripts/import_reviews.py`. Sumber: `data/processed/reviews_labeled.csv`
dan `data/splits/split_ids.csv`. Impor memakai batch 500 baris dan melewati
`source_review_id` yang sudah ada.

| Tahap | inserted | skipped_duplicates | skipped_invalid |
| --- | --- | --- | --- |
| Dry-run | 6.207 | 0 | 0 |
| Impor nyata | **6.207** | **0** | **0** |

Verifikasi langsung di MySQL:

```text
total_reviews = 6207
label_manual: negatif 3281, positif 2403, netral 523
split: train 4965, test 1242
users = 1
max_chars(content) = 500
```

`models` berisi 1 baris setelah API pertama kali start; model aktif didaftarkan
otomatis oleh lifespan aplikasi (bukan oleh skrip impor).

Pemetaan label: CSV `label` → `reviews.label_manual`, karena skema PRD tidak
memiliki kolom `label_source`. Ini label referensi berbasis rating, **bukan**
anotasi manusia. `label_pred` tetap `NULL` sampai model memprediksi ulasan
tersebut. Provenance tetap tercatat di CSV dan `models/model_card.json`.

## 5. Uji asap API terhadap MySQL

Uji asap dijalankan pada port **8014** dengan MySQL nyata (bukan SQLite).
Log lengkap: `reports/phase_5_smoke.log`. Ringkasan:

```text
HEALTH status=ok db=connected model=True
LOGIN role=admin expires_in=28800
PREDICT label=positif confidence=0.943334 clean='aplikasi bagus nyaman tiket kereta cepat'
HISTORY total=1 emoji_roundtrip=True
LONG_TEXT chars=1000 label=positif
VALIDATION 1001 chars -> 422
REVIEWS total=6207 pages=311
REVIEWS label=negatif total=3281
SUMMARY total=6207 counts={'positif': 2403, 'netral': 523, 'negatif': 3281} avg_rating=2.74
TREND points=12 first=2025-12 last=2026-11
TOP_WORDS negatif total=3281 -> aplikasi:1794, tiket:1705, tidak_bisa:1021, pesan:594, kereta:533
MODEL name=linear_svc version=v1 active_in_db=True cv_macro_f1=0.6001
CLEANUP deleted=2 prediksi uji
HASIL: SEMUA PEMERIKSAAN LULUS
```

Yang dibuktikan uji ini:

1. Koneksi SQLAlchemy → PyMySQL → MySQL 8 berhasil, termasuk autentikasi
   `caching_sha2_password`.
2. Tabel `ENUM` MySQL mengembalikan nilai yang benar ke Pydantic.
3. Teks beremoji dan teks 1.000 karakter tersimpan utuh; 1.001 karakter ditolak
   dengan **422**.
4. Agregasi statistik dihitung dari 6.207 baris MySQL dan cocok dengan dataset.
5. Registri model aktif terbaca dari tabel `models`.

### 5.1 Bukti constraint

Dua percobaan penyisipan data tidak valid ditolak oleh MySQL:

```text
-- rating = 9
ERROR 3819 (HY000): Check constraint 'chk_reviews_rating' is violated.
-- confidence = 1.5
ERROR 3819 (HY000): Check constraint 'chk_predictions_confidence' is violated.
```

Tidak ada baris uji yang tersisa (`reviews` tetap 6.207, `predictions` tetap 0).
Log: `reports/phase_5_check_constraint.log`. Struktur tabel hasil
`SHOW CREATE TABLE` ada di `reports/phase_5_show_create.log`.

## 6. Instance lokal dan workaround restart

### 6.1 Skrip operasional

`scripts/mysql_local.ps1` menyediakan empat aksi:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\mysql_local.ps1 init
powershell -ExecutionPolicy Bypass -File scripts\mysql_local.ps1 start
powershell -ExecutionPolicy Bypass -File scripts\mysql_local.ps1 status
powershell -ExecutionPolicy Bypass -File scripts\mysql_local.ps1 stop
```

`init` membuat datadir baru (sekali saja). `start` menulis konfigurasi ke
`%TEMP%\sentimen-kai-mysql.ini`, menjalankan `mysqld` dengan datadir proyek, lalu
menunggu port 3306 siap (maksimal 60 detik). `stop` memakai `mysqladmin shutdown`
agar InnoDB menutup berkas dengan bersih.

### 6.2 Masalah yang ditemukan

Percobaan pertama memakai datadir `.mysql-data/` (berawalan titik). Inisialisasi
berhasil, tetapi **start/restart sering gagal** dengan galat yang sama:

```text
[ERROR] [MY-013039] [InnoDB] Can't create UNDO tablespace innodb_undo_001
        since '.\undo_001' already exists.
[ERROR] [MY-012930] [InnoDB] Plugin initialization aborted with Generic error.
[ERROR] [MY-010334] [Server] Failed to initialize DD Storage Engine
[ERROR] [MY-010119] [Server] Aborting
```

Gejalanya menyesatkan karena berkas `undo_001` memang ada, tetapi InnoDB tetap
mencoba membuatnya. Menghapus `undo_*_trunc.log` kadang membuat server dapat
start sekali, lalu gagal lagi pada restart berikutnya.

### 6.3 Diagnosis

Empat percobaan terkontrol dijalankan dengan konfigurasi identik
(`innodb_undo_log_truncate=OFF`, port berbeda):

| Datadir | Ada spasi? | Awalan titik? | Init | Start/restart |
| --- | --- | --- | --- | --- |
| `...\mysql-undo-test\data` | tidak | tidak | lulus | **lulus** |
| `...\mysql space test\data` | ya | tidak | lulus | **lulus** |
| `...\mysql-dot-test\.mysql-data` | tidak | ya | lulus | **gagal** (undo error) |
| `...\sentimen-access-kai\.mysql-data` | ya | ya | lulus | **gagal** (undo error) |

Kesimpulan: pemicunya adalah **komponen folder datadir yang diawali titik**,
bukan spasi pada path. Setelah datadir dipindah ke `mysql-data/` (tanpa titik),
server start dan restart normal.

### 6.4 Perbaikan yang dipakai

1. Datadir proyek diganti dari `.mysql-data/` menjadi `mysql-data/`;
   `.gitignore` diperbarui.
2. `innodb_undo_log_truncate=OFF` dipertahankan sebagai pengaman tambahan.
   Pengaturan ini tidak memengaruhi data atau hasil analisis, hanya mencegah
   mekanisme truncation 8.0.36 yang pernah meninggalkan `undo_*_trunc.log`.
3. `scripts/mysql_local.ps1` menulis konfigurasi yang sama setiap kali start,
   sehingga pengaturan tidak hilang antar sesi.

### 6.5 Bukti restart

`reports/phase_5_restart.log` mencatat dua siklus `stop` → `start`. Setelah
setiap siklus, data tetap utuh:

```text
=== siklus restart 1 ===
MySQL dihentikan.
MySQL berjalan di 127.0.0.1:3306 (datadir: ...\mysql-data).
reviews=6207
train=4965 test=1242
negatif=3281 positif=2403 netral=523

=== siklus restart 2 ===
MySQL dihentikan.
MySQL berjalan di 127.0.0.1:3306 (datadir: ...\mysql-data).
reviews=6207
train=4965 test=1242
negatif=3281 positif=2403 netral=523
```

Uji asap API (bagian 5) dijalankan **setelah** restart terakhir, sehingga angka
yang dilaporkan berasal dari instance hasil restart, bukan dari proses awal.

### 6.6 Catatan untuk pengguna lain

- Jika MySQL 8 sudah berjalan sebagai service di `localhost:3306`, skrip ini tidak
  perlu dipakai; cukup arahkan `.env` ke instance tersebut dan pasang
  `db/schema.sql`.
- Jika memakai skrip ini, pastikan tidak ada service MySQL lain yang menempati
  port 3306.
- Jangan memindahkan datadir ke folder berawalan titik. Path berspasi aman
  (diuji), tetapi folder berawalan titik tidak.

## 7. Tes otomatis

`python -m pytest -q` dijalankan setelah `backend/app/models.py` diberi
unique key dan `CHECK` yang sama dengan `db/schema.sql`:

```text
43 passed, 1 warning in 7.97s
```

Tes API tetap memakai SQLite in-memory agar cepat dan tidak bergantung pada
instance MySQL. Kesesuaian dengan MySQL diverifikasi terpisah oleh uji asap
bagian 5; ini pembagian yang disengaja, bukan penggantian.

## 8. Keterbatasan dan catatan

1. **Label berbasis rating.** Semua metrik mewarisi kebisingan label; kelas netral
   sangat kecil (523) dan model tidak pernah memprediksinya. Lihat Fase 3.
2. **Root tanpa password.** Hanya aman karena bind `127.0.0.1` dan mesin lokal.
   Untuk produksi, root harus diberi password dan aplikasi memakai akun terbatas.
3. **Satu instance pengembangan.** Belum ada replikasi, backup otomatis, atau
   migrasi berversi (Alembic belum dipakai; skema masih SQL idempoten).
4. **Model belum memprediksi ulasan tersimpan.** `label_pred` masih `NULL`; pengisian
   massal belum termasuk Fase 5.
5. **`CHECK` MySQL 8.0.16+.** Versi lebih lama akan mengabaikan constraint; berkas
   skema mencantumkan syarat ini.

## 9. Gerbang Fase 5

| Kriteria | Status | Bukti |
| --- | --- | --- |
| `db/schema.sql` ada dan dapat dipasang di MySQL 8 | **Lulus** | `reports/phase_5_schema_check.log` |
| ORM konsisten dengan skema | **Lulus** | `backend/app/models.py`, `SHOW CREATE TABLE` |
| Database, akun aplikasi, dan admin dibuat | **Lulus** | 1 baris `users` |
| 6.207 ulasan terimpor tanpa duplikat | **Lulus** | `reports/phase_5_import.log` |
| API berjalan penuh di MySQL | **Lulus** | `reports/phase_5_smoke.log` |
| Constraint ditegakkan | **Lulus** | `reports/phase_5_check_constraint.log` |
| Tes otomatis | **Lulus** | 43/43 |
| Instance dapat dinyalakan ulang | **Lulus dengan catatan** | lihat bagian 6 |

**Keputusan gerbang: LULUS DENGAN CATATAN.** Skema, impor, dan integrasi API
terbukti bekerja di MySQL 8. Catatan utama adalah ketergantungan pada instance
lokal non-service dan sensitivitas nama folder datadir (folder berawalan titik)
yang dijelaskan di bagian 6. Fase 6 (front-end) boleh dimulai.
