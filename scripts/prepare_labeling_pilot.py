"""Menyiapkan pilot pelabelan teks 300 ulasan (bukan label rating).

Pilot ini dipakai untuk mengukur seberapa jauh label berbasis rating menyimpang
dari label yang dibaca dari keseluruhan kalimat. Sampel diambil HANYA dari split
latih agar test set resmi tetap tersegel.

Komposisi 300 ulasan:
- 16 teks yang punya lebih dari satu label rating di data latih (kontradiksi).
- 57 negatif biasa + 35 negatif yang memuat kata positif (kontradiktif).
- 57 positif biasa + 35 positif yang memuat kata negatif (kontradiktif).
- 100 ulasan rating 3 (calon netral).

Output:
    data/labeling/pilot_300.csv
    data/labeling/pilot_300_metadata.json

Jalankan:
    python scripts\\prepare_labeling_pilot.py
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = PROJECT_ROOT / "data" / "processed" / "reviews_labeled.csv"
SPLIT_PATH = PROJECT_ROOT / "data" / "splits" / "split_ids.csv"
OUTPUT_PATH = PROJECT_ROOT / "data" / "labeling" / "pilot_300.csv"
METADATA_PATH = PROJECT_ROOT / "data" / "labeling" / "pilot_300_metadata.json"

SEED = 42
TOTAL = 300
CONFLICT_TARGET = 20

NEGATIVE_CUE = re.compile(
    r"\b(?:error|gagal|jelek|parah|kecewa|lambat|bug|susah|ribet|mahal|hang|"
    r"force|logout|ganggu|tidak bisa|gak bisa|ga bisa|tdk bisa|ketahan|payah|buruk)\b",
    re.IGNORECASE,
)
POSITIVE_CUE = re.compile(
    r"\b(?:bagus|mantap|mudah|cepat|puas|senang|membantu|bermanfaat|keren|baik|"
    r"suka|top|oke)\b",
    re.IGNORECASE,
)


def rating_to_label(rating) -> str:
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
    return {str(key): int(value) for key, value in counts.items()}


def pick_unique(
    pool: pd.DataFrame,
    size: int,
    used: set[str],
    rng: np.random.Generator,
    priority_norms: set[str] | None = None,
) -> pd.DataFrame:
    """Ambil baris unik berdasarkan norm, tanpa mengulang teks yang sudah dipakai."""
    if size <= 0 or pool.empty:
        return pool.iloc[0:0].copy()

    candidates = pool[~pool["norm"].isin(used)].copy()
    if candidates.empty:
        return candidates
    candidates = candidates.iloc[rng.permutation(len(candidates))]
    if priority_norms:
        candidates["_priority"] = candidates["norm"].isin(priority_norms)
        candidates = candidates.sort_values("_priority", ascending=False, kind="stable")

    picked: list[pd.Series] = []
    for _, row in candidates.iterrows():
        norm = row["norm"]
        if norm in used:
            continue
        picked.append(row)
        used.add(norm)
        if len(picked) == size:
            break
    return pd.DataFrame(picked)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Siapkan pilot pelabelan teks 300 ulasan.")
    parser.add_argument("--seed", type=int, default=SEED, help="random_state (default 42).")
    parser.add_argument("--total", type=int, default=TOTAL, help="Jumlah sampel (default 300).")
    args = parser.parse_args(argv)

    if not DATA_PATH.exists() or not SPLIT_PATH.exists():
        raise SystemExit("Data berlabel atau split tidak ditemukan.")

    df = pd.read_csv(DATA_PATH, dtype={"id": str})
    split = pd.read_csv(SPLIT_PATH, dtype={"id": str})
    train_ids = set(split.loc[split["split"] == "train", "id"])
    test_ids = set(split.loc[split["split"] == "test", "id"])

    train = df[df["id"].isin(train_ids)].copy()
    if set(train["id"]) & test_ids:
        raise SystemExit("Kebocoran split: baris uji ikut termuat.")
    train = train[train["content_clean"].fillna("").astype(str).str.strip() != ""].copy()
    train["norm"] = train["content_clean"].astype(str).str.strip().str.lower()
    train["label_rating"] = train["rating"].apply(rating_to_label)

    conflict_all = train.groupby("norm")["label"].nunique()
    conflict_norms = set(conflict_all[conflict_all > 1].index)
    conflict_pool = train[train["norm"].isin(conflict_norms)].drop_duplicates("norm").copy()
    conflict_target = min(CONFLICT_TARGET, len(conflict_pool))

    # Anggaran dasar; sisa dialokasikan ke stratum negatif/positif biasa.
    base = {
        "negatif_biasa": 55,
        "negatif_kontradiktif": 35,
        "positif_biasa": 55,
        "positif_kontradiktif": 35,
        "netral": 100,
    }
    remaining = args.total - conflict_target
    extra = remaining - sum(base.values())
    if extra < 0:
        raise SystemExit("Total sampel terlalu kecil untuk komposisi yang diminta.")
    base["negatif_biasa"] += extra // 2
    base["positif_biasa"] += extra - extra // 2

    text = train["content"].astype(str)
    pools = {
        "negatif_biasa": train[(train["rating"] <= 2) & ~text.str.contains(POSITIVE_CUE)],
        "negatif_kontradiktif": train[(train["rating"] <= 2) & text.str.contains(POSITIVE_CUE)],
        "positif_biasa": train[(train["rating"] >= 4) & ~text.str.contains(NEGATIVE_CUE)],
        "positif_kontradiktif": train[(train["rating"] >= 4) & text.str.contains(NEGATIVE_CUE)],
        "netral": train[train["rating"] == 3],
    }

    rng = np.random.default_rng(args.seed)
    used: set[str] = set()
    frames: list[pd.DataFrame] = []
    strata_report: dict[str, dict] = {}

    # 1. Teks dengan label rating yang saling bertentangan.
    conflict_picked = pick_unique(conflict_pool, conflict_target, used, rng)
    if not conflict_picked.empty:
        conflict_picked = conflict_picked.assign(stratum="kontradiksi_label")
        frames.append(conflict_picked)
    strata_report["kontradiksi_label"] = {
        "requested": conflict_target,
        "selected": int(len(conflict_picked)),
        "pool_rows": int(len(conflict_pool)),
        "pool_unique": int(conflict_pool["norm"].nunique()),
    }

    # 2. Stratum utama.
    for key, size in [
        ("negatif_biasa", base["negatif_biasa"]),
        ("negatif_kontradiktif", base["negatif_kontradiktif"]),
        ("positif_biasa", base["positif_biasa"]),
        ("positif_kontradiktif", base["positif_kontradiktif"]),
        ("netral", base["netral"]),
    ]:
        pool = pools[key]
        picked = pick_unique(pool, size, used, rng, priority_norms=conflict_norms)
        if len(picked) < size:
            # Cadangan: ambil dari sisa data latih agar jumlah tetap 300.
            extra_rows = pick_unique(train, size - len(picked), used, rng)
            picked = pd.concat([picked, extra_rows], ignore_index=True)
        if len(picked) < size:
            raise SystemExit(f"Stratum {key} hanya menyediakan {len(picked)} dari {size} baris.")
        picked = picked.assign(stratum=key)
        frames.append(picked)
        strata_report[key] = {
            "requested": int(size),
            "selected": int(len(picked)),
            "pool_rows": int(len(pool)),
            "pool_unique": int(pool["norm"].nunique()),
        }

    sample = pd.concat(frames, ignore_index=True)
    if len(sample) != args.total:
        raise SystemExit(f"Jumlah sampel {len(sample)} tidak sama dengan target {args.total}.")

    sample = sample.iloc[rng.permutation(len(sample))].reset_index(drop=True)
    sample["pilot_id"] = [f"P{i:03d}" for i in range(1, len(sample) + 1)]
    sample["suggested_label"] = sample["rating"].apply(rating_to_label)
    sample["label_text"] = ""
    sample["catatan"] = ""
    sample["yakin"] = ""

    output = sample[
        [
            "pilot_id",
            "id",
            "content",
            "content_clean",
            "rating",
            "suggested_label",
            "label_rating",
            "stratum",
            "label_text",
            "catatan",
            "yakin",
        ]
    ].copy()
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    output.to_csv(OUTPUT_PATH, index=False, encoding="utf-8")

    metadata = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "seed": args.seed,
        "source": "data/processed/reviews_labeled.csv",
        "split": "train only",
        "test_rows_ignored": int(len(test_ids)),
        "train_rows": int(len(train)),
        "train_unique_norms": int(train["norm"].nunique()),
        "conflict_norms_train": int(len(conflict_norms)),
        "sample_size": int(len(output)),
        "strata": strata_report,
        "rating_distribution": distribution(output["rating"]),
        "suggested_distribution": distribution(output["suggested_label"]),
        "cue_patterns": {
            "negative": NEGATIVE_CUE.pattern,
            "positive": POSITIVE_CUE.pattern,
        },
        "notes": [
            "Sampel hanya dari split latih; test set resmi tidak dipakai.",
            "Satu teks hanya muncul sekali (deduplikasi berdasarkan content_clean).",
            "Rating hanya dipakai untuk audit; mode --blind menyembunyikannya saat pelabelan.",
            "Teks kontradiktif dan teks dengan label rating ganda diprioritaskan.",
        ],
    }
    METADATA_PATH.write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print(f"Sampel pilot disimpan di {OUTPUT_PATH} ({len(output)} baris)")
    print(f"Metadata disimpan di {METADATA_PATH}")
    print("\nKomposisi:")
    for name, info in strata_report.items():
        print(f"  {name:24s}: {info['selected']:3d} / {info['requested']:3d}")
    print("\nDistribusi rating:", metadata["rating_distribution"])
    print("\nLangkah berikutnya:")
    print("  python scripts\\labeling_tool.py --input data\\labeling\\pilot_300.csv "
          "--output data\\labeling\\pilot_300_labels.csv --port 8767 --blind "
          "--title \"Pilot Pelabelan Teks 300 Ulasan\"")
    print("  Buka http://127.0.0.1:8767 lalu labeli berdasarkan isi teks.")
    print("  Setelah selesai: python scripts\\compute_pilot_agreement.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
