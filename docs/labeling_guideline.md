# Panduan Pelabelan Sentimen

Panduan ini dipakai untuk memberi label **positif**, **netral**, atau **negatif**
pada ulasan aplikasi Access by KAI. Label dipakai sebagai data latih dan data uji
model, sehingga konsistensi sangat penting.

## 1. Prinsip utama

1. **Label ditentukan oleh isi teks, bukan rating.** Rating hanya saran awal.
   Ulasan rating 1 bisa berisi pujian, dan rating 5 bisa berisi keluhan.
2. **Baca seluruh ulasan sebelum memutuskan.** Jangan hanya melihat kata pertama.
3. **Nilai kecenderungan dominan.** Jika ada pujian dan keluhan, pilih yang paling
   dominan atau paling ditekankan penulis.
4. **Jangan menebak maksud yang tidak tertulis.** Jika teks terlalu ambigu,
   gunakan **netral** dan tulis catatan bila perlu.
5. **Konsisten.** Aturan yang sama harus dipakai untuk semua ulasan.

## 2. Definisi kelas

### Positif

Ulasan menunjukkan kepuasan, pujian, rasa terbantu, atau rekomendasi.

Contoh:

- "Aplikasinya bagus, tiket cepat muncul dan pembayaran lancar."
- "Sangat membantu, sekarang beli tiket tidak perlu antre."
- "Mantap, fiturnya lengkap dan mudah dipakai."

### Negatif

Ulasan menunjukkan keluhan, kekecewaan, kemarahan, kegagalan fungsi, atau
rekomendasi untuk tidak memakai aplikasi.

Contoh:

- "Tidak bisa login sejak update terbaru, OTP tidak pernah masuk."
- "Aplikasi error terus, tiket sudah dibayar tapi tidak muncul."
- "Parah, refund tidak diproses berbulan-bulan."

### Netral

Ulasan **benar-benar tidak mengandung polaritas**: informatif, pertanyaan murni,
menyebut fakta/fitur, atau laporan teknis tanpa penilaian. Tidak ada pujian dan
tidak ada keluhan yang bisa ditunjuk.

Contoh:

- "Aplikasi ini untuk beli tiket kereta KAI."
- "Apakah bisa refund tiket yang sudah dibeli?"
- "Sudah update ke versi 6.20.0."
- "Fitur ini ada di menu Pesan Tiket."

Bukan netral: ulasan yang memuat pujian **dan** keluhan sekaligus. Ulasan seperti
itu tetap punya polaritas, jadi ikuti aturan ulasan campuran di bawah.

## 3. Aturan khusus

### Ulasan campuran

- Netral **hanya** jika tidak ada polaritas sama sekali. Campuran pujian dan
  keluhan bukan alasan otomatis untuk netral.
- Jika salah satu jelas lebih ditekankan (misalnya tiga kalimat keluhan, satu
  kalimat pujian) → ikuti kecenderungan dominan.
- Jika pujian dan keluhan benar-benar seimbang → gunakan polaritas kalimat
  penutup, karena biasanya di situlah kesimpulan penulis.
- Jika setelah itu tetap tidak jelas → pilih **negatif**, karena keluhan umumnya
  menjadi alasan ulasan ditulis. Aturan ini adalah konvensi tertulis, bukan
  tebakan; sebutkan bila ragu pada kolom catatan.

### Sarkasme

Tandai **sarkasme = 1** bila maksud penulis berlawanan dengan kata-kata yang
dipakai. Contoh: "Bagus banget, baru buka sudah error." secara kata-kata positif,
tetapi maksudnya negatif.

Label sentimen mengikuti **maksud sebenarnya**, bukan kata-kata permukaan.
Sarkasme tetap dicatat karena model klasik sering salah menangkapnya.

### Pertanyaan

Pertanyaan murni tanpa keluhan → **netral**. Pertanyaan yang mengandung keluhan
("Kenapa tiket saya hilang? Ini sudah kedua kali!") → **negatif**.

### Ulasan sangat pendek

- "Bagus" → positif.
- "Jelek" → negatif.
- "Biasa aja" → netral.
- Jika hanya berisi nama fitur atau tidak bisa dinilai → netral.

### Ulasan non-Indonesia atau campuran

- Jika teks didominasi bahasa Indonesia → label seperti biasa.
- Jika teks sama sekali bukan Indonesia dan tidak bisa dipahami → **netral**,
  lalu catat sebagai keterbatasan.
- Jangan menerjemahkan dengan mesin lalu menebak; nilai dari teks asli.

### Kata negasi

Perhatikan kata **tidak, bukan, belum, jangan, kurang, tanpa**. Kehadirannya
membalik polaritas:

- "bisa login" → positif.
- "tidak bisa login" → negatif.
- "kurang memuaskan" → negatif.

## 4. Alur kerja dengan alat bantu

1. Jalankan:

   ```powershell
   python scripts\labeling_tool.py
   ```

2. Buka <http://127.0.0.1:8765>.
3. Baca ulasan, lalu tekan **Positif (1)**, **Netral (2)**, atau **Negatif (3)**.
   Label langsung tersimpan ke `data/labeling/labels.csv`.
4. Centang **sarkasme** bila perlu, lalu pilih label.
5. Gunakan **Sebelumnya/Berikutnya** atau tombol panah untuk berpindah.
6. Alat dapat ditutup kapan saja; label yang sudah tersimpan tidak hilang.

Untuk pilot yang benar-benar berbasis teks, jalankan alat dengan `--blind` agar
rating dan saran rating disembunyikan:

```powershell
python scripts\labeling_tool.py --input data\labeling\pilot_300.csv ^
  --output data\labeling\pilot_300_labels.csv --port 8767 --blind
```

**Jangan mengisi `labels.csv` secara massal dari rating.** Itu hanya boleh
dilakukan dengan persetujuan eksplisit sebagai jalur cadangan.

## 5. Uji keandalan (Cohen's kappa)

Uji ini mengukur konsistensi **manusia vs manusia**, bukan rating vs teks.

1. Buat subset 60 ulasan dari pilot:
   ```powershell
   python scripts\prepare_reliability_subset.py
   ```
2. Dua pelabel melabeli subset yang sama secara terpisah, tanpa berdiskusi:
   ```powershell
   python scripts\labeling_tool.py --input data\labeling\pilot_reliability_60.csv --output data\labeling\pilot_reliability_60_labels_1.csv --port 8768 --blind
   python scripts\labeling_tool.py --input data\labeling\pilot_reliability_60.csv --output data\labeling\pilot_reliability_60_labels_2.csv --port 8769 --blind
   ```
3. Berkas `pilot_reliability_60_key.csv` adalah kunci audit dan **tidak boleh**
   diberikan kepada pelabel.
4. Setelah selesai, hitung kappa:
   ```powershell
   python scripts\compute_human_kappa.py
   ```
5. Target kappa **≥ 0,60**. Laporkan angka apa adanya. Jika di bawah target,
   jelaskan kemungkinan penyebabnya (ambigu, sarkasme, ulasan campuran) dan
   pertimbangkan memperjelas panduan ini.

Catatan: label pilot 300 dibuat sebelum aturan netral dipertegas. Karena itu
subset 60 dilabeli ulang dari awal oleh kedua pelabel, bukan dibandingkan dengan
label pilot lama.

## 6. Jalur cadangan label berbasis rating

Hanya boleh dipakai bila:

- pengguna **secara eksplisit** menyetujui, dan
- keterbatasan ini ditulis di laporan dan skripsi.

Aturan cadangan:

- rating 1–2 → negatif
- rating 3 → netral
- rating 4–5 → positif

Bahkan dalam jalur cadangan, tetap ukur kesesuaian rating dengan label manual
pada 300 ulasan dan laporkan hasilnya.

## 7. Etika

- Jangan menyimpan atau menyebarkan identitas penulis ulasan.
- Jangan mengubah teks ulasan saat melabeli.
- Label adalah penilaian Anda; jangan menyalin prediksi model.
- Jika ragu, gunakan netral dan catat alasannya.
