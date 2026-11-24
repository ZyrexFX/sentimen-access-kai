# Basis Data — Sistem Analisis Sentimen Access by KAI

Folder ini berisi skema MySQL, ERD, dan generatornya.

| Berkas | Isi |
| --- | --- |
| `schema.sql` | Skema resmi MySQL 8: database, 4 tabel, `ENUM`, indeks, foreign key, unique key, `CHECK`. Idempoten. |
| `ERD.png` | Entity Relationship Diagram (dibuat dari skema). |
| `generate_erd.py` | Skrip matplotlib untuk membuat ulang `ERD.png`. |

Skema ini adalah **sumber kebenaran** basis data. `backend/app/models.py` harus
selalu diselaraskan dengan berkas ini.

## Ringkasan skema

```text
users (id, username, password_hash, role, created_at)
  └── predictions.user_id  (NULL = prediksi publik)

models (id, name, version, file_path, metrics_json, is_active, created_at)
  ├── reviews.model_id      (ON DELETE SET NULL)
  └── predictions.model_id  (ON DELETE RESTRICT)

reviews (id, source, source_review_id, content, content_clean,
         rating, review_date, app_version, label_manual, label_pred,
         confidence, model_id, split)

predictions (id, user_id, input_text, clean_text, label,
             confidence, model_id, created_at)
```

- Semua tabel `InnoDB`, `utf8mb4`, `utf8mb4_unicode_ci`.
- Label: `ENUM('positif','netral','negatif')`.
- `reviews.label_manual` = label referensi dataset (berbasis rating).
- `reviews.label_pred` = hasil model; masih `NULL` karena prediksi massal belum
  dijalankan.
- `CHECK` membutuhkan MySQL **8.0.16+**: `rating` 1–5, `confidence` 0–1.

## ERD

![ERD](ERD.png)

Membuat ulang gambar:

```powershell
.\.venv\Scripts\python.exe db\generate_erd.py
```

## Menyiapkan database

### Opsi A — MySQL yang sudah berjalan

```powershell
mysql -u root -p -e "CREATE DATABASE IF NOT EXISTS sentimen_kai CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
Get-Content db\schema.sql -Raw -Encoding UTF8 | mysql -u root -p --default-character-set=utf8mb4
```

`schema.sql` sudah memuat `CREATE DATABASE`, jadi perintah pertama opsional.

### Opsi B — instance lokal proyek (tanpa service Windows)

Dipakai pada Fase 5 karena service `MySQL80` tidak dapat dinyalakan tanpa hak
administrator. Instance memakai binary MySQL 8.0 yang terpasang, datadir
`mysql-data/`, dan hanya mendengarkan `127.0.0.1:3306`.

```powershell
# 1. Inisialisasi sekali saja (membuat folder mysql-data/)
powershell -ExecutionPolicy Bypass -File scripts\mysql_local.ps1 init

# 2. Nyalakan
powershell -ExecutionPolicy Bypass -File scripts\mysql_local.ps1 start

# 3. Pasang skema
Get-Content db\schema.sql -Raw -Encoding UTF8 |
  mysql -h 127.0.0.1 -P 3306 -u root --skip-password --default-character-set=utf8mb4

# 4. Buat akun aplikasi memakai DB_PASSWORD dari .env
$pass = ((Get-Content .env | Where-Object { $_ -match '^DB_PASSWORD=' }) -replace '^DB_PASSWORD=','').Trim()
@"
CREATE USER IF NOT EXISTS 'sentimen_app'@'localhost' IDENTIFIED BY '$pass';
CREATE USER IF NOT EXISTS 'sentimen_app'@'127.0.0.1' IDENTIFIED BY '$pass';
GRANT ALL PRIVILEGES ON sentimen_kai.* TO 'sentimen_app'@'localhost';
GRANT ALL PRIVILEGES ON sentimen_kai.* TO 'sentimen_app'@'127.0.0.1';
FLUSH PRIVILEGES;
"@ | mysql -h 127.0.0.1 -P 3306 -u root --skip-password

# 5. Buat akun admin dari .env
python scripts\seed_admin.py

# 6. Impor 6.207 ulasan + split
python scripts\import_reviews.py
```

> **Penting.** Jangan memakai datadir yang nama foldernya diawali titik
> (misalnya `.mysql-data`). Pada MySQL 8.0.36 Windows, server dapat
> menyelesaikan inisialisasi tetapi gagal start/restart dengan
> `Can't create UNDO tablespace ... already exists`. Folder `mysql-data`
> (tanpa titik) sudah diuji restart dua kali. Path yang mengandung spasi aman.

### Akun

| Akun | Hak | Catatan |
| --- | --- | --- |
| `root@localhost` | semua | password kosong, hanya loopback; khusus pengembangan |
| `sentimen_app@localhost` | `sentimen_kai.*` | password acak di `.env` |
| `sentimen_app@127.0.0.1` | `sentimen_kai.*` | varian host TCP |

Untuk produksi: beri password pada root, batasi akses jaringan, dan gunakan
akun aplikasi dengan hak minimum.

## Verifikasi

```powershell
mysql -h 127.0.0.1 -P 3306 -u root --skip-password -e @"
USE sentimen_kai;
SELECT COUNT(*) AS reviews FROM reviews;
SELECT label_manual, COUNT(*) FROM reviews GROUP BY label_manual;
SELECT split, COUNT(*) FROM reviews GROUP BY split;
"@
```

Nilai yang diharapkan: `reviews=6207`; negatif 3.281, positif 2.403, netral 523;
train 4.965, test 1.242.

Uji constraint:

```sql
USE sentimen_kai;
INSERT INTO reviews (source_review_id, content, rating, split)
VALUES ('__check_test__', 'uji', 9, 'none');
-- ERROR 3819 (HY000): Check constraint 'chk_reviews_rating' is violated.
```

## Impor ulasan

`scripts/import_reviews.py` membaca `data/processed/reviews_labeled.csv` dan
`data/splits/split_ids.csv`, lalu:

- melewati `source_review_id` yang sudah ada (idempoten);
- memetakan CSV `label` → `reviews.label_manual`;
- mengisi `split` dari peta split;
- membiarkan `label_pred` dan `confidence` `NULL`.

```powershell
python scripts\import_reviews.py --dry-run
python scripts\import_reviews.py
```

## Catatan desain

- Tidak ada identitas pengulas: hanya id ulasan Google Play, teks, rating,
  tanggal, versi aplikasi. `source_review_id` bukan identitas pribadi.
- `predictions.user_id` `NULL` untuk prediksi publik tanpa login.
- Hanya satu baris `models.is_active = 1` yang dipakai aplikasi; aturan ini
  dijaga oleh layanan aplikasi, bukan constraint, agar rotasi model mudah.
- Skema belum memakai Alembic. Perubahan skema harus ditulis di `schema.sql`
  dan `backend/app/models.py` secara bersamaan.
