"""Menyiapkan sampel relabeling khusus kandidat netral dari split latih.

Sumber hanya split latih (4.965 baris). Test set resmi 1.242 baris tidak
dimuat. Kandidat netral adalah baris berlabel `netral` (rating 3) pada split
latih. Teks dideduplikasi berdasarkan `content_clean`, lalu teks pilot 300
dikeluarkan karena sudah memiliki label berbasis teks.

Rating dan label lama tidak ditampilkan ke pelabel (blind). Kunci audit
disimpan terpisah.

Output:
    data/labeling/neutral_relabel.csv       -> untuk pelabel (rating kosong)
    data/labeling/neutral_relabel_key.csv   -> kunci audit
    data/labeling/neutral_relabel_metadata.json

Jalankan:
    python scripts\\prepare_labeling_neutral.py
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
PILOT_PATH = PROJECT_ROOT / "data" / "labeling" / "pilot_300.csv"
SAMPLE_PATH = PROJECT_ROOT / "data" / "labeling" / "neutral_relabel.csv"
KEY_PATH = PROJECT_ROOT / "data" / "labeling" / "neutral_relabel_key.csv"
METADATA_PATH = PROJECT_ROOT / "data" / "labeling" / "neutral_relabel_metadata.json"

SEED = 42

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


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Siapkan sampel relabeling kandidat netral.")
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

    neutral = train[train["label"] == "netral"].copy()
    if neutral.empty:
        raise SystemExit("Tidak ada kandidat netral pada split latih.")

    unique = neutral.drop_duplicates("norm").copy()

    pilot_norms: set[str] = set()
    if PILOT_PATH.exists():
        pilot = pd.read_csv(PILOT_PATH, dtype=str).fillna("")
        pilot_norms = set(pilot["content_clean"].astype(str).str.strip().str.lower())

    pool = unique[~unique["norm"].isin(pilot_norms)].copy()
    pool = pool.iloc[np.random.default_rng(args.seed).permutation(len(pool))].reset_index(drop=True)

    text = pool["content"].astype(str)
    has_negative = text.str.contains(NEGATIVE_CUE)
    has_positive = text.str.contains(POSITIVE_CUE)
    pool["stratum"] = np.select(
        [
            has_negative & has_positive,
            has_negative & ~has_positive,
            ~has_negative & has_positive,
        ],
        [
            "netral_kandidat_campuran",
            "netral_kandidat_negatif",
            "netral_kandidat_positif",
        ],
        default="netral_kandidat_tanpa_petunjuk",
    )

    output = pd.DataFrame(
        {
            "id": pool["id"],
            "content": pool["content"],
            "rating": "",
            "suggested_label": "",
        }
    )
    output.to_csv(SAMPLE_PATH, index=False, encoding="utf-8")

    key = pool[["id", "rating", "label", "stratum"]].copy()
    key["has_negative_cue"] = has_negative.astype(int).values
    key["has_positive_cue"] = has_positive.astype(int).values
    key.to_csv(KEY_PATH, index=False, encoding="utf-8")

    metadata = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "source": "data/processed/reviews_labeled.csv",
        "split": "train only",
        "test_rows_ignored": int(len(test_ids)),
        "train_rows": int(len(train)),
        "neutral_rows_train": int(len(neutral)),
        "neutral_unique_texts": int(len(unique)),
        "pilot_texts_excluded": int(len(pilot_norms)),
        "neutral_rows_covered_by_pilot": int(neutral["norm"].isin(pilot_norms).sum()),
        "neutral_unique_covered_by_pilot": int(unique["norm"].isin(pilot_norms).sum()),
        "sample_size": int(len(output)),
        "seed": args.seed,
        "stratum_distribution": {
            str(k): int(v) for k, v in pool["stratum"].value_counts().items()
        },
        "notes": [
            "Hanya split latih; test set resmi 1.242 baris tidak dipakai.",
            "Kandidat netral = baris berlabel netral (rating 3) pada split latih.",
            "Satu teks hanya muncul sekali (deduplikasi content_clean).",
            "Teks pilot 300 dikeluarkan karena sudah punya label berbasis teks.",
            "Rating dan label lama dikosongkan di berkas pelabelan; kunci audit terpisah.",
            "Label harus ditentukan dari isi teks, bukan rating.",
        ],
    }
    METADATA_PATH.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Sampel netral disimpan di {SAMPLE_PATH} ({len(output)} baris)")
    print(f"Kunci audit disimpan di {KEY_PATH}")
    print(f"Metadata disimpan di {METADATA_PATH}")
    print(f"Kandidat netral latih: {len(neutral)} baris, {len(unique)} teks unik")
    print(f"Sudah tercakup pilot: {int(neutral['norm'].isin(pilot_norms).sum())} baris")
    print(f"Perlu dilabeli: {len(output)} teks unik")
    print("\nStratum (audit):")
    for name, size in pool["stratum"].value_counts().items():
        print(f"  {name:38s}: {size:4d}")
    print("\nLangkah berikutnya:")
    print(
        "  python scripts\\labeling_tool.py --input data\\labeling\\neutral_relabel.csv "
        "--output data\\labeling\\neutral_relabel_labels.csv --port 8771 --blind "
        "--title \"Relabeling Teks Netral - Kandidat Rating 3\""
    )
    print("  Buka http://127.0.0.1:8771 lalu labeli berdasarkan isi teks.")
    print("  Setelah selesai, beri tahu saya agar label digabung dan model dilatih ulang.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
