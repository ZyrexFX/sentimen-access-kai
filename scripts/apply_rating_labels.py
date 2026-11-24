"""Menerapkan label berbasis rating sebagai jalur cadangan (dengan persetujuan).

PRD Fase 2 mengizinkan label berbasis rating dipakai sepenuhnya HANYA jika
pengguna menyetujui secara eksplisit. Skrip ini menandai sumber label sebagai
`rating_fallback` agar tidak tertukar dengan label manual.

Aturan:
    rating 1-2 -> negatif
    rating 3   -> netral
    rating 4-5 -> positif

Jalankan:
    python scripts/apply_rating_labels.py --consent
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
INPUT_PATH = PROJECT_ROOT / "data" / "processed" / "reviews_clean.csv"
LABELS_PATH = PROJECT_ROOT / "data" / "labeling" / "labels.csv"
LABELED_DATA_PATH = PROJECT_ROOT / "data" / "processed" / "reviews_labeled.csv"
STATS_PATH = PROJECT_ROOT / "artifacts" / "metrics" / "phase2_rating_label_stats.json"
LABELS = ["positif", "netral", "negatif"]


def rating_to_label(rating) -> str:
    """Peta rating ke label sentimen."""
    score = int(rating)
    if score <= 2:
        return "negatif"
    if score == 3:
        return "netral"
    return "positif"


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Buat label dari rating (jalur cadangan).")
    parser.add_argument(
        "--consent",
        action="store_true",
        help="Wajib: menandakan pengguna menyetujui pemakaian label berbasis rating.",
    )
    args = parser.parse_args(argv)
    if not args.consent:
        raise SystemExit(
            "Jalur cadangan label rating memerlukan persetujuan eksplisit. "
            "Jalankan ulang dengan --consent setelah pengguna menyetujui."
        )

    if not INPUT_PATH.exists():
        raise SystemExit(f"Input tidak ditemukan: {INPUT_PATH}. Jalankan pra-pemrosesan dulu.")

    df = pd.read_csv(INPUT_PATH, dtype={"reviewId": str})
    df = df[df["content_clean"].fillna("").astype(str).str.strip() != ""].copy()
    df["rating"] = df["score"].astype(int)
    df["label"] = df["rating"].apply(rating_to_label)
    df["label_source"] = "rating_fallback"

    now = datetime.now().astimezone().isoformat(timespec="seconds")
    labels = pd.DataFrame(
        {
            "id": df["reviewId"],
            "label": df["label"],
            "sarkasme": 0,
            "labeled_at": now,
            "label_source": "rating_fallback",
            "rating": df["rating"],
        }
    )
    LABELS_PATH.parent.mkdir(parents=True, exist_ok=True)
    labels.to_csv(LABELS_PATH, index=False, encoding="utf-8")
    print(f"labels.csv (rating) disimpan di {LABELS_PATH} ({len(labels)} baris)")

    labeled = pd.DataFrame(
        {
            "id": df["reviewId"],
            "content": df["content"],
            "content_clean": df["content_clean"],
            "tokens": df["tokens"],
            "rating": df["rating"],
            "label": df["label"],
            "label_source": "rating_fallback",
            "at": df["at"],
            "appVersion": df["appVersion"],
            "thumbsUpCount": df["thumbsUpCount"],
        }
    )
    labeled.to_csv(LABELED_DATA_PATH, index=False, encoding="utf-8")
    print(f"Data berlabel disimpan di {LABELED_DATA_PATH} ({len(labeled)} baris)")

    counts = labeled["label"].value_counts()
    total = len(labeled)
    distribution = {
        label: {
            "count": int(counts.get(label, 0)),
            "percent": round(float(counts.get(label, 0)) / total * 100, 2),
        }
        for label in LABELS
    }
    stats = {
        "generated_at": now,
        "consent": True,
        "consent_note": "Pengguna menyetujui pemakaian label berbasis rating secara eksplisit.",
        "label_source": "rating_fallback",
        "mapping": {"1-2": "negatif", "3": "netral", "4-5": "positif"},
        "total_labeled": total,
        "distribution": distribution,
        "imbalance_ratio_max_min": round(
            max(item["count"] for item in distribution.values())
            / max(1, min(item["count"] for item in distribution.values())),
            2,
        ),
        "limitations": [
            "Label berasal dari rating, bukan verifikasi isi teks.",
            "Kesesuaian rating dengan label manual (Cohen's kappa) tidak dapat diukur karena pelabelan manual tidak dilakukan.",
            "Ulasan sarkastik dan ulasan campuran berpotensi salah label.",
            "Hasil model mencerminkan kualitas label rating, bukan kualitas sentimen sebenarnya.",
        ],
    }
    STATS_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATS_PATH.write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Statistik disimpan di {STATS_PATH}")

    print("\nDistribusi label berbasis rating:")
    for label, info in distribution.items():
        print(f"  {label:8s}: {info['count']:4d} ({info['percent']:.2f}%)")
    print(f"  Rasio ketidakseimbangan: {stats['imbalance_ratio_max_min']} : 1")
    print("\nCatatan: label ini BUKAN label manual. Tulis sebagai keterbatasan penelitian.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
