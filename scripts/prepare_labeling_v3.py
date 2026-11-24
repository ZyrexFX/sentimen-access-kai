"""Menyiapkan sampel relabeling v3: 2.000 ulasan unik berbasis teks.

Sumber hanya split latih lama (4.965 baris) agar test set resmi 1.242 baris
tetap tersegel. Teks dideduplikasi berdasarkan content_clean yang dinormalisasi,
lalu 300 teks pilot dikeluarkan agar label diagnostik tidak bercampur.

Sampling proporsional terhadap distribusi rating pada teks unik. Rating hanya
dipakai untuk alokasi sampel dan audit; saat pelabelan rating disembunyikan.

Output:
    data/labeling/v3_2000.csv       -> untuk pelabel (rating dikosongkan)
    data/labeling/v3_2000_key.csv   -> kunci audit, jangan diberikan ke pelabel
    data/labeling/v3_2000_metadata.json

Jalankan:
    python scripts\\prepare_labeling_v3.py
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = PROJECT_ROOT / "data" / "processed" / "reviews_labeled.csv"
SPLIT_PATH = PROJECT_ROOT / "data" / "splits" / "split_ids.csv"
PILOT_PATH = PROJECT_ROOT / "data" / "labeling" / "pilot_300.csv"
SAMPLE_PATH = PROJECT_ROOT / "data" / "labeling" / "v3_2000.csv"
KEY_PATH = PROJECT_ROOT / "data" / "labeling" / "v3_2000_key.csv"
METADATA_PATH = PROJECT_ROOT / "data" / "labeling" / "v3_2000_metadata.json"

SEED = 42
TOTAL = 2000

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


def allocate(counts: pd.Series, total: int) -> dict[int, int]:
    """Alokasi proporsional dengan metode sisa terbesar."""
    counts = counts.sort_index()
    raw = counts / counts.sum() * total
    base = {int(k): int(math.floor(v)) for k, v in raw.items()}
    remainder = total - sum(base.values())
    fractions = sorted(
        ((int(k), raw[k] - base[int(k)]) for k in counts.index),
        key=lambda item: (-item[1], item[0]),
    )
    capacities = {int(k): int(counts[k]) for k in counts.index}
    index = 0
    while remainder > 0:
        key = fractions[index % len(fractions)][0]
        if base[key] < capacities[key]:
            base[key] += 1
            remainder -= 1
        index += 1
        if index > len(fractions) * (total + 1):
            raise SystemExit("Gagal mengalokasikan sampel; kapasitas tidak cukup.")
    return base


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Siapkan sampel relabeling v3 2.000 ulasan.")
    parser.add_argument("--total", type=int, default=TOTAL, help="Jumlah sampel (default 2000).")
    parser.add_argument("--seed", type=int, default=SEED, help="random_state (default 42).")
    args = parser.parse_args(argv)

    for path in (DATA_PATH, SPLIT_PATH):
        if not path.exists():
            raise SystemExit(f"Berkas tidak ditemukan: {path}")

    df = pd.read_csv(DATA_PATH, dtype={"id": str})
    split = pd.read_csv(SPLIT_PATH, dtype={"id": str})
    train_ids = set(split.loc[split["split"] == "train", "id"])
    test_ids = set(split.loc[split["split"] == "test", "id"])

    train = df[df["id"].isin(train_ids)].copy()
    if set(train["id"]) & test_ids:
        raise SystemExit("Kebocoran split: baris uji ikut termuat.")
    train = train[train["content_clean"].fillna("").astype(str).str.strip() != ""].copy()
    train["norm"] = train["content_clean"].astype(str).str.strip().str.lower()
    unique = train.drop_duplicates("norm").copy()
    unique["rating_label"] = unique["rating"].apply(rating_to_label)

    pilot_norms: set[str] = set()
    if PILOT_PATH.exists():
        pilot = pd.read_csv(PILOT_PATH, dtype=str).fillna("")
        pilot_norms = set(pilot["content_clean"].astype(str).str.strip().str.lower())
    pool = unique[~unique["norm"].isin(pilot_norms)].copy()

    if len(pool) < args.total:
        raise SystemExit(f"Pool hanya {len(pool)} teks unik; tidak cukup untuk {args.total}.")

    counts = pool["rating"].value_counts().sort_index()
    allocation = allocate(counts, args.total)
    if sum(allocation.values()) != args.total:
        raise SystemExit("Alokasi tidak sama dengan total sampel.")

    rng = np.random.default_rng(args.seed)
    frames: list[pd.DataFrame] = []
    for rating, size in allocation.items():
        candidates = pool[pool["rating"] == rating]
        if size > len(candidates):
            raise SystemExit(f"Rating {rating}: butuh {size}, tersedia {len(candidates)}.")
        chosen = candidates.iloc[rng.permutation(len(candidates))[:size]].copy()
        frames.append(chosen)

    sample = pd.concat(frames, ignore_index=True)
    sample = sample.iloc[rng.permutation(len(sample))].reset_index(drop=True)

    conflict_all = pool.groupby("norm")["rating_label"].nunique()
    conflict_norms = set(conflict_all[conflict_all > 1].index)
    text = sample["content"].astype(str)
    stratum = np.select(
        [
            sample["norm"].isin(conflict_norms),
            (sample["rating"] <= 2) & ~text.str.contains(POSITIVE_CUE),
            (sample["rating"] <= 2) & text.str.contains(POSITIVE_CUE),
            (sample["rating"] >= 4) & ~text.str.contains(NEGATIVE_CUE),
            (sample["rating"] >= 4) & text.str.contains(NEGATIVE_CUE),
        ],
        [
            "kontradiksi_label",
            "negatif_biasa",
            "negatif_kontradiktif",
            "positif_biasa",
            "positif_kontradiktif",
        ],
        default="netral",
    )
    sample["stratum"] = stratum

    output = pd.DataFrame(
        {
            "id": sample["id"],
            "content": sample["content"],
            "rating": "",
            "suggested_label": "",
        }
    )
    output.to_csv(SAMPLE_PATH, index=False, encoding="utf-8")

    key = sample[["id", "rating", "rating_label", "stratum"]].copy()
    key.to_csv(KEY_PATH, index=False, encoding="utf-8")

    metadata = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "source": "data/processed/reviews_labeled.csv",
        "split": "train only",
        "test_rows_ignored": int(len(test_ids)),
        "train_rows": int(len(train)),
        "train_unique_texts": int(len(unique)),
        "pilot_texts_excluded": int(len(pilot_norms)),
        "pool_unique_after_exclusion": int(len(pool)),
        "sample_size": int(len(output)),
        "seed": args.seed,
        "allocation_by_rating": {str(k): int(v) for k, v in allocation.items()},
        "rating_distribution_pool": {str(k): int(v) for k, v in counts.items()},
        "stratum_distribution": {
            str(k): int(v) for k, v in sample["stratum"].value_counts().items()
        },
        "notes": [
            "Hanya split latih lama; test set resmi 1.242 baris tidak dipakai.",
            "Satu teks hanya muncul sekali (deduplikasi content_clean).",
            "Teks pilot 300 dikeluarkan agar label diagnostik tidak bercampur.",
            "Rating dikosongkan di berkas pelabelan; kunci audit terpisah.",
            "Alokasi proporsional terhadap distribusi rating teks unik.",
        ],
    }
    METADATA_PATH.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Sampel v3 disimpan di {SAMPLE_PATH} ({len(output)} baris)")
    print(f"Kunci audit disimpan di {KEY_PATH}")
    print(f"Metadata disimpan di {METADATA_PATH}")
    print("\nAlokasi per rating:")
    for rating, size in allocation.items():
        print(f"  rating {rating}: {size:4d} (pool unik {counts[rating]})")
    print("\nStratum (untuk audit):")
    for name, size in sample["stratum"].value_counts().items():
        print(f"  {name:24s}: {size:4d}")
    print("\nLangkah berikutnya:")
    print("  python scripts\\labeling_tool.py --input data\\labeling\\v3_2000.csv "
          "--output data\\labeling\\v3_2000_labels.csv --port 8770 --blind "
          "--title \"Relabeling Teks v3 - 2.000 Ulasan\"")
    print("  Buka http://127.0.0.1:8770 lalu labeli berdasarkan isi teks.")
    print("  Setelah selesai, beri tahu saya agar statistik label v3 dihitung.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
