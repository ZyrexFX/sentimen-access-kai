# Pilot Pelabelan Teks 300 Ulasan

Tanggal: 6 November 2026
Tujuan: mengukur seberapa jauh label berbasis rating menyimpang dari label yang
dibaca dari keseluruhan kalimat.

## Protokol

- Sampel: 300 ulasan unik dari **split latih saja**. Test set resmi (1.242 baris)
  tidak dimuat dan tidak dievaluasi.
- Pelabelan dilakukan dengan `scripts/labeling_tool.py --blind`, sehingga rating
  dan saran rating tidak terlihat saat memberi label.
- Komposisi sengaja diperkaya kasus kontradiktif:

| Stratum | n |
| --- | ---: |
| Teks dengan label rating ganda (kontradiksi) | 16 |
| Negatif biasa | 57 |
| Negatif yang memuat kata positif | 35 |
| Positif biasa | 57 |
| Positif yang memuat kata negatif | 35 |
| Rating 3 | 100 |
| **Total** | **300** |

- Distribusi saran rating: netral 104, negatif 99, positif 97.
- Semua 300 ulasan berhasil dilabeli (0 kosong).

## Hasil utama

| Metrik | Nilai |
| --- | ---: |
| Ulasan dibandingkan | 300 |
| Kesesuaian rating vs teks | 49,33% |
| Cohen's kappa (rating vs teks) | **0,2433** |
| Target kappa 0,60 | belum terpenuhi |

Distribusi label teks: **negatif 221, positif 51, netral 28**.
Tidak ada ulasan yang ditandai sarkasme (0 dari 300).

### Confusion matrix (baris = label rating, kolom = label teks)

| rating \ teks | positif | netral | negatif |
| --- | ---: | ---: | ---: |
| positif (n=97) | 48 | 14 | 35 |
| netral (n=104) | 2 | 8 | 94 |
| negatif (n=99) | 1 | 6 | 92 |

### Per stratum

| Stratum | n | Kesesuaian | Kappa |
| --- | ---: | ---: | ---: |
| Kontradiksi label | 16 | 62,50% | 0,36 |
| Negatif biasa | 57 | 98,25% | tidak terdefinisi |
| Negatif kontradiktif | 35 | 82,86% | tidak terdefinisi |
| Positif biasa | 57 | 75,44% | tidak terdefinisi |
| Positif kontradiktif | 35 | 5,71% | tidak terdefinisi |
| Rating 3 | 100 | 8,00% | tidak terdefinisi |

Kappa per stratum bernilai `null` ketika salah satu sisi hanya berisi satu kelas
(misalnya seluruh stratum negatif biasa diberi label negatif), karena kappa tidak
terdefinisi pada kondisi tersebut.

## Interpretasi

1. **Rating bukan pengganti yang baik untuk label sentimen teks.** Kappa 0,2433
   termasuk rendah dan kesesuaian hanya 49,33%.
2. **Kesalahan tidak simetris.** Rating negatif hampir selalu dikonfirmasi
   (92 dari 99). Sumber utama penyimpangan ada di rating 3 dan rating tinggi:
   - 94 dari 104 ulasan rating 3 dilabeli **negatif**.
   - 35 dari 97 ulasan rating positif dilabeli **negatif**.
3. **Stratum kontradiktif memang paling meleset.** Positif kontradiktif hanya
   5,71% sesuai, sesuai rancangan sampel.
4. **Kelas netral sangat langka.** Hanya 28 dari 300 (9,3%), dan hanya 8 dari 104
   ulasan rating 3 yang dinilai netral. Jika aturan netral tidak dipertegas,
   model baru berisiko mengulang masalah v1: F1 netral mendekati nol.

## Uji keandalan antar-manusia (60 ulasan)

Untuk memisahkan "rating yang buruk" dari "pelabel yang tidak konsisten", 60
ulasan dari pilot dilabeli ulang secara segar oleh dua pelabel dengan panduan
yang sama. Aturan netral yang dipakai: netral hanya jika tidak ada polaritas
sama sekali. Sampel distratifikasi 20 netral, 20 positif, 20 negatif berdasarkan
label pilot (bukan sampel acak).

| Metrik | Nilai |
| --- | ---: |
| Ulasan dibandingkan | 60 |
| Kesesuaian antar-manusia | **95,00%** |
| Cohen's kappa antar-manusia | **0,9249** |
| Target 0,60 | terpenuhi |

Confusion matrix (baris = pelabel 1, kolom = pelabel 2):

| pelabel 1 \ pelabel 2 | positif | netral | negatif |
| --- | ---: | ---: | ---: |
| positif | 20 | 0 | 0 |
| netral | 1 | 17 | 1 |
| negatif | 0 | 1 | 20 |

Per kelas: positif 95,24%, netral 85,00%, negatif 90,91%. Hanya ada 3
ketidaksesuaian:

- P051: "cukup bagus cuman di hp saya tidak ada menu kelola perjalanannya" -
  netral vs positif.
- P264: "ada udah di balik batu batunya hilang penumpang nya datang??" -
  netral vs negatif (teks sangat ambigu).
- P145: campuran pujian dan keluhan panjang - negatif vs netral. Menurut aturan
  baru, ulasan campuran tidak otomatis netral, sehingga label negatif lebih
  sesuai panduan.

Label pilot lama juga dibandingkan dengan label segar: kesesuaian 91,67% dengan
pelabel 1 (kappa 0,875) dan 90,00% dengan pelabel 2 (kappa 0,850). Artinya
perubahan aturan netral hanya menggeser sedikit label; hasil pilot 300 relatif
stabil.

## Keterbatasan yang harus dilaporkan

- Sampel pilot **bukan sampel acak populasi**. Kasus kontradiktif dan rating 3
  sengaja diperbanyak, sehingga 49,33% dan kappa 0,2433 adalah **diagnostik**,
  bukan estimasi proporsi di seluruh data.
- Subset keandalan juga distratifikasi 20/20/20, sehingga kappa 0,9249 adalah
  keandalan antar-manusia pada sampel seimbang, bukan estimasi populasi.
- Pelabel 1 adalah orang yang sama dengan pelabel pilot sebelumnya, sehingga
  masih ada kemungkinan efek ingatan meskipun label dibuat ulang.
- Karena penyimpangan rating-vs-teks terpusat pada rating 3, sebagian perbedaan
  tetap bisa disebabkan definisi netral, bukan semata rating yang salah. Namun
  dengan kappa antar-manusia 0,9249, penjelasan "pelabel tidak konsisten" menjadi
  jauh lebih lemah.
- Sarkasme tidak ditandai satu pun; jika ada sarkasme nyata, labelnya belum
  terverifikasi.

## Berkas

- `data/labeling/pilot_300.csv` - sampel
- `data/labeling/pilot_300_metadata.json` - komposisi dan aturan sampling
- `data/labeling/pilot_300_labels.csv` - label pengguna
- `data/labeling/pilot_reliability_60.csv` - subset uji keandalan
- `data/labeling/pilot_reliability_60_key.csv` - kunci audit subset
- `data/labeling/pilot_reliability_60_labels_1.csv`, `..._labels_2.csv` - label dua pelabel
- `artifacts/metrics/pilot_label_agreement.json` - ringkasan rating vs teks
- `artifacts/metrics/pilot_label_disagreements.csv` - 152 contoh ketidaksesuaian
- `artifacts/metrics/human_kappa_60.json` - ringkasan kappa antar-manusia
- `artifacts/metrics/human_kappa_60_disagreements.csv` - 3 contoh ketidaksesuaian
- `scripts/prepare_labeling_pilot.py`, `scripts/compute_pilot_agreement.py`,
  `scripts/prepare_reliability_subset.py`, `scripts/compute_human_kappa.py`

## Kesimpulan

Bukti awal mendukung keputusan mengganti label rating dengan label teks. Kappa
rating-vs-teks hanya 0,2433, sedangkan kappa antar-manusia 0,9249. Artinya
penyimpangan hampir seluruhnya berasal dari label rating yang tidak mencerminkan
isi kalimat, bukan dari pelabel yang tidak konsisten. Definisi netral juga sudah
dipertegas dan terbukti dapat diterapkan secara konsisten.

Relabeling 2.000 ulasan **dibatalkan** karena keterbatasan waktu dan tenaga.
Sebagai gantinya, dilakukan diagnostik tanpa pelabelan baru: pipeline v1 dilatih
ulang tanpa 300 teks pilot, lalu diuji pada label teks pilot. Hasilnya akurasi
0,8433 dan macro-F1 0,5566, tetapi F1 netral 0,0000 karena model tidak
memprediksi netral satu kali pun. Rincian ada di
`reports/v1_text_pilot_diagnostic.md`.

Dengan demikian, v1 tetap model produksi dan skripsi. Pilot 300 dan diagnostik
ini dilaporkan sebagai temuan kualitas label serta batasan penelitian. Model v1,
test set resmi, dan `models/model_card.json` tidak diubah.
