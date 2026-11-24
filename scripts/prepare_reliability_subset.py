"""Menyiapkan subset 60 ulasan untuk uji kappa antar-manusia.

Subset diambil dari pilot 300, distratifikasi berdasarkan label teks yang sudah
ada: 20 netral, 20 positif, 20 negatif (seed 42). Kelas netral dan positif
sengaja diperbanyak agar kappa per kelas stabil; karena itu proporsi subset
bukan proporsi populasi.

Dua berkas dibuat:
- pilot_reliability_60.csv       -> untuk pelabel (rating dikosongkan, tanpa strata)
- pilot_reliability_60_key.csv   -> kunci audit, JANGAN diberikan ke pelabel

Jalankan:
    python scripts\\prepare_reliability_subset.py
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PILOT_PATH = PROJECT_ROOT / "data" / "labeling" / "pilot_300.csv"
LABELS_PATH = PROJECT_ROOT / "data" / "labeling" / "pilot_300_labels.csv"
SAMPLE_PATH = PROJECT_ROOT / "data" / "labeling" / "pilot_reliability_60.csv"
KEY_PATH = PROJECT_ROOT / "data" / "labeling" / "pilot_reliability_60_key.csv"
METADATA_PATH = PROJECT_ROOT / "data" / "labeling" / "pilot_reliability_60_metadata.json"

LABELS = ["netral", "positif", "negatif"]
PER_CLASS = 20
SEED = 42


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Siapkan subset uji kappa antar-manusia.")
    parser.add_argument("--per-class", type=int, default=PER_CLASS, help="Jumlah per kelas (default 20).")
    parser.add_argument("--seed", type=int, default=SEED, help="random_state (default 42).")
    args = parser.parse_args(argv)

    if not PILOT_PATH.exists() or not LABELS_PATH.exists():
        raise SystemExit("Pilot 300 atau labelnya tidak ditemukan.")

    pilot = pd.read_csv(PILOT_PATH, dtype={"id": str}).fillna("")
    labels = pd.read_csv(LABELS_PATH, dtype=str).fillna("")
    labels = labels[["id", "label"]].drop_duplicates("id")
    merged = pilot.merge(labels, on="id", how="inner")
    if len(merged) < len(pilot):
        raise SystemExit("Ada ulasan pilot yang belum berlabel.")

    rng = np.random.default_rng(args.seed)
    picked: list[pd.DataFrame] = []
    composition: dict[str, dict] = {}
    for label in LABELS:
        pool = merged[merged["label"] == label]
        size = min(args.per_class, len(pool))
        if size < args.per_class:
            print(f"Peringatan: kelas {label} hanya tersedia {len(pool)} baris.")
        chosen = pool.iloc[rng.permutation(len(pool))[:size]].copy()
        picked.append(chosen)
        composition[label] = {
            "requested": int(args.per_class),
            "selected": int(size),
            "pool": int(len(pool)),
        }

    subset = pd.concat(picked, ignore_index=True)
    subset = subset.iloc[rng.permutation(len(subset))].reset_index(drop=True)

    sample = pd.DataFrame(
        {
            "id": subset["id"],
            "content": subset["content"],
            "rating": "",
            "suggested_label": "",
        }
    )
    sample.to_csv(SAMPLE_PATH, index=False, encoding="utf-8")

    key = subset[["id", "pilot_id", "stratum", "rating", "label"]].rename(
        columns={"label": "label_pilot"}
    )
    key.to_csv(KEY_PATH, index=False, encoding="utf-8")

    metadata = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "source": "data/labeling/pilot_300.csv + pilot_300_labels.csv",
        "seed": args.seed,
        "sample_size": int(len(sample)),
        "composition": composition,
        "notes": [
            "Rating dan saran rating dikosongkan agar pelabel tidak terpengaruh.",
            "Strata hanya disimpan di berkas kunci, bukan di berkas pelabelan.",
            "Netral dan positif sengaja diperbanyak; proporsi bukan estimasi populasi.",
            "Berkas kunci tidak boleh diberikan kepada pelabel.",
        ],
    }
    METADATA_PATH.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Subset pelabelan disimpan di {SAMPLE_PATH} ({len(sample)} baris)")
    print(f"Kunci audit disimpan di {KEY_PATH}")
    print(f"Metadata disimpan di {METADATA_PATH}")
    print("\nKomposisi label pilot:")
    for label, info in composition.items():
        print(f"  {label:8s}: {info['selected']:3d} / {info['requested']:3d} (pool {info['pool']})")
    print("\nLangkah berikutnya (dua pelabel terpisah):")
    print("  python scripts\\labeling_tool.py --input data\\labeling\\pilot_reliability_60.csv "
          "--output data\\labeling\\pilot_reliability_60_labels_1.csv --port 8768 --blind "
          "--title \"Uji Kappa - Pelabel 1\"")
    print("  python scripts\\labeling_tool.py --input data\\labeling\\pilot_reliability_60.csv "
          "--output data\\labeling\\pilot_reliability_60_labels_2.csv --port 8769 --blind "
          "--title \"Uji Kappa - Pelabel 2\"")
    print("  python scripts\\compute_human_kappa.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
