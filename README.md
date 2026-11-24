# sentimen-access-kai.

Membaca sentimen ulasan Google Play **Access by KAI** ke dalam tiga kelas:
**positif**, **netral**, dan **negatif**. Satu ulasan ditempel, model
TF-IDF + LinearSVC mengembalikan label, keyakinan, dan teks hasil praproses.
Selain prediksi tunggal ada dashboard, daftar ulasan, prediksi massal CSV,
riwayat prediksi, dan halaman model card.

Demo publik: **https://sentimen-access-kai.vercel.app**  
API & dokumentasi: **https://sentimen-access-kai-api.vercel.app/docs**  
Sumber: **https://github.com/ZyrexFX/sentimen-access-kai**

Halaman prediksi bisa dipakai tanpa login. Halaman admin memakai akun demo:

| Username | Password |
| --- | --- |
| `admin` | `demo-admin-2026` |

## Hasil model

Model final adalah `linear_svc-v1`: TF-IDF (unigram + bigram, 5.000 fitur)
dan LinearSVC dengan bobot kelas seimbang. Angka berikut berasal dari data uji
1.242 ulasan yang hanya dievaluasi sekali.

| Metrik | Nilai |
| --- | --- |
| Akurasi | 0,8100 |
| Macro-F1 | 0,5635 |
| F1 positif | 0,8432 |
| F1 negatif | 0,8473 |
| F1 netral | 0,0000 |
| Target macro-F1 | 0,7500 |

Target macro-F1 **tidak tercapai**. Kelas netral hanya 523 dari 6.207 ulasan
(8,4%) dan label referensi berasal dari rating, sehingga model tidak pernah
memprediksi netral. Eksperimen lanjutan (model lain, relabeling kandidat netral)
tidak menaikkan hasil secara berarti. Laporan menyimpulkan bahwa plafonnya
ditentukan oleh definisi kelas netral dan kualitas label, bukan oleh pilihan
algoritma. Rincian ada di `reports/final_model_decision.md`.

## Yang ada di dalam

- **Prediksi tunggal.** Tempel satu ulasan (maks. 1.000 karakter), lihat label,
  probabilitas per kelas, dan teks setelah praproses.
- **Dashboard admin.** Distribusi label, rata-rata rating, tren bulanan, dan
  kata teratas per kelas dari 6.207 ulasan.
- **Daftar ulasan.** Filter label, rating, dan pencarian teks dengan paginasi.
- **Prediksi massal.** Unggah CSV, dapatkan hasil per baris, unduh kembali.
- **Riwayat prediksi.** Setiap prediksi tunggal dicatat untuk admin.
- **Model card.** Metrik, hyperparameter, dan distribusi dataset model aktif.

Praproses memakai satu modul yang sama untuk pelatihan dan API: case folding,
pembersihan URL/emoji/tanda baca, normalisasi huruf berulang dan slang,
penggabungan negasi (`tidak bisa` → `tidak_bisa`), stopword Sastrawi, lalu
stemming.

## Stack

| Bagian | Teknologi |
| --- | --- |
| Back-end | Python 3.11, FastAPI, SQLAlchemy, Pydantic |
| Model | scikit-learn (TF-IDF + LinearSVC), Sastrawi, joblib |
| Basis data | MySQL 8 (arsitektur resmi), SQLite (demo publik) |
| Front-end | React 18, Vite, React Router, Recharts, Axios |
| Autentikasi | JWT + bcrypt |
| Hosting | Vercel (front-end statis + FastAPI serverless) |

## Demo publik

Demo memakai salinan SQLite `demo/sentimen_demo.db` (2,5 MB) yang berisi 6.207
ulasan, satu model aktif, dan akun admin demo. MySQL tetap arsitektur resmi di
laporan; SQLite hanya agar demo bisa hidup tanpa layanan basis data eksternal.

Batasan yang perlu diketahui:

- Function menyalin basis data ke `/tmp` per instans. Prediksi dan riwayat baru
  hilang saat *cold start*; data ulasan tidak berubah.
- Permintaan pertama setelah idle bisa lambat karena model dimuat ulang.
- Unggah CSV dibatasi ±4,5 MB oleh batas body Vercel, meskipun UI menerima 5 MB.
- Akun demo bersifat publik. Jangan memakai kredensial ini untuk data nyata.

## Jalankan lokal

Butuh Python 3.11 dan Node.js 18+.

**Back-end (mode demo, SQLite):**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app:app --reload --port 8000
```

`app.py` menyalin `demo/sentimen_demo.db` ke folder sementara dan memakai salinan
itu, jadi tidak perlu menyiapkan MySQL. API ada di `http://127.0.0.1:8000`,
dokumentasi di `/docs`.

**Front-end:**

```powershell
cd frontend
npm install
"VITE_API_URL=http://127.0.0.1:8000" | Out-File -Encoding utf8 .env.local
npm run dev
```

Buka `http://localhost:5173`.

**Mode penelitian (MySQL 8):** siapkan MySQL, salin `.env.example` menjadi
`.env` dan isi `DB_*`, lalu jalankan migrasi/seed dan impor ulasan. Dataset
mentah dan hasil antara tidak ikut di repo (lihat `.gitignore`), jadi langkah ini
memerlukan salinan data proyek.

## Struktur

```text
app.py                  entrypoint Vercel (salin DB demo ke /tmp)
backend/app/            FastAPI: router, model ORM, skema, keamanan
core/                   praproses teks + kamus slang
ml/                     pelatihan dan evaluasi model
models/                 model_card.json + sentiment_v1.joblib
demo/                   SQLite demo (6.207 ulasan)
scripts/                koleksi data, pelatihan, impor, seed, verifikasi
frontend/               React + Vite
data/                   kamus slang; data mentah/label tidak di-commit
artifacts/ reports/     metrik, log eksperimen, keputusan model
docs/                   metodologi CRISP-DM dan panduan labeling
tests/                  tes unit dan API
```

## Catatan repo

- Repo ini hanya berisi aplikasi. Naskah, lampiran, dan data pribadi tidak
  disertakan.
- `models/sentiment_v1.joblib` (0,27 MB) sengaja di-commit agar demo bisa
  memuat model tanpa langkah pelatihan.
- `demo/sentimen_demo.db` di-commit agar demo publik punya data.
- File `.env` asli tidak pernah di-commit; gunakan `.env.example`.
- Perintah uji: `pytest` untuk back-end, `npm run build` untuk front-end.
