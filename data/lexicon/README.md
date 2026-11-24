# Kamus Slang

| Berkas | Isi |
| --- | --- |
| `colloquial-indonesian-lexicon.csv` | Kamus publik apa adanya (15.006 baris) |
| `slang_id.csv` | Kamus yang dipakai `core/preprocess.py` (hasil penggabungan + tambahan proyek) |

## Sumber dan lisensi

- Sumber: <https://github.com/nasalsabila/kamus-alay>
- Publikasi: Salsabila et al., *Colloquial Indonesian Lexicon*, International
  Conference on Asian Language Processing (IALP) 2018,
  <https://ieeexplore.ieee.org/abstract/document/8629151>
- Repositori **tidak menyertakan berkas LICENSE eksplisit**. Dataset dipakai untuk
  keperluan riset akademik dengan atribusi dan sitasi publikasi di atas.
- Tambahan istilah khas aplikasi (misalnya `gk` → `tidak`, `apk` → `aplikasi`)
  ditandai dengan `source=tambahan_proyek` di `slang_id.csv`.

## Cara membangun ulang

```powershell
python scripts\build_lexicon.py
```
