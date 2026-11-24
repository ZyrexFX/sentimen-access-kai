"""Menghitung kesesuaian label teks pilot dengan label rating.

Dipakai setelah pengguna menyelesaikan pilot 300 ulasan:
    python scripts\\compute_pilot_agreement.py

Output:
    artifacts/metrics/pilot_label_agreement.json
    artifacts/metrics/pilot_label_disagreements.csv

Jika ada labeler kedua:
    python scripts\\compute_pilot_agreement.py --second data\\labeling\\pilot_300_labels_2.csv
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
from sklearn.metrics import cohen_kappa_score, confusion_matrix

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SAMPLE_PATH = PROJECT_ROOT / "data" / "labeling" / "pilot_300.csv"
LABELS_PATH = PROJECT_ROOT / "data" / "labeling" / "pilot_300_labels.csv"
OUTPUT_PATH = PROJECT_ROOT / "artifacts" / "metrics" / "pilot_label_agreement.json"
DISAGREEMENT_PATH = PROJECT_ROOT / "artifacts" / "metrics" / "pilot_label_disagreements.csv"
LABELS = ["positif", "netral", "negatif"]


def relative_path(path: Path) -> str:
    try:
        return str(path.relative_to(PROJECT_ROOT))
    except ValueError:
        return str(path)


def load_labels(path: Path, column: str = "label") -> pd.DataFrame:
    if not path.exists():
        raise SystemExit(f"Berkas label tidak ditemukan: {path}")
    df = pd.read_csv(path, dtype=str).fillna("")
    if "id" not in df.columns or column not in df.columns:
        raise SystemExit(f"Kolom 'id' atau '{column}' tidak ada di {path}.")
    df = df[["id", column]].rename(columns={column: "label"})
    df = df[df["label"].isin(LABELS)]
    return df.drop_duplicates(subset="id", keep="last")


def safe_kappa(y1: list[str], y2: list[str]) -> float | None:
    if len(y1) < 2 or len(set(y1)) < 2 or len(set(y2)) < 2:
        return None
    value = float(cohen_kappa_score(y1, y2, labels=LABELS))
    if math.isnan(value):
        return None
    return round(value, 4)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Hitung kesesuaian label teks pilot vs rating.")
    parser.add_argument("--sample", type=Path, default=SAMPLE_PATH, help="CSV pilot 300.")
    parser.add_argument("--labels", type=Path, default=LABELS_PATH, help="CSV hasil pelabelan.")
    parser.add_argument(
        "--second",
        type=Path,
        default=None,
        help="Opsional: CSV labeler kedua untuk Cohen's kappa antar-manusia.",
    )
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH, help="JSON hasil.")
    parser.add_argument(
        "--disagreements",
        type=Path,
        default=DISAGREEMENT_PATH,
        help="CSV contoh ketidaksesuaian.",
    )
    args = parser.parse_args(argv)

    sample = pd.read_csv(args.sample, dtype=str).fillna("")
    for column in ("id", "content", "rating", "suggested_label", "stratum"):
        if column not in sample.columns:
            raise SystemExit(f"Kolom '{column}' tidak ada di {args.sample}.")

    labels = load_labels(args.labels)
    merged = sample.merge(labels, on="id", how="inner")
    if merged.empty:
        raise SystemExit("Tidak ada id yang cocok antara sampel dan hasil pelabelan.")
    merged = merged[merged["suggested_label"].isin(LABELS)].copy()

    y_rating = merged["suggested_label"].tolist()
    y_text = merged["label"].tolist()
    kappa = safe_kappa(y_rating, y_text)
    agreement = float((merged["suggested_label"] == merged["label"]).mean())
    matrix = confusion_matrix(y_rating, y_text, labels=LABELS)

    per_stratum = {}
    for stratum, group in merged.groupby("stratum"):
        per_stratum[stratum] = {
            "n": int(len(group)),
            "agreement_percent": round(
                float((group["suggested_label"] == group["label"]).mean()) * 100, 2
            ),
            "kappa": safe_kappa(
                group["suggested_label"].tolist(), group["label"].tolist()
            ),
        }

    disagreements = merged[merged["suggested_label"] != merged["label"]].copy()
    disagreements = disagreements[
        ["pilot_id", "stratum", "rating", "suggested_label", "label", "content"]
    ].rename(columns={"suggested_label": "label_rating", "label": "label_text"})
    disagreements.to_csv(args.disagreements, index=False, encoding="utf-8")

    result = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "sample_file": relative_path(args.sample),
        "labels_file": relative_path(args.labels),
        "compared_reviews": int(len(merged)),
        "unlabeled_in_sample": int(len(sample) - len(merged)),
        "cohen_kappa_rating_vs_text": kappa,
        "percent_agreement": round(agreement * 100, 2),
        "labels": LABELS,
        "confusion_matrix_rows_rating_cols_text": matrix.tolist(),
        "rating_label_distribution": {
            label: int((merged["suggested_label"] == label).sum()) for label in LABELS
        },
        "text_label_distribution": {
            label: int((merged["label"] == label).sum()) for label in LABELS
        },
        "per_stratum": per_stratum,
        "disagreement_examples": int(len(disagreements)),
        "disagreement_file": relative_path(args.disagreements),
        "target_kappa": 0.6,
        "target_met": bool(kappa is not None and kappa >= 0.6),
        "interpretation": (
            "Kappa mengukur kesesuaian label rating dengan label teks. Nilai rendah "
            "berarti rating bukan pengganti yang baik untuk label sentimen teks."
        ),
    }

    if args.second:
        second = load_labels(args.second)
        paired = labels.merge(second, on="id", suffixes=("_1", "_2"))
        result["human_reliability"] = {
            "second_file": relative_path(args.second),
            "compared_reviews": int(len(paired)),
            "cohen_kappa_text_vs_text": safe_kappa(
                paired["label_1"].tolist(), paired["label_2"].tolist()
            ),
            "percent_agreement": round(
                float((paired["label_1"] == paired["label_2"]).mean()) * 100, 2
            )
            if len(paired)
            else None,
        }

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print(f"Ulasan dibandingkan      : {result['compared_reviews']}")
    print(f"Kesesuaian rating vs teks: {result['percent_agreement']}%")
    print(f"Cohen's kappa            : {kappa}")
    print(f"Target 0,60              : {'TERPENUHI' if result['target_met'] else 'BELUM TERPENUHI'}")
    print("Confusion matrix (baris=rating, kolom=teks):")
    print(pd.DataFrame(matrix, index=LABELS, columns=LABELS).to_string())
    print("\nPer stratum:")
    for stratum, info in per_stratum.items():
        print(
            f"  {stratum:24s} n={info['n']:3d} "
            f"agreement={info['agreement_percent']:5.1f}% kappa={info['kappa']}"
        )
    if args.second:
        print("\nKeandalan antar-manusia:", result["human_reliability"])
    print(f"\nHasil disimpan di {args.output}")
    print(f"Contoh ketidaksesuaian disimpan di {args.disagreements}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
