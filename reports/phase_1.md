# Laporan Fase 1 — Pengumpulan Data

Tanggal eksekusi: **2 November 2026**
Status gerbang: **LULUS** — **6.214 ulasan** lolos filter (target minimal 3.000)
Pemetaan CRISP-DM: **Data Understanding** (fase ke-2 dari 6). Lihat `docs/metodologi_crispdm.md`.

---

## 1. Verifikasi aplikasi

Perintah:

```powershell
python scripts\collect_gplay.py --max-reviews 10000 --fresh
```

Skrip memverifikasi aplikasi sebelum mengambil ulasan. Keluaran nyata:

```text
[11:28:20] Memverifikasi aplikasi com.kai.kaiticketing ...
[11:28:20]   Judul     : Access by KAI
[11:28:20]   Pengembang: PT. Kereta Api Indonesia
[11:28:20]   Skor      : 4.796723
[11:28:21]   Pencarian  : ditemukan di 5 hasil teratas
```

Dugaan package id di PRD (`com.kai.appkaiaccess`) **tidak valid** (404). Package id
yang benar adalah **`com.kai.kaiticketing`**, diverifikasi lewat
`google_play_scraper.app()` dan pencarian `google_play_scraper.search()`.
Pengembang sesuai: **PT. Kereta Api Indonesia**.

## 2. Proses pengumpulan

- Metode: `google_play_scraper.reviews(APP_ID, lang="id", country="id", sort=Sort.NEWEST, count=200, continuation_token=...)`
- Target maksimum: 10.000 ulasan; berhenti lebih awal bila token habis.
- Jeda antar permintaan: acak **1–2 detik** (`random.seed(42)`).
- Percobaan ulang: maksimum 5 kali dengan *exponential backoff*.
- Checkpoint disimpan setiap batch agar data tidak hilang bila proses terhenti.
- Total permintaan: **50 batch × 200 ulasan = 10.000 ulasan**.
- Waktu koleksi: **11:28:20 – 11:30:02** (1 menit 42 detik).
- Tidak ada kegagalan permintaan pada eksekusi ini.

Log lengkap: `reports/phase_1_collect.log`.

## 3. Data mentah

Berkas: `data/raw/gplay_raw.csv` (10.000 baris, 6 kolom).

| Kolom | Keterangan |
| --- | --- |
| `reviewId` | ID unik ulasan |
| `content` | Teks ulasan |
| `score` | Rating 1–5 |
| `at` | Tanggal ulasan |
| `thumbsUpCount` | Jumlah *helpful* |
| `appVersion` | Versi aplikasi saat ulasan ditulis |

Verifikasi privasi (dijalankan nyata):

```text
Kolom raw: ['reviewId', 'content', 'score', 'at', 'thumbsUpCount', 'appVersion']
Cek kolom pribadi di raw: []   # tidak ada userName, userImage, replyContent, repliedAt
```

Metadata sumber dan waktu: `data/raw/COLLECTION_INFO.md`.

## 4. Penyaringan data

Aturan yang dijalankan (semua di `scripts/collect_gplay.py`):

1. Buang duplikat berdasarkan `reviewId`.
2. Buang ulasan kosong.
3. Buang ulasan kurang dari 3 kata.
4. Deteksi bahasa dengan `langdetect` (`DetectorFactory.seed = 0`):
   - bahasa dominan `id` → **dipakai**;
   - peluang `id` ≥ 0,20 **atau** teks < 5 kata tetapi bukan `id` → **ambigu**,
     disimpan ke `data/raw/review_ambiguous_lang.csv` (tidak dibuang diam-diam);
   - selain itu → dibuang sebagai non-Indonesia.

Hasil penyaringan:

| Tahap | Jumlah | Keterangan |
| --- | ---: | --- |
| Ulasan mentah | 10.000 | `data/raw/gplay_raw.csv` |
| Duplikat dihapus | 0 | tidak ada `reviewId` ganda |
| Ulasan kosong dihapus | 0 | — |
| Ulasan < 3 kata dihapus | 3.205 | banyak ulasan sangat pendek |
| Non-Indonesia dihapus | 219 | bahasa dominan bukan `id` |
| Ambigu (dipisah) | 362 | `data/raw/review_ambiguous_lang.csv` |
| **Lolos filter** | **6.214** | `data/interim/gplay_filtered.csv` |

Contoh ulasan ambigu (perlu dicek manual, bukan dibuang):

```text
tdk bisa searching stasiun        detected_lang=tl  id_probability=0.2857
aplikasi paling tolol             detected_lang=tl  id_probability=0.0000
KAI Access oke                    detected_lang=en  id_probability=0.0000
apk gak jelas                     detected_lang=hr  id_probability=0.0000
```

Catatan: beberapa ulasan pendek berbahasa Indonesia (misalnya "aplikasi paling
tolol") masuk daftar ambigu karena `langdetect` tidak andal pada teks < 5 kata.
Ulasan ini **tidak dipakai** untuk pelatihan sampai diperiksa manual. Jumlah data
yang lolos filter tetap jauh di atas target 3.000.

## 5. Statistik dataset bersih

Sumber angka: `artifacts/metrics/phase1_dataset_stats.json` dan
`data/interim/gplay_filtered.csv`.

| Statistik | Nilai |
| --- | --- |
| Jumlah ulasan | **6.214** |
| Rentang tanggal | **2025-12-21 18:58:47** s/d **2026-11-01 11:17:59** |
| Rata-rata panjang ulasan | **17,10 kata** |
| Median panjang ulasan | 12 kata |
| Panjang maksimum | 96 kata |
| Rata-rata rating | **2,74** |

### Distribusi rating

| Rating | Jumlah | Persentase |
| ---: | ---: | ---: |
| 1 | 2.764 | 44,48% |
| 2 | 517 | 8,32% |
| 3 | 524 | 8,43% |
| 4 | 374 | 6,02% |
| 5 | 2.035 | 32,75% |
| **Total** | **6.214** | **100,00%** |

Grafik: `artifacts/figures/distribusi_rating.png`
(salinan aset skripsi: `docs/figures/fig-01_distribusi-rating.png`).

### 10 versi aplikasi terbanyak

| Versi aplikasi | Jumlah ulasan |
| --- | ---: |
| (tidak diketahui) | 1.264 |
| 6.17.1 | 1.022 |
| 6.19.6 | 725 |
| 6.16.0 | 634 |
| 6.19.1 | 553 |
| 6.18.4 | 373 |
| 6.17.0 | 362 |
| 6.19.5 | 291 |
| 6.15.4 | 228 |
| 6.15.3 | 107 |

## 6. Gerbang Fase 1

| Kriteria | Status | Bukti |
| --- | --- | --- |
| Minimal 3.000 ulasan terpakai | **LULUS** (6.214) | Bagian 4–5 |
| Kolom pribadi tidak tersimpan | **LULUS** | `data/raw` hanya 6 kolom; verifikasi kosong |
| `COLLECTION_INFO.md` terisi | **LULUS** | `data/raw/COLLECTION_INFO.md` |
| Laporan statistik data ada | **LULUS** | Dokumen ini + JSON + grafik |

## 7. Keputusan yang perlu dari pengguna

1. **362 ulasan ambigu** (`data/raw/review_ambiguous_lang.csv`) — apakah ingin
   diperiksa manual dan ditambahkan, atau dibiarkan di luar dataset? Untuk saat ini
   data tersebut **tidak** dipakai. Dengan 6.214 ulasan, target sudah terpenuhi.
2. **Rentang data** hanya ±10 bulan (Desember 2025 – November 2026) karena batas
   10.000 ulasan terbaru. Ini akan dicatat sebagai keterbatasan penelitian.
3. **Label manual Fase 2** — agent akan menyiapkan `data/labeling/to_label.csv`
   (sampel acak berstrata, saran label dari rating) dan alat bantu pelabelan.
   Anda tetap yang memverifikasi label. Mohon konfirmasi kesediaan dan perkiraan
   waktu, karena Fase 2 akan berhenti sampai `labels.csv` selesai.

## 8. Perintah yang dijalankan

```powershell
cd "03_kode\repo\sentimen-access-kai"
.\.venv\Scripts\python.exe scripts\collect_gplay.py --max-reviews 10000 --fresh
```

File yang dihasilkan:

```text
data/raw/gplay_raw.csv
data/raw/COLLECTION_INFO.md
data/raw/review_ambiguous_lang.csv
data/raw/.collect_checkpoint.json
data/interim/gplay_filtered.csv
artifacts/metrics/phase1_dataset_stats.json
artifacts/figures/distribusi_rating.png
docs/figures/fig-01_distribusi-rating.png
reports/phase_1_collect.log
```

Fase 2 belum dijalankan. Menunggu persetujuan pengguna.
