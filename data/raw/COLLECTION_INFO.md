# Informasi Pengumpulan Data

| Keterangan | Isi |
| --- | --- |
| Sumber | Google Play Store |
| Aplikasi | Access by KAI |
| Package id | `com.kai.kaiticketing` |
| Pengembang | PT. Kereta Api Indonesia |
| URL | https://play.google.com/store/apps/details?id=com.kai.kaiticketing |
| Tanggal pengumpulan | 2026-11-02 |
| Waktu mulai | 2026-11-02 11:28:20 SE Asia Standard Time |
| Waktu selesai | 2026-11-02 11:30:02 SE Asia Standard Time |
| Metode | `google-play-scraper` (`reviews`, `Sort.NEWEST`, `lang=id`, `country=id`) |
| Target maksimum | 10.000 ulasan |
| Jumlah mentah tersimpan | 10000 |
| Jumlah baru pada eksekusi ini | 10000 |
| Rentang tanggal ulasan | 2025-12-21 18:15:48 s/d 2026-11-01 11:17:59 |
| Kolom disimpan | reviewId, content, score, at, thumbsUpCount, appVersion |

## Catatan

- Nama pengguna, foto profil, dan balasan pengembang **tidak disimpan**.
- Data hanya mencakup ulasan publik berbahasa Indonesia di locale Indonesia.
- Duplikat berdasarkan `reviewId`, ulasan kosong, ulasan kurang dari 3 kata, dan
  ulasan non-Indonesia disaring oleh skrip yang sama; hasilnya di
  `data/interim/gplay_filtered.csv`.
- Ulasan yang bahasanya meragukan (campuran) tidak dibuang diam-diam, melainkan
  disimpan di `data/raw/review_ambiguous_lang.csv` untuk diperiksa manual.
- Package id `com.kai.kaiticketing` diverifikasi lewat `google_play_scraper.app()`;
  dugaan awal PRD `com.kai.appkaiaccess` tidak ditemukan (HTTP 404).
