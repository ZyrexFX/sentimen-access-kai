"""Menghitung Cohen's kappa antara label pengguna dan labeler kedua.

Dipakai setelah:
1. Pengguna menyelesaikan data/labeling/labels.csv.
2. Orang kedua menyelesaikan data/labeling/reliability_labels.csv.

Jalankan:
    python scripts/compute_kappa.py
    python scripts/compute_kappa.py --labels data/labeling/labels.csv ^
        --second data/labeling/reliability_labels.csv
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
from sklearn.metrics import cohen_kappa_score, confusion_matrix

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_LABELS = PROJECT_ROOT / "data" / "labeling" / "labels.csv"
DEFAULT_SECOND = PROJECT_ROOT / "data" / "labeling" / "reliability_labels.csv"
DEFAULT_OUTPUT = PROJECT_ROOT / "artifacts" / "metrics" / "phase2_kappa.json"
LABELS = ["positif", "netral", "negatif"]


def load_labels(path: Path, column: str) -> pd.DataFrame:
    if not path.exists():
        raise SystemExit(
            f"Berkas label tidak ditemukan: {path}\n"
            "Selesaikan pelabelan lewat scripts/labeling_tool.py terlebih dahulu."
        )
    df = pd.read_csv(path, dtype=str).fillna("")
    if "id" not in df.columns or column not in df.columns:
        raise SystemExit(f"Kolom 'id' atau '{column}' tidak ada di {path}.")
    df = df[["id", column]].rename(columns={column: "label"})
    df = df[df["label"].isin(LABELS)]
    return df.drop_duplicates(subset="id", keep="last")


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Hitung Cohen's kappa untuk uji keandalan label.")
    parser.add_argument("--labels", type=Path, default=DEFAULT_LABELS, help="Label pengguna utama.")
    parser.add_argument("--second", type=Path, default=DEFAULT_SECOND, help="Label orang kedua.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Lokasi JSON hasil.")
    return run(args=parser.parse_args(argv))


def run(args: argparse.Namespace) -> int:
    primary = load_labels(args.labels, "label")
    second = load_labels(args.second, "label")

    merged = primary.merge(second, on="id", suffixes=("_1", "_2"))
    if len(merged) < 2:
        raise SystemExit(
            f"Hanya {len(merged)} ulasan yang punya dua label. Minimal 2 untuk menghitung kappa."
        )

    y1 = merged["label_1"].tolist()
    y2 = merged["label_2"].tolist()
    kappa = float(cohen_kappa_score(y1, y2, labels=LABELS))
    agreement = float((merged["label_1"] == merged["label_2"]).mean())
    matrix = confusion_matrix(y1, y2, labels=LABELS)

    result = {
        "generated_at": datetime.now().astimezone().isoformat(),
        "compared_reviews": int(len(merged)),
        "cohen_kappa": round(kappa, 4),
        "percent_agreement": round(agreement * 100, 2),
        "labels": LABELS,
        "confusion_matrix_rows_true_cols_second": matrix.tolist(),
        "primary_distribution": {label: int((merged["label_1"] == label).sum()) for label in LABELS},
        "second_distribution": {label: int((merged["label_2"] == label).sum()) for label in LABELS},
        "target_kappa": 0.6,
        "target_met": bool(kappa >= 0.6),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Ulasan dibandingkan : {result['compared_reviews']}")
    print(f"Cohen's kappa       : {result['cohen_kappa']}")
    print(f"Kesesuaian          : {result['percent_agreement']}%")
    print(f"Target 0,60         : {'TERPENUHI' if result['target_met'] else 'BELUM TERPENUHI'}")
    print("Confusion matrix (baris=label utama, kolom=labeler kedua):")
    print(pd.DataFrame(matrix, index=LABELS, columns=LABELS).to_string())
    print(f"Hasil disimpan di {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
