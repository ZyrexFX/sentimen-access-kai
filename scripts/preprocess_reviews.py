"""Menjalankan pra-pemrosesan pada data interim dan menyimpan hasilnya.

Input : data/interim/gplay_filtered.csv
Output: data/processed/reviews_clean.csv
        data/processed/preprocess_cache.json
        artifacts/metrics/phase2_preprocess_stats.json

Jalankan:
    python scripts/preprocess_reviews.py
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

import pandas as pd

# Tambahkan akar proyek ke sys.path agar `core` bisa diimpor saat skrip
# dijalankan langsung (python scripts/preprocess_reviews.py).
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.preprocess import NEGATION_WORDS, preprocess_dataframe

INPUT_PATH = PROJECT_ROOT / "data" / "interim" / "gplay_filtered.csv"
OUTPUT_PATH = PROJECT_ROOT / "data" / "processed" / "reviews_clean.csv"
STATS_PATH = PROJECT_ROOT / "artifacts" / "metrics" / "phase2_preprocess_stats.json"
SAMPLE_PATH = PROJECT_ROOT / "artifacts" / "metrics" / "phase2_preprocess_samples.csv"


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    if not INPUT_PATH.exists():
        raise SystemExit(f"Input tidak ditemukan: {INPUT_PATH}. Jalankan Fase 1 dulu.")

    df = pd.read_csv(INPUT_PATH, dtype={"reviewId": str})
    print(f"Membaca {len(df)} ulasan dari {INPUT_PATH}")

    cleaned = preprocess_dataframe(df, text_column="content")
    cleaned = cleaned[
        [
            "reviewId",
            "content",
            "content_clean",
            "tokens",
            "score",
            "at",
            "thumbsUpCount",
            "appVersion",
        ]
    ]

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    cleaned.to_csv(OUTPUT_PATH, index=False, encoding="utf-8")
    print(f"Hasil disimpan di {OUTPUT_PATH}")

    # Simpan 10 contoh sebelum/sesudah untuk laporan fase.
    samples = cleaned[["reviewId", "content", "content_clean"]].head(10).copy()
    SAMPLE_PATH.parent.mkdir(parents=True, exist_ok=True)
    samples.to_csv(SAMPLE_PATH, index=False, encoding="utf-8")

    raw_words = df["content"].astype(str).str.split().str.len()
    clean_words = cleaned["content_clean"].astype(str).str.split().str.len()
    vocabulary = Counter()
    negation_count = 0
    for text in cleaned["content_clean"].astype(str):
        for token in text.split():
            vocabulary[token] += 1
            if token.startswith(tuple(f"{word}_" for word in NEGATION_WORDS)):
                negation_count += 1

    stats = {
        "generated_at": datetime.now().astimezone().isoformat(),
        "input_rows": int(len(df)),
        "output_rows": int(len(cleaned)),
        "raw_word_mean": round(float(raw_words.mean()), 2),
        "clean_token_mean": round(float(clean_words.mean()), 2),
        "empty_after_cleaning": int((cleaned["content_clean"].astype(str).str.strip() == "").sum()),
        "vocabulary_size": len(vocabulary),
        "negation_token_count": negation_count,
        "top_20_tokens": vocabulary.most_common(20),
        "lexicon_source": "https://github.com/nasalsabila/kamus-alay",
        "negation_words": sorted(NEGATION_WORDS),
    }
    STATS_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATS_PATH.write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Statistik disimpan di {STATS_PATH}")

    print("\nContoh sebelum dan sesudah (10 baris):")
    for i, row in samples.iterrows():
        print(f"{i + 1}. ASLI  : {row['content']}")
        print(f"   BERSIH: {row['content_clean']}")

    print("\nRingkasan:")
    print(f"  Baris                 : {len(cleaned)}")
    print(f"  Rata-rata kata asli   : {stats['raw_word_mean']}")
    print(f"  Rata-rata token bersih: {stats['clean_token_mean']}")
    print(f"  Kosong setelah bersih : {stats['empty_after_cleaning']}")
    print(f"  Ukuran kosakata       : {stats['vocabulary_size']}")
    print(f"  Token negasi gabungan : {stats['negation_token_count']}")
    print(f"  10 token terbanyak    : {vocabulary.most_common(10)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
