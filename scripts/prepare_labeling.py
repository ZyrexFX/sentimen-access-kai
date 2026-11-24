"""Menyiapkan sampel ulasan untuk pelabelan manual.

Input : data/processed/reviews_clean.csv
Output: data/labeling/to_label.csv
        data/labeling/reliability_sample.csv
        artifacts/metrics/phase2_label_sample_stats.json

Saran label diambil dari rating (1-2 negatif, 3 netral, 4-5 positif) dan HANYA
berstatus saran. Pengguna wajib memverifikasi berdasarkan isi teks.

Jalankan:
    python scripts/prepare_labeling.py
    python scripts/prepare_labeling.py --sample-size 2000 --reliability-size 300
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
from sklearn.model_selection import train_test_split

PROJECT_ROOT = Path(__file__).resolve().parents[1]
INPUT_PATH = PROJECT_ROOT / "data" / "processed" / "reviews_clean.csv"
LABELING_DIR = PROJECT_ROOT / "data" / "labeling"
TO_LABEL_PATH = LABELING_DIR / "to_label.csv"
RELIABILITY_PATH = LABELING_DIR / "reliability_sample.csv"
STATS_PATH = PROJECT_ROOT / "artifacts" / "metrics" / "phase2_label_sample_stats.json"


def suggest_label(rating) -> str:
    """Saran label dari rating. Bukan label final."""
    try:
        score = int(rating)
    except (TypeError, ValueError):
        return "netral"
    if score <= 2:
        return "negatif"
    if score == 3:
        return "netral"
    return "positif"


def distribution(series: pd.Series) -> dict:
    counts = series.value_counts()
    total = int(counts.sum())
    return {
        label: {
            "count": int(counts.get(label, 0)),
            "percent": round(float(counts.get(label, 0)) / total * 100, 2) if total else 0.0,
        }
        for label in ["positif", "netral", "negatif"]
    }


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Siapkan sampel pelabelan manual.")
    parser.add_argument("--sample-size", type=int, default=2000, help="Jumlah sampel (default 2000).")
    parser.add_argument("--reliability-size", type=int, default=300, help="Jumlah sampel uji keandalan (default 300).")
    parser.add_argument("--seed", type=int, default=42, help="random_state (default 42).")
    args = parser.parse_args(argv)

    if not INPUT_PATH.exists():
        raise SystemExit(f"Input tidak ditemukan: {INPUT_PATH}. Jalankan scripts/preprocess_reviews.py dulu.")

    df = pd.read_csv(INPUT_PATH, dtype={"reviewId": str})
    # Ulasan yang seluruh katanya hilang setelah pra-pemrosesan tidak bisa dinilai.
    df = df[df["content_clean"].fillna("").astype(str).str.strip() != ""].copy()
    df["suggested_label"] = df["score"].apply(suggest_label)
    df["content"] = df["content"].fillna("").astype(str)
    print(f"Data bersih yang bisa dilabeli: {len(df)} ulasan")

    sample_size = min(args.sample_size, len(df))
    if sample_size < args.sample_size:
        print(f"Data lebih sedikit dari target; memakai seluruh {sample_size} ulasan.")

    sample, _ = train_test_split(
        df,
        train_size=sample_size,
        stratify=df["suggested_label"],
        random_state=args.seed,
    )
    sample = sample.sample(frac=1, random_state=args.seed).reset_index(drop=True)
    sample["id"] = sample["reviewId"]
    to_label = sample[["id", "content", "rating" if "rating" in sample.columns else "score", "suggested_label"]]
    to_label = to_label.rename(columns={"score": "rating"})
    LABELING_DIR.mkdir(parents=True, exist_ok=True)
    to_label.to_csv(TO_LABEL_PATH, index=False, encoding="utf-8")
    print(f"Sampel pelabelan disimpan di {TO_LABEL_PATH} ({len(to_label)} baris)")

    reliability_size = min(args.reliability_size, len(sample))
    reliability, _ = train_test_split(
        sample,
        train_size=reliability_size,
        stratify=sample["suggested_label"],
        random_state=args.seed,
    )
    reliability = reliability.sample(frac=1, random_state=args.seed).reset_index(drop=True)
    reliability_out = pd.DataFrame(
        {
            "id": reliability["reviewId"],
            "content": reliability["content"],
            "rating": reliability["score"],
            "suggested_label": reliability["suggested_label"],
            "label_2": "",
            "sarkasme_2": "",
        }
    )
    reliability_out.to_csv(RELIABILITY_PATH, index=False, encoding="utf-8")
    print(f"Sampel keandalan (300 acak) disimpan di {RELIABILITY_PATH}")

    stats = {
        "generated_at": datetime.now().astimezone().isoformat(),
        "pool_after_cleaning": int(len(df)),
        "sample_size": int(len(to_label)),
        "sample_distribution_suggested": distribution(to_label["suggested_label"]),
        "pool_distribution_suggested": distribution(df["suggested_label"]),
        "reliability_size": int(len(reliability_out)),
        "reliability_distribution_suggested": distribution(reliability_out["suggested_label"]),
        "note": "Distribusi ini berasal dari SARAN rating, bukan label manual final.",
    }
    STATS_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATS_PATH.write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Statistik sampel disimpan di {STATS_PATH}")

    print("\nDistribusi saran label pada sampel:")
    for label, info in stats["sample_distribution_suggested"].items():
        print(f"  {label:8s}: {info['count']:4d} ({info['percent']:.2f}%)")

    print("\nLangkah berikutnya:")
    print("  1. python scripts\\labeling_tool.py")
    print("  2. Buka http://127.0.0.1:8765 dan verifikasi label.")
    print("  3. Minta orang kedua melabeli reliability_sample.csv:")
    print("     python scripts\\labeling_tool.py --input data\\labeling\\reliability_sample.csv "
          "--output data\\labeling\\reliability_labels.csv --port 8766")
    return 0


if __name__ == "__main__":
    sys.exit(main())
