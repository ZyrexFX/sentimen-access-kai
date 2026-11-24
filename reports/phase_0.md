# Laporan Fase 0 — Persiapan

Tanggal eksekusi: **2 November 2026**
Lokasi proyek: `D:\Tazky\Tugas Kuliah\PI\03_kode\repo\sentimen-access-kai`
Status gerbang: **LULUS** (struktur folder ada, `pip install` sukses, laporan lingkungan ditulis)
Pemetaan CRISP-DM: **di luar enam fase** — persiapan teknis/prasyarat. Lihat `docs/metodologi_crispdm.md`.

---

## 1. Ringkasan pemahaman PRD

1. Objek penelitian adalah ulasan Google Play **Access by KAI** berbahasa Indonesia,
   diklasifikasikan menjadi **positif / netral / negatif**.
2. Tiga model wajib: **Multinomial Naive Bayes, LinearSVC, Logistic Regression** dengan
   TF-IDF, tuning hanya di data latih memakai 5-fold stratified CV dan `scoring="f1_macro"`.
   IndoBERT hanya opsional di Colab dan tidak dilatih di laptop.
3. Data uji hanya dievaluasi **sekali** di akhir; pemilihan model tidak boleh diubah
   setelah melihat skor data uji.
4. Pra-pemrosesan wajib satu sumber (`core/preprocess.py`) dan dipakai identik oleh
   skrip pelatihan maupun API. Negasi (`tidak`, `bukan`, `belum`, `jangan`, `kurang`,
   `tanpa`) harus dipertahankan dan digabung dengan kata sesudahnya.
5. Pelabelan manual dilakukan **oleh pengguna**; agent tidak boleh mengisi atau
   mengarang label. Fase 2 berhenti sampai `labels.csv` selesai diverifikasi.
6. Back-end FastAPI + MySQL 8 (`sentimen_kai`, `utf8mb4`) dengan 4 tabel: `users`,
   `models`, `reviews`, `predictions`, autentikasi JWT 8 jam, dan seluruh endpoint
   di PRD bagian 8.
7. Front-end React 18 + Vite + axios + Recharts dengan 7 rute; rute admin dilindungi token.
8. Data pribadi (nama, foto profil, `userName`, `userImage`) tidak boleh disimpan.
   Hanya `reviewId`, `content`, `score`, `at`, `thumbsUpCount`, `appVersion`.
9. Semua angka laporan harus berasal dari eksekusi nyata; kegagalan dilaporkan apa adanya.
10. Setiap akhir fase wajib menulis `reports/phase_N.md` lalu berhenti menunggu persetujuan.

**Hal yang ambigu / perlu keputusan pengguna** ada di bagian 5 laporan ini.

---

## 2. Lingkungan yang terdeteksi

Perintah:

```powershell
Get-CimInstance Win32_OperatingSystem
Get-CimInstance Win32_ComputerSystem
Get-CimInstance Win32_Processor
Get-CimInstance Win32_VideoController
py -0p
node --version
npm --version
```

Hasil nyata:

| Komponen | Hasil |
| --- | --- |
| OS | Microsoft Windows 10 Home Single Language 10.0.19045 |
| RAM | 15,9 GB |
| CPU | Intel Core i5-9300H @ 2,40 GHz (4 core / 8 thread) |
| GPU | NVIDIA GeForce GTX 1650 (4 GB) + Intel UHD Graphics 630 |
| Disk C: bebas | 34,2 GB |
| Python tersedia | 3.11.5 (`py -3.11`) dan 3.9.13 |
| Python dipakai | **3.11.5** di `.venv\Scripts\python.exe` |
| pip di venv | 26.2.2 |
| Node.js | v20.19.5 |
| npm | 9.8.0 |
| Git | 2.53.0.windows.2 |

Kesesuaian dengan PRD: RAM 16 GB dan GTX 1650 4 GB **sesuai**. Python 3.11 tersedia.
Node.js 20 LTS tersedia.

---

## 3. Struktur folder yang dibuat

Perintah pembuatan folder (ringkas):

```powershell
$dirs = @('core','scripts','ml','models','db',
  'data\raw','data\interim','data\processed','data\labeling','data\lexicon','data\splits',
  'artifacts\metrics','artifacts\figures','backend\app','frontend','tests','reports','docs\figures')
foreach ($d in $dirs) { New-Item -ItemType Directory -Force -Path $d | Out-Null }
```

Hasil (`Get-ChildItem -Recurse -Depth 2`):

```text
sentimen-access-kai/
├── README.md
├── .env.example
├── .gitignore
├── requirements.txt
├── core/__init__.py
├── scripts/
├── data/{raw,interim,processed,labeling,lexicon,splits}/
├── ml/
├── models/
├── artifacts/{metrics,figures}/
├── db/
├── backend/app/__init__.py
├── frontend/
├── tests/__init__.py
├── reports/phase_0_pip_install.log
└── docs/{experiment_log.md,figures/}
```

Folder kosong diberi `.gitkeep` agar struktur tetap terlacak git.
File yang sudah dibuat pada fase ini: `README.md`, `.env.example`, `.gitignore`,
`requirements.txt`, `core/__init__.py`, `backend/app/__init__.py`, `tests/__init__.py`,
`docs/experiment_log.md`.

---

## 4. Instalasi dependensi

Perintah:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Hasil akhir (keluaran asli, log lengkap di `reports/phase_0_pip_install.log`):

```text
Successfully installed Mako-1.4.3 MarkupSafe-3.0.4 PyJWT-2.9.0 PyMySQL-1.1.1
PySastrawi-1.2.0 SQLAlchemy-2.0.35 alembic-1.13.3 annotated-types-0.8.0 anyio-4.16.0
bcrypt-4.0.1 certifi-2026.10.23 click-8.5.0 colorama-0.4.6 contourpy-1.3.3
cycler-0.12.1 fastapi-0.115.0 fonttools-4.68.0 google-play-scraper-1.2.7
greenlet-3.5.6 h11-0.16.0 httpcore-1.0.9 httptools-0.9.0 httpx-0.27.2 idna-3.20
iniconfig-2.3.1 joblib-1.4.2 kiwisolver-1.5.1 langdetect-1.0.9 matplotlib-3.9.2
nltk-3.9.1 numpy-1.26.4 packaging-26.3 pandas-2.2.3 passlib-1.7.4 pillow-13.0.0
pluggy-1.7.0 pydantic-2.9.2 pydantic-core-2.23.4 pydantic-settings-2.5.2
pyparsing-3.3.3 pytest-8.3.3 python-dateutil-4.0.0 python-dotenv-1.0.1
python-multipart-0.0.12 pytz-2026.6 pyyaml-6.0.3 regex-2026.9.29 scikit-learn-1.5.2
scipy-1.17.1 seaborn-0.13.2 six-1.17.0 sniffio-1.3.1 starlette-0.38.6
threadpoolctl-3.7.0 tqdm-4.70.1 typing-extensions-4.16.0 tzdata-2026.6
uvicorn-0.30.6 watchfiles-1.3.0 websockets-17.4
```

Verifikasi impor dan versi (dijalankan nyata):

| Library | Versi |
| --- | --- |
| pandas | 2.2.3 |
| numpy | 1.26.4 |
| scikit-learn | 1.5.2 |
| joblib | 1.4.2 |
| matplotlib | 3.9.2 |
| seaborn | 0.13.2 |
| PySastrawi | 1.2.0 |
| nltk | 3.9.1 |
| langdetect | 1.0.9 |
| google-play-scraper | 1.2.7 |
| fastapi | 0.115.0 |
| uvicorn | 0.30.6 |
| SQLAlchemy | 2.0.35 |
| PyMySQL | 1.1.1 |
| pydantic | 2.9.2 |
| PyJWT | 2.9.0 |
| passlib | 1.7.4 |
| bcrypt | 4.0.1 |
| python-dotenv | 1.0.1 |
| pytest | 8.3.3 |
| httpx | 0.27.2 |

Tidak ada kegagalan instalasi. Tidak ada library IndoBERT (`transformers`, `torch`)
di requirements lokal karena PRD melarang pelatihan di GPU 4 GB.

Pemeriksaan konflik dependensi:

```powershell
.\.venv\Scripts\python.exe -m pip check
```

Hasil: `No broken requirements found.`

---

## 5. Pemeriksaan akses jaringan dan Google Play

### 5.1 HTTPS dasar

```powershell
Invoke-WebRequest -Uri 'https://play.google.com/store/apps/details?id=com.whatsapp&hl=id&gl=ID'
Invoke-WebRequest -Uri 'https://play.google.com/store/search?q=Access%20by%20KAI&c=apps&hl=id&gl=ID'
Invoke-WebRequest -Uri 'https://pypi.org/simple/'
```

Hasil:

```text
play.google.com (com.whatsapp)  -> HTTP 200, 1.277.958 byte
play.google.com (pencarian KAI) -> HTTP 200, 1.295.951 byte
pypi.org/simple/                -> HTTP 200, 47.985.199 byte
```

### 5.2 Verifikasi package id (dugaan PRD ternyata salah)

Dugaan PRD `com.kai.appkaiaccess` **tidak valid**:

```text
com.kai.appkaiaccess -> google_play_scraper.app(...) -> NotFoundError: App not found(404)
```

Pencarian di halaman Play Store dan `google_play_scraper.search()` menemukan aplikasi
"Access by KAI" dengan pengembang **PT. Kereta Api Indonesia**. Verifikasi metadata:

```python
from google_play_scraper import app
info = app("com.kai.kaiticketing", lang="id", country="id")
```

Hasil nyata:

```text
title    : Access by KAI
developer: PT. Kereta Api Indonesia
score    : 4.796907
installs : 10.000.000+
updated  : 1792572462
```

**Kesimpulan:** package id yang benar adalah **`com.kai.kaiticketing`**, bukan
`com.kai.appkaiaccess`. Verifikasi ini akan dipakai di Fase 1 sebelum pengambilan ulasan.
Catatan: `search()` versi 1.2.7 mengembalikan `appId: None` untuk hasil pertama, sehingga
verifikasi harus memakai `app()` seperti di atas.

---

## 6. Status MySQL

```powershell
Get-Service MySQL80        -> Stopped
Start-Service MySQL80      -> Gagal: "Cannot open MySQL80 service on computer '.'"
```

MySQL 8 **terpasang** (`C:\Program Files\MySQL`, service `MySQL80`) tetapi sedang
**berhenti**, dan shell agent tidak memiliki hak administrator untuk menyalakannya.
MySQL XAMPP juga tersedia di `C:\xampp\mysql` sebagai alternatif.

Database belum dibuat pada Fase 0 karena Fase 5 masih jauh dan kredensial root
belum diketahui. Ini bukan penghalang gerbang Fase 0.

---

## 7. Gerbang Fase 0

| Kriteria | Status | Bukti |
| --- | --- | --- |
| Struktur folder ada | LULUS | Bagian 3 |
| `pip install -r requirements.txt` sukses | LULUS | Bagian 4 + `reports/phase_0_pip_install.log` |
| Laporan lingkungan ditulis | LULUS | Dokumen ini |

---

## 8. Keputusan yang perlu dari pengguna

1. **Lokasi proyek.** Saya menempatkan proyek di
   `03_kode/repo/sentimen-access-kai/` agar mengikuti struktur penulisan ilmiah yang
   sudah ada dan tetap masuk ke repo git `03_kode/repo`. Setuju, atau ingin dipindah
   ke lokasi lain?
2. **MySQL.** Mohon nyalakan service MySQL 80 (atau XAMPP MySQL) saat kita masuk
   Fase 4–5, dan beri tahu **user/password root** yang dipakai lewat file `.env`
   (jangan kirim kata sandi di chat). Apakah MySQL 8 service atau XAMPP yang ingin dipakai?
3. **Package id.** Saya akan memakai `com.kai.kaiticketing`. Mohon konfirmasi bahwa
   ini memang aplikasi Access by KAI yang dimaksud.
4. **Pelabelan Fase 2.** PRD mewajibkan Anda memverifikasi label secara manual.
   Apakah Anda punya waktu untuk melabeli sekitar 2.000 ulasan, atau ingin memakai
   jalur cadangan label berbasis rating (harus dengan persetujuan eksplisit dan
   dicatat sebagai keterbatasan)? Ini belum perlu dijawab sekarang, tetapi
   memengaruhi rencana Fase 2.

---

## 9. Perintah untuk melanjutkan (setelah disetujui)

```powershell
cd "03_kode\repo\sentimen-access-kai"
.\.venv\Scripts\Activate.ps1
python scripts\collect_gplay.py
```

Fase 1 belum dijalankan. Menunggu persetujuan pengguna.
