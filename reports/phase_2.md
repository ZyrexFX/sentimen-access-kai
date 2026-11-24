# Laporan Fase 2 — Pra-pemrosesan dan Pelabelan

Tanggal eksekusi: **2 November 2026**
Status gerbang: **LULUS DENGAN CATATAN — memakai jalur cadangan label berbasis rating**
Pemetaan CRISP-DM: **Data Preparation** (fase ke-3 dari 6). Lihat `docs/metodologi_crispdm.md`.

> **Persetujuan pengguna.** Pengguna menyatakan pelabelan manual tidak memungkinkan
> dan secara eksplisit menyetujui pemakaian label berbasis rating. Sesuai PRD,
> keputusan ini dicatat sebagai **keterbatasan penelitian**. Agent tidak mengarang
> label manual; label dihasilkan program dari rating dan ditandai
> `label_source=rating_fallback`.

---

## 1. Pra-pemrosesan

File: `core/preprocess.py` — satu-satunya sumber fungsi pembersihan teks, dipakai
oleh skrip pelatihan dan (nanti) API.

Urutan langkah yang diimplementasikan:

1. `to_lowercase` — huruf kecil.
2. `remove_urls`, `remove_mentions_hashtags`, `remove_emojis`,
   `remove_numbers_and_punctuation` — buang URL, mention, hashtag, emoji, angka,
   dan tanda baca.
3. `normalize_repeated_letters` — `bagusss` → `bagus`, `mantapppp` → `mantap`.
4. `normalize_slang_tokens` — memakai `data/lexicon/slang_id.csv`.
5. `combine_negation` — `tidak bisa` → `tidak_bisa`.
6. `remove_stopwords` — daftar Sastrawi **dikurangi** kata negasi
   (`tidak`, `bukan`, `belum`, `jangan`, `kurang`, `tanpa`).
7. `stem_tokens` — stemming Sastrawi; kata gabungan negasi distem per bagian
   (`tidak_menggunakan` → `tidak_guna`) dan cache disimpan di
   `data/processed/preprocess_cache.json`.

Fungsi publik utama: `clean_text(text)` mengembalikan string token yang dipisah
spasi dan tidak pernah melempar galat untuk `None`/teks kosong.

### Kamus slang

- Sumber: <https://github.com/nasalsabila/kamus-alay> (Colloquial Indonesian
  Lexicon, 15.006 baris).
- Publikasi: Salsabila et al., *Colloquial Indonesian Lexicon*, IALP 2018,
  <https://ieeexplore.ieee.org/abstract/document/8629151>.
- Repositori **tidak memiliki berkas LICENSE eksplisit**; dipakai untuk riset
  akademik dengan atribusi dan sitasi.
- Hasil gabungan + 77 tambahan istilah aplikasi: **4.365 mapping unik** di
  `data/lexicon/slang_id.csv`. Tambahan ditandai `source=tambahan_proyek`.
- Contoh tambahan: `gk/gak/ga` → `tidak`, `apk` → `aplikasi`, `lemot` → `lambat`,
  `gajelas` → `tidak jelas`, `mesen` → `pesan`.

### Tes unit

Perintah:

```powershell
.\.venv\Scripts\python.exe -m pytest tests\test_preprocess.py -v
```

Hasil nyata: **9 passed** (log: `reports/phase_2_pytest.log`).

| Tes | Status |
| --- | --- |
| Huruf berulang ternormalisasi | LULUS |
| Negasi dipertahankan dan digabung | LULUS |
| Semua kata negasi tidak terbuang | LULUS |
| URL, mention, hashtag, emoji terhapus | LULUS |
| Angka dan tanda baca terhapus | LULUS |
| Slang terkonversi | LULUS |
| Stopword dihapus, kata bermakna bertahan | LULUS |
| Teks kosong/None/NaN tidak galat | LULUS |
| Huruf kecil | LULUS |

### Statistik pra-pemrosesan

Sumber: `artifacts/metrics/phase2_preprocess_stats.json`.

| Statistik | Nilai |
| --- | --- |
| Baris diproses | 6.214 |
| Rata-rata kata asli | 17,10 |
| Rata-rata token bersih | 9,49 |
| Kosong setelah dibersihkan | 7 |
| Ukuran kosakata | 5.482 |
| Token negasi gabungan | 4.491 |

7 ulasan menjadi kosong karena seluruh katanya stopword; ulasan ini dikeluarkan
dari pool pelabelan (pool final **6.207**).

10 token terbanyak: `aplikasi` (2.561), `tiket` (2.545), `tidak_bisa` (1.359),
`kai` (1.059), `kereta` (1.026), `pesan` (901), `mudah` (845), `banget` (703),
`bayar` (669), `beli` (664).

---

## 2. Contoh sebelum dan sesudah pembersihan (10 baris)

| # | Teks asli | Setelah dibersihkan |
| ---: | --- | --- |
| 1 | tolong Kereta Api Lokal Arjonegoro ditambah Gerbongnya atau armadanya. masa harus mesen tiket jam 12 malam kalau mau dapat kaya war tiket aja | tolong kereta api lokal arjonegoro tambah gerbong armada pesan tiket jam malam kayak war tiket |
| 2 | ini kenapa aplikasinya tidak bisa login lalu kolom buat ngetik tidak bisa menggunakan pembaca layar saya pengguna tunanetra mohon diperbaiki. | aplikasi tidak_bisa login kolom ketik tidak_bisa baca layar guna tunanetra baik |
| 3 | sangat puas dalam pelayanan | puas layan |
| 4 | ruwet buat pemula | ruwet mula |
| 5 | beli tiket di Desember gk pernah muncul list tiketnya | beli tiket desember tidak_pernah muncul list tiket |
| 6 | Aku instal lg KAI ACCESS, krn mungkin error apk ini, krn setiap pesan tiket selalu kembali ke awal, padahal email dan kata sandi ku bnar, knp ini?, mudah mudahan dgn kembali instal apk ini bisa normal lg. | instal kai access error aplikasi pesan tiket email sandi ku mudah mudah instal aplikasi normal |
| 7 | Aplikasi minta update tetapi begitu update malah log out. Udah gitu pake password yang lama ga mau. Parah! | aplikasi update update log out pakai password tidak_mau parah |
| 8 | aplikasi busuk, pesen tiket kereta tambah ruwet, sudah pesen tapi kode pembayarannya tidak muncul, sudah saya telfon CS nya, CS nya gak bisa kirim ulang kode pembayarannya, malah di suruh pesen ulang... keburu habis bro tiket e dasar aplikasi busuk.... cuihhh | aplikasi busuk pesan tiket kereta ruwet pesan kode bayar tidak_muncul telepon cs cs tidak_bisa kirim ulang kode bayar suruh pesan ulang keburu habis bro tiket dasar aplikasi busuk cuih |
| 9 | Sebenarnya aplikasi ini sangat membantu dan memudahkan dalam pemesanan tiket kereta api. Tapi... Masih ada beberapayg perlu diperbaiki lagi systemnya. Untuk topup saja harus menunggu 15menit sampai dana masuk. Saat ingin memasukkan no. Kartu debit juga tidak bisa. Padahal aplikasi juga sudah update *edited: baru juga update, lah aplikasinya malah lemot. mau ubah seat aja susahnya minta ampun. sampai 2x login tetep aja susah ubah seat😤 | aplikasi bantu mudah mesan tiket kereta api beberapayg baik systemnya isi ulang tunggu menit dana masuk no kartu debit tidak_bisa aplikasi update edited update aplikasi lambat ubah kursi susah ampun login susah ubah kursi |
| 10 | Lemottt, gajelas, padahal kita sudah upload data tapi gak terdaftar. tolong diperbaiki lagiiii. kalau bisa di ulang kayak dulu aja jual offline juga | lambat tidak_jelas upload data tidak_daftar tolong baik ulang kayak jual offline |

Catatan jujur: masih ada bentuk yang belum sempurna, misalnya `beberapayg`,
`systemnya`, dan `mesan` (typo yang tidak ada di kamus), serta `mula` hasil
stemming `pemula`. Ini akan dicatat sebagai keterbatasan pra-pemrosesan.

---

## 3. Persiapan pelabelan

Skrip: `scripts/prepare_labeling.py`
Sumber: `data/processed/reviews_clean.csv` (6.214 baris; 6.207 bisa dilabeli).

| Berkas | Isi |
| --- | --- |
| `data/labeling/to_label.csv` | **2.000** ulasan acak berstrata; kolom `id, content, rating, suggested_label` |
| `data/labeling/reliability_sample.csv` | **300** ulasan untuk labeler kedua; kolom `id, content, rating, suggested_label, label_2, sarkasme_2` |
| `artifacts/metrics/phase2_label_sample_stats.json` | Statistik sampel |

`id` memakai `reviewId` agar bisa digabung kembali dengan dataset.

### Distribusi saran label (BUKAN label final)

| Kelas | Sampel 2.000 | % | Pool 6.207 | % |
| --- | ---: | ---: | ---: | ---: |
| positif | 774 | 38,70 | 2.403 | 38,71 |
| netral | 169 | 8,45 | 523 | 8,43 |
| negatif | 1.057 | 52,85 | 3.281 | 52,86 |

Rasio ketidakseimbangan kelas terbesar/terkecil: **6,26 : 1**. Distribusi ini
berasal dari **saran rating**, jadi belum bisa dipakai sebagai hasil penelitian.
Distribusi final menunggu `labels.csv` dari pengguna.

### 3.1 Label final berbasis rating (jalur cadangan)

Setelah pengguna menyetujui jalur cadangan, label dibuat program dengan aturan:

| Rating | Label |
| --- | --- |
| 1–2 | negatif |
| 3 | netral |
| 4–5 | positif |

Perintah:

```powershell
python scripts\apply_rating_labels.py --consent
```

Hasil nyata: **6.207 ulasan** berlabel (7 ulasan kosong setelah pra-pemrosesan
dikeluarkan), tersimpan di `data/labeling/labels.csv` dan
`data/processed/reviews_labeled.csv`.

| Kelas | Jumlah | Persentase |
| --- | ---: | ---: |
| positif | 2.403 | 38,71% |
| netral | 523 | 8,43% |
| negatif | 3.281 | 52,86% |
| **Total** | **6.207** | **100,00%** |

Rasio ketidakseimbangan final: **6,27 : 1**. Seluruh baris memiliki
`label_source=rating_fallback` dan `sarkasme=0` (tidak ada penandaan sarkasme
manual). Statistik: `artifacts/metrics/phase2_rating_label_stats.json`.

**Keterbatasan wajib:** label tidak diverifikasi terhadap isi teks. Ulasan rating
tinggi yang berisi keluhan (misalnya kata `tidak_bisa` muncul 175 kali di kelas
positif saran rating) tetap dilabeli positif. Ini harus ditulis di Bab III/IV dan
laporan akhir.

---

## 4. Alat bantu pelabelan

File: `scripts/labeling_tool.py` (server lokal, tanpa internet, tanpa dependensi
tambahan).

```powershell
python scripts\labeling_tool.py
# buka http://127.0.0.1:8765
```

Fitur:

- Menampilkan teks ulasan, rating, dan saran label (hanya petunjuk).
- Tombol **Positif / Netral / Negatif** + centang **sarkasme**.
- Label langsung disimpan ke `data/labeling/labels.csv` setiap klik.
- Progres, navigasi sebelumnya/berikutnya, lompat ke yang belum dilabeli.
- Pintasan keyboard `1`/`2`/`3`, panah kiri/kanan.
- Responsif sampai lebar 360 px.
- Bisa dilanjutkan kapan saja (label yang sudah ada dimuat ulang).

Uji nyata: server dijalankan dan halaman diakses → **HTTP 200**, 2.000 item
termuat, status awal `labeled: 0`. Tidak ada label yang diisi oleh agent.

Panduan lengkap: `docs/labeling_guideline.md`.

---

## 5. Kata paling sering per kelas (label rating final)

Karena label final memakai jalur cadangan rating, tabel ini menggambarkan label
rating, bukan label manual. Angka akan sama dengan data latih yang dipakai model.

| Peringkat | Positif (n=2.403) | Netral (n=523) | Negatif (n=3.281) |
| ---: | --- | --- | --- |
| 1 | mudah (747) | tiket (227) | aplikasi (1.794) |
| 2 | tiket (613) | aplikasi (215) | tiket (1.705) |
| 3 | aplikasi (552) | tidak_bisa (163) | tidak_bisa (1.021) |
| 4 | kai (508) | tolong (116) | pesan (594) |
| 5 | kereta (397) | kereta (96) | kereta (533) |
| 6 | bantu (380) | pesan (92) | banget (494) |
| 7 | bagus (283) | bayar (91) | error (492) |
| 8 | cepat (241) | baik (90) | kai (491) |
| 9 | layan (230) | jadwal (70) | beli (453) |
| 10 | pesan (215) | error (63) | jadwal (445) |

Perhatikan: kelas "positif" masih memuat `tidak_bisa` (175 kali). Artinya sebagian
ulasan rating 4–5 tetap berisi keluhan. Ini bukti bahwa label dari rating bersifat
bising dan menjadi keterbatasan utama penelitian.

---

## 6. Uji keandalan (Cohen's kappa)

**Tidak dapat dihitung.** PRD meminta kesesuaian rating dengan label manual pada
300 ulasan, tetapi pelabelan manual tidak dilakukan (pengguna memilih jalur
cadangan). Agent tidak boleh mengarang label manual, sehingga angka kappa tidak
tersedia dan **tidak dilaporkan sebagai angka**.

Yang tetap disiapkan bila di kemudian hari ada pelabelan manual:

```powershell
python scripts\labeling_tool.py --input data\labeling\reliability_sample.csv --output data\labeling\reliability_labels.csv --port 8766
python scripts\compute_kappa.py
```

Keluaran: `artifacts/metrics/phase2_kappa.json`. Target PRD **≥ 0,60** belum
dapat dinilai. Ketiadaan ukuran keandalan ini dicatat sebagai keterbatasan
penelitian.

---

## 7. Gerbang Fase 2

| Kriteria | Status | Bukti |
| --- | --- | --- |
| Tes unit pra-pemrosesan lulus | **LULUS** | 9/9 tes, `reports/phase_2_pytest.log` |
| `labels.csv` terisi | **LULUS (jalur cadangan)** | 6.207 baris, `label_source=rating_fallback`, persetujuan pengguna |
| Kappa terhitung | **TIDAK DAPAT DIUKUR** | Pelabelan manual tidak dilakukan; dicatat sebagai keterbatasan |
| Distribusi kelas dilaporkan | **LULUS** | Distribusi label rating final (6.207) |

**Status: LULUS DENGAN CATATAN.** Gate kappa tidak terpenuhi karena tidak ada
label manual; ini deviasi terkontrol yang disetujui pengguna dan wajib ditulis
sebagai keterbatasan penelitian.

---

## 8. Keputusan pengguna (sudah diambil)

1. **Pelabelan manual tidak memungkinkan.** Pengguna memilih jalur cadangan.
2. **Persetujuan eksplisit diberikan** untuk memakai label berbasis rating
   sepenuhnya. Keputusan dicatat di laporan ini dan `docs/experiment_log.md`.
3. **Konsekuensi:** Cohen's kappa tidak dapat dihitung; seluruh hasil model nanti
   mencerminkan kualitas label rating, bukan label manual.
4. Fase 3 dilanjutkan dengan dataset berlabel rating (6.207 ulasan).

---

## 9. Perintah yang dijalankan pada fase ini

```powershell
python scripts\build_lexicon.py
python scripts\preprocess_reviews.py
python -m pytest tests\test_preprocess.py -v
python scripts\prepare_labeling.py
python scripts\labeling_tool.py --no-browser --port 8765   # uji HTTP GET
python scripts\apply_rating_labels.py --consent
```

File utama yang dihasilkan:

```text
core/preprocess.py
data/lexicon/slang_id.csv
data/lexicon/README.md
data/processed/reviews_clean.csv
data/processed/reviews_labeled.csv
data/processed/preprocess_cache.json
data/labeling/to_label.csv
data/labeling/labels.csv
data/labeling/reliability_sample.csv
artifacts/metrics/phase2_preprocess_stats.json
artifacts/metrics/phase2_preprocess_samples.csv
artifacts/metrics/phase2_label_sample_stats.json
artifacts/metrics/phase2_rating_label_stats.json
scripts/build_lexicon.py
scripts/preprocess_reviews.py
scripts/prepare_labeling.py
scripts/labeling_tool.py
scripts/compute_kappa.py
scripts/apply_rating_labels.py
tests/test_preprocess.py
docs/labeling_guideline.md
```
