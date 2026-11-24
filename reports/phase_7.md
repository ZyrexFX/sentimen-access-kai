# Laporan Fase 7 — Pengujian Menyeluruh dan Dokumentasi

Tanggal eksekusi: **4 November 2026**
Status gerbang: **LULUS DENGAN CATATAN**
Pemetaan CRISP-DM: **Evaluation (verifikasi) + Deployment (serah terima)**.
Lihat `docs/metodologi_crispdm.md`.

> **Catatan label dan integritas evaluasi.** Seluruh pengujian Fase 7 memakai
> model dan data yang sudah dibekukan pada Fase 3. Data uji **tidak** dievaluasi
> ulang: `ml/evaluate.py` tidak dijalankan, dan penanda
> `artifacts/metrics/final_evaluation_done.json` tidak berubah. Label tetap
> berasal dari rating (`label_source=rating_fallback`); Cohen's kappa tidak
> tersedia karena tidak ada label manual. Tidak ada identitas pengulas yang
> disimpan atau ditampilkan.

**Angka kunci:**

| Hal | Nilai |
| --- | --- |
| Tes unit + API | **43/43 lulus** (34 API + 9 pra-pemrosesan) |
| Skenario *black-box* | **20/20 lulus** terhadap MySQL + API nyata |
| Regresi UI end-to-end | **11/11 lulus**, 9 tangkapan layar Fase 7 |
| Pemeriksaan statis README | **7/7 lulus** |
| Uji lingkungan bersih | **6/6 langkah lulus** (venv, pip, requirements, pytest, `npm ci`, build) |
| Pemeriksaan konsistensi | **20/20 lulus** (model card, artefak, dokumen, MySQL) |
| Build produksi | **lulus**, 920 modul, tanpa peringatan > 500 kB |
| Kerentanan dependensi produksi | **0**; dependensi pengembangan **2** (1 moderate, 1 high) |
| Data akhir | 6.207 ulasan · 0 prediksi · 1 akun admin · 1 model aktif |
| Model | LinearSVC v1; CV macro-F1 0,6001; uji macro-F1 **0,5635**; akurasi 0,8100 |
| Target macro-F1 ≥ 0,75 | **tidak tercapai** (0,5635), dilaporkan apa adanya |
| Evaluasi data uji | **satu kali** (2 November 2026), tidak diulang |

---

## 1. Lingkup dan batasan fase

Fase 7 menutup siklus CRISP-DM dengan memverifikasi sistem secara menyeluruh dan
merapikan dokumentasi serah terima. Lingkupnya:

- Menjalankan ulang seluruh tes unit dan API.
- Menjalankan 20 skenario *black-box* terhadap sistem nyata (MySQL, FastAPI,
  model joblib).
- Mengulang regresi UI end-to-end tanpa menimpa bukti Fase 6.
- Memeriksa README secara statis dan menguji instalasi dari lingkungan bersih.
- Merekonstruksi angka di model card, artefak, dokumen, dan basis data.
- Menulis laporan akhir dan memperbarui status metodologi.

Yang **tidak** termasuk Fase 7: pelatihan ulang model, evaluasi ulang data uji,
pengujian beban, audit aksesibilitas WCAG formal, pengujian lintas peramban
menyeluruh, dan penyiapan produksi (TLS/reverse proxy). Hal-hal itu dicatat
sebagai keterbatasan dan rekomendasi, bukan diklaim sudah dilakukan.

## 2. Strategi pengujian

Pengujian dibagi menjadi beberapa lapisan agar setiap klaim punya bukti yang
dapat diperiksa:

| Lapisan | Alat | Cakupan | Bukti |
| --- | --- | --- | --- |
| Unit | pytest | Pra-pemrosesan teks (normalisasi, negasi, slang, stopword) | `tests/test_preprocess.py` |
| API | pytest + `TestClient` | 34 tes: auth, prediksi, batch, riwayat, ulasan, statistik, model, galat | `tests/test_api.py` |
| *Black-box* | httpx | 20 skenario HTTP terhadap MySQL + API nyata | `artifacts/metrics/phase7_blackbox.json` |
| UI end-to-end | Playwright Core + Edge | 11 langkah pada 1440×1000 dan 390×844 | `artifacts/metrics/phase7_ui_regression.json` |
| README statis | Python | Path, variabel `.env`, skrip npm, dependensi, angka, jumlah tes | `artifacts/metrics/phase7_readme_static.json` |
| Lingkungan bersih | venv + pip + npm | Instalasi dari nol, 43 tes, `npm ci`, build | `artifacts/metrics/phase7_clean_env.json` |
| Konsistensi | Python + SQLAlchemy | Model card vs artefak vs dokumen vs MySQL | `artifacts/metrics/phase7_consistency.json` |

## 3. Tes unit dan API

```powershell
python -m pytest tests\test_api.py -q   # 34 passed
python -m pytest -q                     # 43 passed
```

Log tersimpan di `reports/phase_7_pytest_api.log` dan
`reports/phase_7_pytest.log`. Waktu eksekusi sekitar 6–8 detik karena tes API
memakai SQLite in-memory; model joblib nyata tetap dimuat sehingga jalur
pra-pemrosesan → prediksi → penyimpanan ikut teruji.

### 3.1 Sebaran 34 tes API

| Area | Jumlah | Contoh yang diuji |
| --- | --- | --- |
| Kesehatan dan dokumentasi | 3 | `/api/health`, OpenAPI 12 path, `/docs` |
| Autentikasi | 6 | login benar/salah, user tak dikenal, tanpa token, bukan admin, token palsu |
| Prediksi tunggal | 5 | teks valid, kosong, terlalu panjang, field hilang, pencatatan riwayat |
| Prediksi massal | 4 | CSV valid, kolom salah, berkas kosong, wajib admin |
| Riwayat prediksi | 1 | hapus catatan dan 404 setelah dihapus |
| Ulasan | 7 | daftar, filter label, pencarian + rating, paginasi, label salah, impor CSV |
| Statistik | 4 | ringkasan, tren, kata terbanyak, label tidak valid |
| Info model | 1 | nama, CV, metrik uji, status aktif |
| Galat seragam | 3 | 404, 405, CORS |

### 3.2 Tes unit pra-pemrosesan (9)

Mencakup huruf berulang, negasi yang dipertahankan dan digabung, penghapusan
URL/mention/hashtag/emoji, penghapusan angka dan tanda baca, konversi slang,
penghapusan stopword, teks kosong/`None`/`NaN`, dan huruf kecil.

## 4. 20 skenario *black-box*

Berkas: [`scripts/run_blackbox.py`](../scripts/run_blackbox.py). Dijalankan
terhadap sistem nyata:

- MySQL 8.0.36 di `127.0.0.1:3306` (6.207 ulasan),
- FastAPI di `127.0.0.1:8000`,
- model `linear_svc-v1` yang dimuat saat start.

Kredensial admin dibaca dari `.env` dan tidak dicetak. Setiap skenario memeriksa
status HTTP, bentuk respons, dan nilai kunci. Hasil lengkap ada di
`artifacts/metrics/phase7_blackbox.json` dan `reports/phase_7_blackbox.log`.

| # | Skenario | Hasil |
| --- | --- | --- |
| S01 | Health check melaporkan DB dan model siap | Lulus: `status=ok`, `database=connected`, `model=linear_svc-v1` |
| S02 | OpenAPI mendokumentasikan seluruh endpoint wajib | Lulus: 12 path wajib ada |
| S03 | Prediksi publik valid mengembalikan label dan probabilitas | Lulus: `positif`, keyakinan 0,7125, jumlah probabilitas ≈ 1 |
| S04 | Prediksi menolak teks < 3 karakter | Lulus: HTTP 422, pesan Indonesia |
| S05 | Prediksi menolak teks > 1.000 karakter | Lulus: HTTP 422, pesan Indonesia |
| S06 | Login admin berhasil dan token berlaku 8 jam | Lulus: bearer, `role=admin`, `expires_in=28800` |
| S07 | Login dengan kata sandi salah ditolak | Lulus: HTTP 401, pesan yang diharapkan |
| S08 | Endpoint terlindungi menolak permintaan tanpa token | Lulus: HTTP 401 |
| S09 | Endpoint terlindungi menolak token palsu | Lulus: HTTP 401 |
| S10 | Daftar ulasan mengembalikan 6.207 baris terpaginasi | Lulus: total 6.207, 20 baris pertama |
| S11 | Filter label negatif hanya mengembalikan negatif | Lulus: total 3.281, semua baris negatif |
| S12 | Pencarian `tiket` + negatif mengembalikan 1.206 ulasan | Lulus: total 1.206 |
| S13 | Filter label tidak valid ditolak dengan pesan jelas | Lulus: HTTP 400 |
| S14 | Paginasi ulasan konsisten dan tidak tumpang tindih | Lulus: `page_size=5`, 1.242 halaman, ID unik |
| S15 | Prediksi massal CSV memproses baris valid dan mencatat baris gagal | Lulus: 4 baris → 3 berhasil, 1 gagal (`OK` < 3 karakter) |
| S16 | Prediksi massal menolak CSV tanpa kolom `text` | Lulus: HTTP 400 |
| S17 | Prediksi massal mewajibkan token admin | Lulus: HTTP 401 |
| S18 | Ringkasan statistik cocok dengan basis data | Lulus: 6.207; 3.281/2.403/523; rata-rata rating 2,74 |
| S19 | Tren bulanan konsisten dan mencakup seluruh ulasan | Lulus: 12 bulan, jumlah 6.207 |
| S20 | Info model menampilkan metrik sebenarnya dan keterbatasan | Lulus: CV 0,6001; macro-F1 0,5635; 3 model; 4 keterbatasan |

Skrip mencatat prediksi yang sudah ada sebelum uji, lalu menghapus **hanya**
prediksi yang dibuat selama uji. Hasil pembersihan: 4 prediksi dibuat (1 prediksi
tunggal + 3 baris batch valid), 4 dihapus, 0 tersisa. Basis data kembali ke
6.207 ulasan dan 0 prediksi.

## 5. Regresi UI end-to-end

Uji UI Fase 6 dijalankan ulang sebagai regresi tanpa menimpa bukti Fase 6:

```powershell
$env:UI_SMOKE_SUMMARY="artifacts/metrics/phase7_ui_regression.json"
$env:UI_FIGURE_PREFIX="phase7"
npm run test:ui
```

- Peramban: Microsoft Edge (Playwright Core, headless).
- Viewport: 1440×1000 dan 390×844.
- Hasil: **11/11 langkah lulus**, `status=passed`, 9 tangkapan layar
  `docs/figures/phase7-01` … `phase7-09`.
- Satu respons 401 yang memang diharapkan (`/api/auth/login`) dan satu galat
  konsol untuk 401 tersebut; `unexpected_responses` dan
  `unexpected_console_errors` kosong.
- Setelah uji, 3 prediksi artefak dihapus; basis data kembali bersih.

Perubahan kecil pada `frontend/scripts/ui_smoke.mjs` menambahkan variabel
`UI_SMOKE_SUMMARY` dan `UI_FIGURE_PREFIX`. Nilai bawaannya tetap `phase6`,
sehingga perilaku Fase 6 tidak berubah.

## 6. Verifikasi README

### 6.1 Pemeriksaan statis (7/7)

Berkas: [`scripts/verify_readme.py`](../scripts/verify_readme.py).

| Pemeriksaan | Hasil |
| --- | --- |
| Path yang dirujuk README tersedia | Lulus: seluruh 65 path ada |
| Variabel `.env.example` lengkap | Lulus: 17 variabel, termasuk `DATABASE_URL` opsional |
| `frontend/.env.example` memiliki `VITE_API_URL` | Lulus |
| Skrip npm `dev`, `build`, `preview`, `test:ui` | Lulus |
| Dependensi front-end sesuai README | Lulus |
| Angka README cocok dengan `model_card.json` | Lulus: 6.207, 4.965, 1.242, 0,6001, 0,5635, 0,7741, 0,8100 |
| Jumlah tes sesuai README | Lulus: 34 API + 9 unit = 43 |

### 6.2 Uji lingkungan bersih (6/6)

Berkas: [`scripts/verify_clean_env.py`](../scripts/verify_clean_env.py). Proyek
disalin ke folder sementara **tanpa** `.venv`, `mysql-data`, `node_modules`,
`dist`, cache, dan `.env`. Lalu:

| Langkah | Waktu | Hasil |
| --- | --- | --- |
| Buat virtual environment Python 3.11 | 16,3 dtk | Lulus |
| Pasang/upgrade pip | 12,1 dtk | Lulus (pip 26.3) |
| Pasang `requirements.txt` | 136,1 dtk | Lulus, seluruh paket terpasang |
| Jalankan seluruh tes pytest | 20,2 dtk | **43 passed** |
| `npm ci` | 10,1 dtk | Lulus, 132 paket |
| `npm run build` | 8,6 dtk | Lulus, 920 modul |
| **Total** | **± 204,0 dtk** | **6/6 lulus** |

Catatan:

- Uji ini memverifikasi instalasi Python, tes, dependensi front-end, dan build
  dari nol. Ia **tidak** menyediakan instance MySQL baru; integrasi MySQL sudah
  diverifikasi pada Fase 5 dan oleh 20 skenario *black-box* Fase 7.
- `npm ci` melaporkan **2 kerentanan dependensi pengembangan**: `esbuild`
  (moderate) dan `vite` (high). Keduanya hanya menyangkut dev server; audit
  produksi (`npm audit --omit=dev`) tetap **0 kerentanan**. Perbaikan memerlukan
  kenaikan Vite ke versi 8 (perubahan mayor) dan sengaja ditunda; dicatat sebagai
  keterbatasan.
- Versi paket langsung dikunci di `requirements.txt`. Dependensi transitif
  (misalnya `scipy`) tidak dikunci eksplisit; lingkungan bersih berhasil
  memuat model dan menjalankan seluruh tes, tetapi lock file transitif akan
  memperkuat reproduksibilitas.

## 7. Rekonsiliasi dokumentasi dan metrik

Berkas: [`scripts/check_consistency.py`](../scripts/check_consistency.py).
Pemeriksaan membandingkan `models/model_card.json`, artefak metrik, dokumen, dan
MySQL nyata. Hasil: **20/20 lulus**.

### 7.1 Nilai kanonik dan sumbernya

| Nilai | Model card | Artefak | Dokumen | MySQL |
| --- | --- | --- | --- | --- |
| 6.207 ulasan | `dataset.total_labeled` | `phase1_dataset_stats.json` | README, laporan | 6.207 baris |
| 4.965 latih / 1.242 uji | `dataset.train/test` | `split_ids.csv` | README, laporan | 4.965 / 1.242 |
| 3.281 / 2.403 / 523 | `distribution_all` | statistik | README, laporan | sama |
| CV macro-F1 0,6001 | `cv_macro_f1` | `cv_linear_svc.json` | README, laporan, UI | registri model |
| Uji macro-F1 0,5635 | `best_test_metrics` | `linear_svc.json` | README, laporan, UI | — |
| Akurasi 0,8100 | `best_test_metrics` | `linear_svc.json` | README, laporan, UI | — |
| Weighted-F1 0,7741 | `best_test_metrics` | `linear_svc.json` | README, laporan, UI | — |
| 1 model aktif `linear_svc` | — | — | laporan | 1 baris aktif |
| 0 prediksi | — | — | laporan | 0 baris |

### 7.2 Integritas artefak

Hash SHA-256 dihitung sebelum dan sesudah Fase 7; nilai tidak berubah:

| Berkas | SHA-256 |
| --- | --- |
| `models/sentiment_v1.joblib` | `A5B45C79375011502B3981121283D232EE729AEC0D5564EEF977B83E7AA73B02` |
| `models/model_card.json` | `8DBDC21F1217D8B5DE731B8BADF16C539E22C9A0380D1BF83A8A92AE447F9DB5` |
| `artifacts/metrics/final_evaluation_done.json` | `4BA002A79F44820BF66EBF1532941CBEBD45167B8C15D2EB09D1F30370402894` |

`final_evaluation_done.json` tetap bertanggal 2 November 2026; tidak ada evaluasi
data uji baru.

### 7.3 Dokumen yang diperbarui

- `README.md` — status Fase 7, perintah pengujian, dan ringkasan hasil.
- `docs/experiment_log.md` — keputusan dan temuan Fase 7.
- `docs/metodologi_crispdm.md` — status fase 7, kriteria keberhasilan, indeks
  artefak.
- `reports/phase_7.md` — laporan ini.

Tidak ditemukan kontradiksi angka antardokumen. Pernyataan “target macro-F1
tidak tercapai” konsisten di README, laporan Fase 6, metodologi, dan UI.

## 8. Temuan dan perbaikan selama Fase 7

Tidak ada cacat produk baru yang ditemukan pada Fase 7. Empat perbaikan menyangkut
alat uji dan dokumentasi:

1. **`verify_clean_env.py` gagal mencetak karakter Unicode.** Konsol Windows
   memakai cp1252, sedangkan keluaran Vite memuat karakter kotak. Skrip kini
   memaksa stdout/stderr UTF-8 dan membersihkan kode ANSI sebelum menyimpan log.
   Seluruh langkah tetap lulus; kegagalan hanya pada pencetakan ringkasan.
2. **`verify_readme.py` memberi negatif palsu untuk `DATABASE_URL`.** Variabel
   itu ditulis sebagai contoh opsional yang dikomentari di `.env.example`.
   Pemeriksa kini menghitung baris `# KEY=` sebagai terdokumentasi.
3. **Uji UI belum bisa menulis bukti ke berkas lain.** Ditambahkan
   `UI_SMOKE_SUMMARY` dan `UI_FIGURE_PREFIX`; nilai bawaan tetap `phase6`
   sehingga bukti Fase 6 tidak tertimpa.
4. **`check_consistency.py` gagal diimpor saat dijalankan dari folder `scripts/`.**
   Akar proyek belum ada di `sys.path`, sehingga `backend.app` tidak ditemukan.
   Skrip kini menyisipkan akar proyek sebelum mengimpor, seperti skrip lain.

Cacat produk yang ditemukan pada Fase 6 (label form, nama tombol menu, pesan 401,
`navigate is not defined`, tata letak login, footer, balapan uji riwayat) sudah
diperbaiki dan diverifikasi ulang pada Fase 7 melalui regresi UI 11/11.

## 9. Keterbatasan

1. **Target performa tidak tercapai.** Macro-F1 uji 0,5635 < 0,75 dan kelas
   netral tidak pernah diprediksi (F1 = 0). Ini warisan Fase 3 dan tidak diubah
   pada Fase 7.
2. **Label berbasis rating.** `rating_fallback` bukan verifikasi manual isi teks;
   Cohen's kappa tidak tersedia. Ulasan sarkastik/campuran berpotensi salah label.
3. **Kerentanan dependensi pengembangan.** `esbuild` (moderate) dan `vite`
   (high) hanya pada dev server; produksi 0. Perbaikan memerlukan Vite 8.
4. **Token di `localStorage`.** Rentan XSS; belum ada refresh token, pencabutan,
   atau rate limiting. Memadai untuk demo akademik, belum untuk produksi publik.
5. **Satu peran admin.** Belum ada pemisahan hak baca/tulis.
6. **Prediksi massal sinkron.** Berkas 5 MB/2.000 baris diproses dalam satu
   permintaan; belum ada antrean atau progres per baris.
7. **Uji UI satu peramban.** Hanya Edge/Chromium; belum ada matriks lintas
   peramban, uji komponen React, atau uji beban.
8. **Belum ada konfigurasi produksi.** Build statis belum disajikan melalui
   reverse proxy/TLS; demo memakai Vite dev server.
9. **Reproduksibilitas transitif.** Paket langsung dikunci; dependensi transitif
   tidak. Lock file transitif disarankan untuk penelitian lanjutan.
10. **Lingkungan bersih tidak menyediakan MySQL baru.** Integrasi MySQL diuji
    pada Fase 5 dan oleh skenario *black-box* Fase 7, bukan oleh instalasi ulang.

## 10. Gerbang Fase 7

| Kriteria | Status | Bukti |
| --- | --- | --- |
| Seluruh tes unit dan API lulus | **Lulus** | 43/43; `reports/phase_7_pytest*.log` |
| 20 skenario *black-box* lulus | **Lulus** | 20/20; `phase7_blackbox.json` |
| Regresi UI end-to-end lulus | **Lulus** | 11/11; `phase7_ui_regression.json`, 9 tangkapan layar |
| README dapat diverifikasi secara statis | **Lulus** | 7/7; `phase7_readme_static.json` |
| Instalasi dari lingkungan bersih | **Lulus** | 6/6 langkah; `phase7_clean_env.json` |
| Dokumentasi dan angka konsisten | **Lulus** | 20/20; `phase7_consistency.json` |
| Build produksi | **Lulus** | 920 modul, tanpa peringatan > 500 kB |
| Tidak ada kerentanan produksi | **Lulus** | `npm audit --omit=dev` = 0 |
| Data uji tidak dievaluasi ulang | **Lulus** | Penanda evaluasi dan hash tidak berubah |
| Data akhir bersih | **Lulus** | 6.207 ulasan, 0 prediksi, 1 admin, 1 model |
| Target macro-F1 ≥ 0,75 | **Tidak tercapai** | 0,5635; ditampilkan apa adanya |
| Uji beban, WCAG formal, produksi TLS | **Tidak termasuk** | Dicatat sebagai keterbatasan |

**Keputusan gerbang: LULUS DENGAN CATATAN.** Seluruh fungsi dan pengujian yang
menjadi lingkup Fase 7 berjalan dan terbukti pada sistem nyata. Catatan utama
bukan pada pengujian, melainkan pada keterbatasan model yang diwarisi dari Fase 3
(target macro-F1 tidak tercapai, kelas netral gagal), kerentanan dependensi
pengembangan, penyimpanan token, dan belum adanya konfigurasi produksi.

## 11. Serah terima dan langkah berikutnya

### 11.1 Artefak utama

```text
scripts/run_blackbox.py              # 20 skenario black-box
scripts/verify_readme.py             # pemeriksaan statis README
scripts/verify_clean_env.py          # instalasi dari lingkungan bersih
scripts/check_consistency.py         # rekonsiliasi model/dokumen/MySQL
artifacts/metrics/phase7_blackbox.json
artifacts/metrics/phase7_readme_static.json
artifacts/metrics/phase7_clean_env.json
artifacts/metrics/phase7_consistency.json
artifacts/metrics/phase7_ui_regression.json
reports/phase_7_pytest.log
reports/phase_7_pytest_api.log
reports/phase_7_blackbox.log
docs/figures/phase7-01..09*.png
reports/phase_7.md
```

### 11.2 Bahan penulisan

- **Bab 3** dapat memakai `docs/metodologi_crispdm.md` untuk pemetaan CRISP-DM,
  kriteria keberhasilan, ancaman validitas, dan sifat satu siklus.
- **Bab 4** dapat memakai angka Fase 3–7: CV 0,6001; uji macro-F1 0,5635;
  akurasi 0,8100; distribusi label; 20 skenario *black-box*; 11 langkah UI.
- **Keterbatasan** wajib ditulis apa adanya: label rating, kappa tidak tersedia,
  netral gagal, target tidak tercapai, dan dependensi pengembangan.

### 11.3 Rekomendasi

1. Pelabelan manual pada sampel dan pengukuran Cohen's kappa untuk memperbaiki
   kualitas label.
2. Iterasi sah memerlukan **data uji baru**; jangan mengevaluasi ulang 1.242
   ulasan yang sama.
3. Kenaikan Vite ke versi 8 dan Recharts ke versi 3 untuk menutup kerentanan
   pengembangan dan dukungan jangka panjang.
4. Pengerasan autentikasi (HttpOnly cookie, refresh/revocation, rate limit) bila
   sistem dipakai di luar demo.
5. Penyajian produksi melalui reverse proxy + TLS, serta uji beban dan audit
   aksesibilitas formal.
