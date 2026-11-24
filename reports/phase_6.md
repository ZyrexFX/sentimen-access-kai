# Laporan Fase 6 — Front-end React

Tanggal eksekusi: **4 November 2026**
Status gerbang: **LULUS DENGAN CATATAN**
Pemetaan CRISP-DM: **Deployment** (fase ke-6 dari 6). Lihat `docs/metodologi_crispdm.md`.

> **Catatan label dan privasi.** Antarmuka menampilkan label referensi dari rating
> (`rating_fallback`) dan tidak pernah menampilkan identitas pengulas. Halaman
> prediksi publik tetap dapat dipakai tanpa akun; prediksi publik disimpan dengan
> `user_id=NULL`. Seluruh metrik yang ditampilkan berasal dari evaluasi Fase 3 yang
> sudah dibekukan; Fase 6 **tidak** mengevaluasi ulang data uji dan **tidak**
> mengganti model.

**Angka kunci:**

| Hal | Nilai |
| --- | --- |
| Stack | React 18.3.1, Vite 5.4.21, axios 1.7.9, React Router DOM 7.18.5, Recharts 2.15.4 |
| Rute utama | **7** (`/`, `/login`, `/dashboard`, `/reviews`, `/predictions`, `/batch`, `/model`) + halaman 404 |
| Rute admin | 5, dijaga `ProtectedRoute` dan token JWT |
| Endpoint API yang dipakai | 8 kelompok (health, login, prediksi, prediksi massal, riwayat, ulasan, statistik, model) |
| Uji UI end-to-end | **11/11 lulus** (`artifacts/metrics/phase6_ui_smoke.json`) |
| Tangkapan layar bukti | **9** (`docs/figures/phase6-01` … `phase6-09`) |
| Build produksi | **lulus**, tanpa peringatan bundel > 500 kB |
| Bundel awal | 280,80 kB (gzip 92,80 kB); CSS 27,62 kB (gzip 6,26 kB) |
| Kerentanan dependensi produksi | **0** (`npm audit --omit=dev`) |
| Data setelah pengujian | 6.207 ulasan, 0 prediksi uji, 1 akun admin, 1 model aktif |
| Target macro-F1 0,75 | **tidak tercapai** (0,5635); ditampilkan apa adanya di UI |

---

## 1. Lingkup dan batasan fase

Fase 6 menyediakan antarmuka web untuk seluruh kemampuan back-end yang sudah
dibangun pada Fase 4–5. Lingkupnya:

- Aplikasi React 18 + Vite dengan navigasi dan tata letak responsif.
- Halaman prediksi tunggal yang dapat dipakai tanpa akun.
- Login admin dan proteksi rute.
- Dashboard statistik (distribusi, tren bulanan, kata terbanyak).
- Penjelajahan 6.207 ulasan dengan pencarian, filter, paginasi, dan detail.
- Riwayat prediksi beserta penghapusan satu catatan.
- Prediksi massal melalui unggah CSV dan unduh hasil.
- Halaman informasi model: metrik, matriks konfusi, hiperparameter, dan keterbatasan.
- Uji UI end-to-end terhadap sistem nyata (MySQL + FastAPI + Vite).

Yang **tidak** termasuk Fase 6: pengujian menyeluruh 20 skenario *black-box*,
pengujian beban, audit aksesibilitas formal, dan serah terima produksi (Fase 7);
pelatihan ulang atau evaluasi ulang model.

## 2. Teknologi dan struktur

| Kebutuhan | Pilihan | Alasan |
| --- | --- | --- |
| UI | React 18.3.1 | Sesuai PRD; ekosistem stabil |
| Build | Vite 5.4.21 | Dev server cepat, konfigurasi sederhana |
| Routing | React Router DOM 7.18.5 | Rute bersarang dan `ProtectedRoute` |
| HTTP | axios 1.7.9 | Interceptor token dan galat terpusat |
| Grafik | Recharts 2.15.4 | Cukup untuk pie, line, dan bar |

Struktur utama:

```text
frontend/
├── index.html
├── vite.config.js
├── package.json
├── public/favicon.svg
├── scripts/ui_smoke.mjs        # uji end-to-end Playwright Core + Edge
└── src/
    ├── main.jsx
    ├── App.jsx                 # tabel rute + lazy loading halaman grafik
    ├── api/client.js           # baseURL, token, pesan galat Indonesia
    ├── auth/
    │   ├── AuthContext.jsx     # sesi, token, login, logout
    │   └── ProtectedRoute.jsx
    ├── components/             # Layout, HealthBadge, Pagination, LabelBadge, dll.
    ├── pages/                  # 7 halaman + NotFoundPage
    ├── styles/index.css        # desain responsif dan status fokus
    └── utils/format.js         # format angka, tanggal, label
```

Alamat API dibaca dari `VITE_API_URL` (default `http://127.0.0.1:8000`). Tidak ada
URL API yang ditulis langsung di komponen. Interceptor axios menambahkan
`Authorization: Bearer <token>` dan memanggil `logout` bila server menjawab 401
selain pada endpoint login.

## 3. Rute dan hak akses

| Rute | Halaman | Akses | Isi |
| --- | --- | --- | --- |
| `/` | Prediksi | publik | Form prediksi tunggal, probabilitas, teks praproses, batas penggunaan |
| `/login` | Login | publik | Masuk admin, tampilkan/sembunyikan kata sandi |
| `/dashboard` | Dashboard | admin | Total ulasan, rata-rata rating, distribusi, tren, kata terbanyak |
| `/reviews` | Ulasan | admin | Cari, filter label/rating/tanggal, paginasi, detail |
| `/predictions` | Riwayat | admin | Daftar prediksi, detail, hapus satu catatan |
| `/batch` | Prediksi massal | admin | Unggah CSV, ringkasan hasil, unduh CSV, filter baris gagal |
| `/model` | Model | admin | Metrik uji, perbandingan model, matriks konfusi, hiperparameter, keterbatasan |
| `*` | 404 | publik | Tautan kembali ke halaman prediksi |

`ProtectedRoute` mengalihkan pengguna tanpa sesi ke `/login` dan menyimpan alamat
asal. Setelah login berhasil, pengguna dikembalikan ke alamat tersebut. Sesi
disimpan di `localStorage` bersama waktu kedaluwarsa token; token yang kedaluwarsa
dibersihkan saat aplikasi dimuat. Keluar dari halaman admin akan mengosongkan
token dan sesi, lalu `ProtectedRoute` mengalihkan ke `/login`.

## 4. Pemetaan halaman ke API

| Halaman | Endpoint |
| --- | --- |
| Layout (status API) | `GET /api/health` (dipoll tiap 60 detik) |
| Login | `POST /api/auth/login` |
| Prediksi | `POST /api/predict` |
| Dashboard | `GET /api/stats/summary`, `GET /api/stats/trend?granularity=month`, `GET /api/stats/top-words` |
| Ulasan | `GET /api/reviews?q=&label=&rating=&date_from=&date_to=&page=&page_size=` |
| Riwayat | `GET /api/predictions`, `DELETE /api/predictions/{id}` |
| Prediksi massal | `POST /api/predict/batch` |
| Model | `GET /api/model/info` |

Bentuk respons mengikuti `backend/app/schemas.py`; tidak ada field yang ditebak.
Label efektif dihitung sebagai `label_manual ?? label_pred`, sama seperti API
statistik. Halaman model memakai `test_metrics` per model dan menandai model aktif
dari `model_name`.

## 5. Perilaku antarmuka

### 5.1 Prediksi publik

- Validasi panjang 3–1.000 karakter di klien dan server.
- Contoh positif, campuran, dan negatif mengisi form tanpa mengirim otomatis.
- Hasil menampilkan label, keyakinan, probabilitas tiga kelas, teks setelah
  praproses, dan versi model.
- Peringatan tetap menyebut bahwa kelas netral paling sulit dikenali dan hasil
  bukan keputusan akhir.
- Status API di footer berubah menjadi “API siap”, “API terbatas”, atau “API
  terputus” berdasarkan `/api/health`.

### 5.2 Dashboard

- Empat kartu ringkasan: total ulasan, rata-rata rating, sentimen dominan, dan
  jumlah kelas netral.
- Diagram lingkaran distribusi, daftar kata terbanyak per label, dan tren bulanan.
- Tabel rincian distribusi dengan persentase dari jumlah ulasan berlabel.
- Angka yang terlihat pada uji: 6.207 ulasan; negatif 3.281, positif 2.403,
  netral 523.

### 5.3 Ulasan

- Filter diterapkan ke seluruh data, bukan hanya halaman aktif.
- Kombinasi kata kunci `tiket` dan label `negatif` menghasilkan **1.206** ulasan
  pada uji; detail menampilkan teks asli, teks bersih, rating, split, sumber, dan
  keyakinan.
- Paginasi mendukung 10/20/50/100 baris per halaman.

### 5.4 Prediksi massal

- Menerima CSV UTF-8 (dengan atau tanpa BOM), wajib berkolom `text`, maksimal
  5 MB dan 2.000 baris.
- Baris tidak valid tidak menghentikan proses; dicatat sebagai gagal.
- Berkas uji [`frontend/scripts/fixtures/batch_smoke.csv`](../frontend/scripts/fixtures/batch_smoke.csv)
  berisi 4 baris dan menghasilkan **3 berhasil dan 1 gagal** (baris `OK` ditolak
  karena kurang dari 3 karakter). Hasil diunduh sebagai CSV bertanda pemisah
  titik koma dan BOM agar terbaca benar di Excel.
- Hasil unduhan uji disimpan di `artifacts/metrics/phase6_batch_result.csv`.

### 5.5 Riwayat, model, dan 404

- Riwayat menampilkan waktu, teks masukan, label, keyakinan, model, dan akun;
  penghapusan meminta konfirmasi dan langsung memperbarui daftar.
- Halaman model menampilkan CV macro-F1 0,6001, akurasi uji 81,0%, macro-F1
  0,5635, weighted-F1 0,7741, metrik per kelas, matriks konfusi, hiperparameter,
  dan empat keterbatasan dari `model_card.json`.
- Peringatan “Target F1 makro belum terpenuhi” selalu terlihat; UI tidak
  menyembunyikan hasil yang gagal.

## 6. Pengujian UI end-to-end

Berkas uji: [`frontend/scripts/ui_smoke.mjs`](../frontend/scripts/ui_smoke.mjs),
dijalankan dengan `npm run test:ui`.

- Peramban: Microsoft Edge (Playwright Core, mode headless).
- Viewport: 1440×1000 (desktop) dan 390×844 (seluler).
- Sistem nyata: MySQL 8 di 127.0.0.1:3306, FastAPI di 127.0.0.1:8000, Vite di
  localhost:5173.
- Kredensial admin dibaca dari `.env` dan tidak pernah dicetak ke log.
- Setiap langkah mencatat status dan detail; kegagalan menghentikan uji dan
  menyimpan tangkapan layar kegagalan.

### 6.1 Langkah dan hasil

| # | Langkah | Hasil |
| --- | --- | --- |
| 1 | Halaman prediksi publik tampil | Lulus; judul, form, dan status API terlihat |
| 2 | Prediksi tunggal berjalan | Lulus; label, keyakinan, dan probabilitas tampil |
| 3 | Rute admin terlindungi | Lulus; `/dashboard` dialihkan ke `/login` |
| 4 | Login salah ditolak | Lulus; pesan Indonesia tampil, tidak masuk |
| 5 | Login admin dan dashboard | Lulus; statistik, grafik, dan tabel distribusi tampil |
| 6 | Ulasan, filter, dan detail | Lulus; 1.206 ulasan cocok, detail terbuka |
| 7 | Prediksi massal CSV | Lulus; 3 berhasil, 1 gagal, CSV terunduh |
| 8 | Riwayat dan hapus catatan | Lulus; baris yang dihapus hilang dari daftar |
| 9 | Halaman model | Lulus; metrik, perbandingan, dan matriks konfusi tampil |
| 10 | Keluar dan bersihkan sesi | Lulus; token terhapus, rute admin terkunci lagi |
| 11 | Tampilan seluler dan menu | Lulus; tata letak 390 px dan menu berfungsi |

Ringkasan mesin: `status=passed`, `steps=11`, `screenshots=9`, dijalankan
**2026-11-04T02:39:25Z**. Hanya ada satu respons 401 yang memang diharapkan
(`/api/auth/login`) dan satu galat konsol sumber daya untuk 401 tersebut;
`unexpected_responses` dan `unexpected_console_errors` kosong.

### 6.2 Tangkapan layar

| Berkas | Isi |
| --- | --- |
| `docs/figures/phase6-01-prediksi-publik.png` | Halaman prediksi publik |
| `docs/figures/phase6-02-hasil-prediksi.png` | Hasil prediksi dan probabilitas |
| `docs/figures/phase6-03-login.png` | Halaman login dua kolom |
| `docs/figures/phase6-04-dashboard.png` | Dashboard statistik |
| `docs/figures/phase6-05-ulasan-filter.png` | Filter ulasan dan detail |
| `docs/figures/phase6-06-prediksi-massal.png` | Hasil prediksi massal |
| `docs/figures/phase6-07-riwayat.png` | Riwayat prediksi |
| `docs/figures/phase6-08-model.png` | Metrik dan keterbatasan model |
| `docs/figures/phase6-09-mobile-menu.png` | Tampilan 390 px dan menu seluler |

![Halaman prediksi publik](../docs/figures/phase6-01-prediksi-publik.png)

![Dashboard](../docs/figures/phase6-04-dashboard.png)

![Halaman model](../docs/figures/phase6-08-model.png)

### 6.3 Pembersihan data uji

Uji UI membuat prediksi nyata di MySQL. Setelah pengujian selesai:

- Seluruh prediksi artefak uji dihapus dari tabel `predictions`.
- Jumlah akhir: **0 prediksi**, **6.207 ulasan**, **1 akun admin**, **1 model
  aktif**.
- Tabel `reviews`, `users`, dan `models` tidak diubah.
- Berkas hasil unduhan tetap disimpan sebagai bukti di
  `artifacts/metrics/phase6_batch_result.csv`.

## 7. Build dan audit dependensi

```text
vite v5.4.21 building for production...
✓ 920 modules transformed.
dist/index.html                          0,64 kB │ gzip:  0,37 kB
dist/assets/index-BeMj54k1.css          27,62 kB │ gzip:  6,26 kB
dist/assets/ModelPage-BHW7Moc1.js       10,66 kB │ gzip:  3,34 kB
dist/assets/DashboardPage-D8PE25gv.js   44,28 kB │ gzip: 11,83 kB
dist/assets/index-Ba6mLvFE.js          280,80 kB │ gzip: 92,80 kB
dist/assets/generateCategoricalChart…  375,79 kB │ gzip: 104,11 kB
✓ built in 6.36s
```

Dashboard dan halaman model dimuat dengan `lazy()`; Recharts berada di chunk
terpisah. Sebelum pemisahan ini, bundel awal 693 kB dan Vite memberi peringatan
> 500 kB. Setelah pemisahan, tidak ada peringatan dan bundel awal turun menjadi
280,80 kB.

`npm audit --omit=dev` melaporkan **0 kerentanan** pada 76 dependensi produksi.
React Router dinaikkan dari 6.30.6 ke 7.18.5 karena versi 6 memiliki advisories
_open redirect_ dan _constructor injection_; build serta seluruh alur uji tetap
lulus setelah kenaikan versi.

## 8. Cacat yang ditemukan dan diperbaiki

Pengujian nyata menemukan beberapa cacat yang tidak terlihat dari build saja.
Semuanya diperbaiki, lalu seluruh uji dijalankan ulang:

1. **Label form login tidak terhubung eksplisit.** Label membungkus input dan
   tombol “Tampilkan”, sehingga nama aksesibel menjadi ambigu. Diperbaiki dengan
   `htmlFor`/`id` terpisah.
2. **Label filter ulasan tidak terhubung eksplisit.** Diperbaiki dengan
   `htmlFor`/`id` untuk pencarian, label, rating, dan dua tanggal.
3. **Tombol menu seluler tidak memiliki nama aksesibel.** Teks tombol diberi
   `aria-hidden="true"` sehingga pembaca layar tidak menemukannya. Atribut
   dihapus; tombol kini bernama “Menu”/“Tutup”.
4. **Pesan 401 login tidak konsisten.** Back-end mengembalikan pesan Inggris;
   UI kini memetakan 401 menjadi “Nama pengguna atau kata sandi salah.”
5. **Keluar menyebabkan `navigate is not defined`.** Perbaikan urutan logout
   sempat memanggil hook yang sudah dihapus. Hook dihapus dan pengalihan
   diserahkan kepada `ProtectedRoute`.
6. **Tata letak login bertumpuk.** Aturan global `.main-content > div` (flex)
   menimpa `display:grid` pada `.auth-page`. Aturan diubah menjadi
   `.main-content > div:not(.auth-page)`; login kembali dua kolom pada layar
   lebar dan satu kolom pada layar sempit.
7. **Footer tidak menempel di dasar halaman pendek.** Ditambahkan
   `.app-shell { display:flex; flex-direction:column; min-height:100vh; }`.
8. **Uji penghapusan riwayat rentan balapan.** Baris riwayat diberi
   `data-prediction-id`; uji menunggu respons DELETE dan GET ulang, bukan
   menghitung baris secara optimistis.

Perbaikan 1–3 juga meningkatkan aksesibilitas, bukan hanya kelulusan uji.
Tidak ada klaim kepatuhan WCAG formal; audit menyeluruh tetap tugas Fase 7.

## 9. Keterbatasan

1. **Target performa tidak tercapai.** Macro-F1 uji 0,5635 < 0,75 dan kelas
   netral tidak pernah diprediksi. UI menampilkan peringatan dan angka sebenarnya;
   Fase 6 tidak mengubah model atau mengevaluasi ulang data uji.
2. **Label berbasis rating.** Seluruh tampilan mewarisi keterbatasan label
   `rating_fallback`; Cohen's kappa tidak tersedia karena tidak ada label manual.
3. **Penyimpanan token di `localStorage`.** Rentan terhadap XSS bila ada skrip
   pihak ketiga. Tidak ada refresh token, pencabutan token, atau rate limiting.
   Memadai untuk demo akademik di mesin lokal, belum untuk produksi publik.
4. **Satu peran pengguna.** Semua akun yang berhasil masuk dianggap admin; belum
   ada pemisahan hak baca/tulis.
5. **Prediksi massal sinkron.** Berkas 5 MB/2.000 baris diproses dalam satu
   permintaan; belum ada antrean latar atau progres per baris.
6. **Format CSV kaku.** Hanya kolom `text` yang dibaca; pemisah masukan mengikuti
   standar koma, sedangkan unduhan memakai titik koma agar ramah Excel.
7. **Uji UI terbatas pada Edge/Chromium.** Tidak ada matriks lintas peramban,
   uji komponen React, atau uji beban. Uji end-to-end juga bergantung pada
   MySQL, API, dan Vite yang hidup.
8. **Belum ada konfigurasi produksi.** Build statis belum disajikan melalui
   reverse proxy/TLS; demo memakai Vite dev server.
9. **Recharts 2.15.4 sudah tidak aktif dikembangkan.** Kenaikan ke Recharts 3
   sengaja ditunda agar tidak menambah perubahan besar pada fase ini.
10. **Riwayat kosong saat serah terima.** Prediksi uji dihapus agar basis data
    bersih; pengguna akan melihat keadaan kosong sampai menjalankan prediksi.

## 10. Gerbang Fase 6

| Kriteria | Status | Bukti |
| --- | --- | --- |
| Tujuh rute utama dan halaman 404 tersedia | **Lulus** | `frontend/src/App.jsx`, uji langkah 1–11 |
| Prediksi publik tanpa akun | **Lulus** | Uji langkah 1–2 |
| Rute admin terlindungi dan sesi dibersihkan | **Lulus** | Uji langkah 3 dan 10 |
| Login salah ditolak dengan pesan jelas | **Lulus** | Uji langkah 4 |
| Dashboard menampilkan statistik dan grafik | **Lulus** | Uji langkah 5, `phase6-04` |
| Ulasan dapat dicari, difilter, dan dilihat detailnya | **Lulus** | Uji langkah 6, `phase6-05` |
| Prediksi massal CSV dan unduh hasil | **Lulus** | Uji langkah 7, `phase6_batch_result.csv` |
| Riwayat dapat dilihat dan dihapus | **Lulus** | Uji langkah 8 |
| Metrik dan keterbatasan model ditampilkan jujur | **Lulus** | Uji langkah 9, `phase6-08` |
| Tampilan seluler berfungsi | **Lulus** | Uji langkah 11, `phase6-09` |
| Build produksi | **Lulus** | `npm run build` exit 0 |
| Tidak ada kerentanan dependensi produksi | **Lulus** | `npm audit --omit=dev` = 0 |
| Data dan model tidak berubah | **Lulus** | 6.207 ulasan; evaluasi uji tetap satu kali |
| Aksesibilitas dasar (label dan nama tombol) | **Lulus dengan catatan** | Diperbaiki saat uji; belum audit WCAG formal |
| Target macro-F1 ≥ 0,75 | **Tidak tercapai** | 0,5635; ditampilkan sebagai peringatan |

**Keputusan gerbang: LULUS DENGAN CATATAN.** Seluruh fungsi front-end yang
diminta PRD berjalan dan terbukti pada sistem nyata. Catatan utama bukan pada
antarmuka, melainkan pada keterbatasan model yang diwarisi dari Fase 3 (target
macro-F1 tidak tercapai, kelas netral gagal), penyimpanan token di `localStorage`,
cakupan uji yang baru satu peramban, dan belum adanya konfigurasi produksi.
Fase 7 (pengujian menyeluruh dan dokumentasi akhir) boleh dimulai.

## 11. Langkah berikutnya (Fase 7)

Fase 7 akan menjalankan pengujian menyeluruh (unit, API, dan 20 skenario
*black-box*), menguji README dari awal pada lingkungan bersih, memeriksa
konsistensi dokumentasi dan angka, serta menutup keterbatasan yang masih dapat
diselesaikan tanpa mengevaluasi ulang data uji.
