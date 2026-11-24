# Folder Pelabelan

| Berkas | Status | Keterangan |
| --- | --- | --- |
| `to_label.csv` | dibuat otomatis | 2.000 sampel acak berstrata untuk dilabeli pengguna |
| `labels.csv` | **dibuat oleh pengguna** | Hasil verifikasi label; dibuat oleh `scripts/labeling_tool.py` |
| `reliability_sample.csv` | dibuat otomatis | 300 sampel untuk labeler kedua (uji Cohen's kappa) |
| `reliability_labels.csv` | **dibuat labeler kedua** | Label mandiri dari orang kedua |

Kolom `to_label.csv`: `id, content, rating, suggested_label`.
`suggested_label` hanya saran dari rating dan **bukan** label final.

## Cara melabeli

```powershell
python scripts\labeling_tool.py
```

Buka <http://127.0.0.1:8765>. Label tersimpan otomatis ke `labels.csv`.
Alat bisa ditutup dan dibuka lagi tanpa kehilangan progres.

## Uji keandalan

```powershell
python scripts\labeling_tool.py --input data\labeling\reliability_sample.csv --output data\labeling\reliability_labels.csv --port 8766
python scripts\compute_kappa.py
```

Jangan mengisi label dari rating secara massal tanpa persetujuan eksplisit.
Baca `docs/labeling_guideline.md` sebelum mulai.

## Pilot pelabelan teks 300 ulasan (6 November 2026)

Pilot ini menguji apakah label rating bisa diganti label berbasis isi kalimat.

| Berkas | Status | Keterangan |
| --- | --- | --- |
| `pilot_300.csv` | dibuat otomatis | 300 ulasan unik dari split latih; test set tidak dipakai |
| `pilot_300_metadata.json` | dibuat otomatis | Komposisi strata, pola kata, dan distribusi rating |
| `pilot_300_labels.csv` | **dibuat pengguna** | Hasil pelabelan teks oleh pengguna |
| `pilot_300_labels_2.csv` | opsional | Labeler kedua untuk Cohen's kappa antar-manusia |

Komposisi pilot:

- 16 teks dengan label rating ganda (kontradiksi).
- 57 negatif biasa + 35 negatif yang memuat kata positif.
- 57 positif biasa + 35 positif yang memuat kata negatif.
- 100 ulasan rating 3.

Karena kasus kontradiktif dan rating 3 sengaja diperbanyak, kappa pilot adalah
**diagnostik kualitas label**, bukan estimasi proporsi di seluruh populasi.
Sampel ini juga hanya berasal dari split latih agar test set tetap tersegel.

Cara menjalankan:

```powershell
python scripts\labeling_tool.py --input data\labeling\pilot_300.csv ^
  --output data\labeling\pilot_300_labels.csv --port 8767 --blind ^
  --title "Pilot Pelabelan Teks 300 Ulasan"
```

Buka <http://127.0.0.1:8767>. Mode `--blind` menyembunyikan rating dan saran
rating agar label murni dari isi teks. Label tersimpan otomatis setiap kali
tombol ditekan.

Setelah selesai:

```powershell
python scripts\compute_pilot_agreement.py
```

Hasilnya: `artifacts/metrics/pilot_label_agreement.json` dan
`artifacts/metrics/pilot_label_disagreements.csv`. Angka `cohen_kappa_rating_vs_text`
menunjukkan seberapa jauh label rating menyimpang dari label teks.

Untuk labeler kedua:

```powershell
python scripts\labeling_tool.py --input data\labeling\pilot_300.csv ^
  --output data\labeling\pilot_300_labels_2.csv --port 8768 --blind ^
  --title "Pilot Pelabelan Teks 300 Ulasan (Labeler 2)"
python scripts\compute_pilot_agreement.py ^
  --second data\labeling\pilot_300_labels_2.csv
```

## Uji kappa antar-manusia (60 ulasan)

Kappa pilot (0,2433) mengukur rating vs teks, bukan keandalan manusia. Untuk
mengukur keandalan label, dua orang melabeli subset yang sama secara terpisah.

Aturan netral yang dipakai: **netral hanya jika tidak ada polaritas sama sekali**.
Ulasan campuran pujian+keluhan tidak otomatis netral; ikuti polaritas dominan.
Label pilot 300 dibuat sebelum aturan ini dipertegas, sehingga subset 60 dilabeli
ulang dari awal oleh kedua pelabel agar sebanding.

| Berkas | Status | Keterangan |
| --- | --- | --- |
| `pilot_reliability_60.csv` | dibuat otomatis | 60 ulasan; rating dan saran dikosongkan |
| `pilot_reliability_60_key.csv` | dibuat otomatis | Kunci audit (**jangan** diberikan ke pelabel) |
| `pilot_reliability_60_labels_1.csv` | **pelabel 1** | Label segar pelabel 1 |
| `pilot_reliability_60_labels_2.csv` | **pelabel 2** | Label segar pelabel 2 |

Komposisi: 20 netral, 20 positif, 20 negatif berdasarkan label pilot. Kelas
netral dan positif sengaja diperbanyak, jadi proporsi subset bukan estimasi
populasi.

```powershell
python scripts\prepare_reliability_subset.py
```

Dua server terpisah agar tidak saling menimpa:

```powershell
python scripts\labeling_tool.py --input data\labeling\pilot_reliability_60.csv ^
  --output data\labeling\pilot_reliability_60_labels_1.csv --port 8768 --blind
python scripts\labeling_tool.py --input data\labeling\pilot_reliability_60.csv ^
  --output data\labeling\pilot_reliability_60_labels_2.csv --port 8769 --blind
```

Setelah kedua pelabel selesai:

```powershell
python scripts\compute_human_kappa.py
```

Hasilnya: `artifacts/metrics/human_kappa_60.json` dan
`artifacts/metrics/human_kappa_60_disagreements.csv`. Kappa <0,40 lemah,
0,40–0,60 sedang, >0,60 baik. Jika rendah, perbaiki panduan sebelum relabeling
skala penuh.

Hasil pilot lengkap: `reports/pilot_label_agreement.md`.

## Relabeling v3: 2.000 ulasan (dibatalkan)

> **Status: dibatalkan 6 November 2026.** Pengguna menghentikan relabeling
> 2.000 ulasan karena waktu dan tenaga. Tidak ada label v3 yang tersimpan.
> Sampel dan skrip tetap disimpan untuk reproduksi, tetapi tidak dipakai
> melatih model. v1 tetap model produksi.

Setelah kappa antar-manusia 0,9249, relabeling skala penuh sempat dimulai.
Sampel diambil hanya dari split latih lama, dideduplikasi, dan 300 teks pilot
dikeluarkan.

| Berkas | Status | Keterangan |
| --- | --- | --- |
| `v3_2000.csv` | dibuat otomatis | 2.000 teks unik; rating dan saran dikosongkan |
| `v3_2000_key.csv` | dibuat otomatis | Kunci audit (**jangan** diberikan ke pelabel) |
| `v3_2000_metadata.json` | dibuat otomatis | Alokasi, stratum, dan catatan |
| `v3_2000_labels.csv` | **dibuat pengguna** | Label teks untuk model v3 |

Alokasi proporsional terhadap distribusi rating teks unik:

| Rating | Sampel |
| --- | ---: |
| 1 | 960 |
| 2 | 172 |
| 3 | 138 |
| 4 | 118 |
| 5 | 612 |

Stratum audit: 999 negatif biasa, 638 positif biasa, 138 rating 3, 133 negatif
kontradiktif, 92 positif kontradiktif. Tidak ada stratum "kontradiksi label"
karena deduplikasi membuang teks duplikat yang memiliki rating berbeda; teks
seperti itu tidak boleh masuk split terpisah karena akan bocor.

```powershell
python scripts\labeling_tool.py --input data\labeling\v3_2000.csv ^
  --output data\labeling\v3_2000_labels.csv --port 8770 --blind ^
  --title "Relabeling Teks v3 - 2.000 Ulasan"
```

Buka <http://127.0.0.1:8770>. Label tersimpan otomatis; pekerjaan boleh
dihentikan dan dilanjutkan kapan saja. Setelah 2.000/2.000 selesai, split baru
(group-aware) dan model v3 dibuat terpisah dari v1.

## Relabeling khusus kandidat netral (8 November 2026)

Fokus: memperbaiki label kelas netral tanpa melabeli ulang seluruh dataset.
Sumber hanya split latih; test set resmi 1.242 baris tidak dipakai.

| Berkas | Status | Keterangan |
| --- | --- | --- |
| `neutral_relabel.csv` | dibuat otomatis | 305 teks netral unik; rating dan saran dikosongkan |
| `neutral_relabel_key.csv` | dibuat otomatis | Kunci audit (**jangan** diberikan ke pelabel) |
| `neutral_relabel_metadata.json` | dibuat otomatis | Jumlah, stratum, dan catatan |
| `neutral_relabel_labels.csv` | **dibuat pengguna** | Label teks hasil relabeling netral |

Cakupan:

- 418 baris berlabel netral (rating 3) di split latih; 416 teks unik.
- 112 baris sudah tercakup pilot 300 dan memakai label teks pilot.
- 305 teks unik sisanya perlu dilabeli.
- Stratum audit: 151 tanpa petunjuk kata, 105 mengandung kata negatif,
  30 mengandung kata positif, 19 mengandung keduanya.

```powershell
python scripts\prepare_labeling_neutral.py
python scripts\labeling_tool.py --input data\labeling\neutral_relabel.csv ^
  --output data\labeling\neutral_relabel_labels.csv --port 8771 --blind ^
  --title "Relabeling Teks Netral - Kandidat Rating 3"
```

Buka <http://127.0.0.1:8771>. Mode `--blind` menyembunyikan rating dan label
lama. Label hanya tersimpan saat tombol Positif/Netral/Negatif ditekan.

Setelah selesai, label digabung dengan label pilot untuk seluruh kandidat netral,
lalu model dilatih ulang. Evaluasi tetap tidak memakai test set resmi sampai
protokol baru disepakati.

### Review 37 label netral

Hasil pertama menunjukkan 37 teks ditandai netral, tetapi 17 di antaranya masih
memuat keluhan eksplisit. Sebelum dipakai melatih model, 37 teks itu ditinjau
ulang dengan aturan ketat.

| Berkas | Status | Keterangan |
| --- | --- | --- |
| `neutral_review.csv` | dibuat otomatis | 37 teks yang sebelumnya ditandai netral |
| `neutral_review_labels.csv` | **awal + hasil review** | Label awal `netral`; diubah bila perlu |
| `neutral_review_metadata.json` | dibuat otomatis | Catatan review |

```powershell
python scripts\prepare_neutral_review.py
python scripts\labeling_tool.py --input data\labeling\neutral_review.csv ^
  --output data\labeling\neutral_review_labels.csv --port 8772 --blind ^
  --title "Review 37 Label Netral" ^
  --note 'Pilih NETRAL hanya jika tidak ada polaritas sama sekali. Campuran pujian+keluhan atau keluhan ringan bukan netral: ikuti polaritas dominan, lalu kalimat penutup, lalu negatif.'
```

Buka <http://127.0.0.1:8772>. Semua teks sudah bertanda netral; ubah hanya bila
teks memuat polaritas. Setelah review, label hasil review menggantikan 37 label
netral pada `neutral_relabel_labels.csv` sebelum pelatihan ulang.

Hasil review: **25 dari 37 berubah** (24 menjadi negatif, 1 menjadi positif),
**12 tetap netral**. Distribusi final 305 teks: **290 negatif, 12 netral,
3 positif**. Berkas hasil:

| Berkas | Keterangan |
| --- | --- |
| `neutral_relabel_labels_final.csv` | 305 label final setelah review |
| `neutral_review_changes.csv` | Perbandingan label awal vs final untuk 37 teks |
| `neutral_review_result.json` | Ringkasan transisi dan distribusi |

Setelah review ketat, hanya **12 dari 4.585 baris latih (0,26%)** yang benar-benar
netral. Model tetap tidak memprediksi netral; lihat
`reports/v3_neutral_reviewed.md`. Dengan definisi ketat, kelas netral terlalu
langka untuk dipelajari model 3 kelas.



