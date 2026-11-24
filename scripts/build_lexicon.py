"""Membangun kamus normalisasi slang dari Colloquial Indonesian Lexicon.

Sumber publik:
    https://github.com/nasalsabila/kamus-alay
    Salsabila et al., "Colloquial Indonesian Lexicon", IALP 2018.
    https://ieeexplore.ieee.org/abstract/document/8629151

Repositori tersebut tidak menyertakan berkas LICENSE eksplisit. Dataset dipakai
untuk keperluan riset akademik dengan atribusi dan sitasi publikasi di atas.
Tambahan istilah khas aplikasi ditandai pada kolom `source`.

Jalankan:
    python scripts/build_lexicon.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
LEXICON_DIR = PROJECT_ROOT / "data" / "lexicon"
SOURCE_CSV = LEXICON_DIR / "colloquial-indonesian-lexicon.csv"
OUTPUT_CSV = LEXICON_DIR / "slang_id.csv"

# Tambahan istilah khas ulasan aplikasi dan singkatan yang sering muncul.
# Nilai boleh lebih dari satu kata; pemisahnya spasi.
ADDITIONS = {
    # Negasi dan bentuk umum
    "gk": "tidak",
    "gak": "tidak",
    "ga": "tidak",
    "enggak": "tidak",
    "nggak": "tidak",
    "ngga": "tidak",
    "tdk": "tidak",
    "gbs": "tidak bisa",
    "gabisa": "tidak bisa",
    "gda": "tidak ada",
    "gada": "tidak ada",
    "blm": "belum",
    "blum": "belum",
    # Istilah aplikasi
    "apk": "aplikasi",
    "app": "aplikasi",
    "aplikasinya": "aplikasi",
    "hp": "ponsel",
    "kuota": "kuota",
    "otp": "otp",
    "verifikasi": "verifikasi",
    "login": "login",
    "logout": "logout",
    "akun": "akun",
    "refund": "refund",
    "reschedule": "reschedule",
    "pembatalan": "batal",
    "topup": "isi ulang",
    "seat": "kursi",
    "system": "sistem",
    "eror": "error",
    "ngelag": "lag",
    # Intensitas dan penilaian
    "bgt": "banget",
    "bngt": "banget",
    "banged": "banget",
    "mantul": "mantap",
    "kerenn": "keren",
    "parahh": "parah",
    "jelekk": "jelek",
    "bagusss": "bagus",
    "oke": "oke",
    "ok": "oke",
    "sip": "oke",
    "lemot": "lambat",
    "lelet": "lambat",
    # Ejaan umum yang sering salah
    "bnar": "benar",
    "bener": "benar",
    "mesen": "pesan",
    "telfon": "telepon",
    "telpon": "telepon",
    "ngetik": "ketik",
    "gajelas": "tidak jelas",
    "gakjelas": "tidak jelas",
    "gajls": "tidak jelas",
    # Kata ganti dan penghubung
    "yg": "yang",
    "dgn": "dengan",
    "utk": "untuk",
    "krn": "karena",
    "dr": "dari",
    "aja": "saja",
    "aj": "saja",
    "kalo": "kalau",
    "klo": "kalau",
    "gimana": "bagaimana",
    "gmn": "bagaimana",
    "knp": "kenapa",
    "kenapa": "kenapa",
    "udh": "sudah",
    "udah": "sudah",
    "sdh": "sudah",
    "dpt": "dapat",
    "dapet": "dapat",
    "bs": "bisa",
    "bkn": "bukan",
    "jg": "juga",
    "jgn": "jangan",
    "sm": "sama",
    "sama": "sama",
}


def main() -> int:
    if not SOURCE_CSV.exists():
        raise SystemExit(
            f"Berkas sumber tidak ditemukan: {SOURCE_CSV}. "
            "Unduh dari https://github.com/nasalsabila/kamus-alay"
        )

    source = pd.read_csv(SOURCE_CSV)
    if not {"slang", "formal"}.issubset(source.columns):
        raise SystemExit("Kolom 'slang' dan 'formal' tidak ditemukan di berkas sumber.")

    source = source[["slang", "formal"]].copy()
    source["slang"] = source["slang"].fillna("").astype(str).str.strip().str.lower()
    source["formal"] = source["formal"].fillna("").astype(str).str.strip().str.lower()
    source = source[(source["slang"] != "") & (source["formal"] != "")]
    source["source"] = "colloquial-indonesian-lexicon"

    additions = pd.DataFrame(
        [{"slang": k, "formal": v, "source": "tambahan_proyek"} for k, v in ADDITIONS.items()]
    )

    # Tambahan proyek diletakkan setelah kamus publik agar menimpa mapping yang
    # bertentangan (misalnya "gk" -> "tidak", bukan "enggak").
    combined = pd.concat([source, additions], ignore_index=True)
    combined = combined.drop_duplicates(subset="slang", keep="last")
    combined = combined.sort_values("slang").reset_index(drop=True)
    combined.to_csv(OUTPUT_CSV, index=False, encoding="utf-8")

    print(f"Kamus publik : {len(source)} baris")
    print(f"Tambahan     : {len(additions)} baris")
    print(f"Hasil unik   : {len(combined)} baris")
    print(f"Ditulis ke   : {OUTPUT_CSV}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
