"""Menghitung Cohen's kappa antar-dua pelabel manusia.

Dipakai setelah dua orang melabeli subset yang sama:
    python scripts\\compute_human_kappa.py

Output:
    artifacts/metrics/human_kappa_60.json
    artifacts/metrics/human_kappa_60_disagreements.csv

Kappa ini mengukur keandalan label manusia, bukan kesesuaian rating vs teks.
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
SAMPLE_PATH = PROJECT_ROOT / "data" / "labeling" / "pilot_reliability_60.csv"
KEY_PATH = PROJECT_ROOT / "data" / "labeling" / "pilot_reliability_60_key.csv"
FIRST_PATH = PROJECT_ROOT / "data" / "labeling" / "pilot_reliability_60_labels_1.csv"
SECOND_PATH = PROJECT_ROOT / "data" / "labeling" / "pilot_reliability_60_labels_2.csv"
OUTPUT_PATH = PROJECT_ROOT / "artifacts" / "metrics" / "human_kappa_60.json"
DISAGREEMENT_PATH = PROJECT_ROOT / "artifacts" / "metrics" / "human_kappa_60_disagreements.csv"
LABELS = ["positif", "netral", "negatif"]


def relative_path(path: Path) -> str:
    try:
        return str(path.relative_to(PROJECT_ROOT))
    except ValueError:
        return str(path)


def load_labels(path: Path, name: str) -> pd.DataFrame:
    if not path.exists():
        raise SystemExit(f"Berkas label {name} tidak ditemukan: {path}")
    df = pd.read_csv(path, dtype=str).fillna("")
    if "id" not in df.columns or "label" not in df.columns:
        raise SystemExit(f"Kolom 'id' atau 'label' tidak ada di {path}.")
    df = df[["id", "label"]]
    df = df[df["label"].isin(LABELS)]
    return df.drop_duplicates("id", keep="last").rename(columns={"label": name})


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

    parser = argparse.ArgumentParser(description="Hitung kappa antar-dua pelabel.")
    parser.add_argument("--sample", type=Path, default=SAMPLE_PATH)
    parser.add_argument("--key", type=Path, default=KEY_PATH)
    parser.add_argument("--first", type=Path, default=FIRST_PATH, help="Label pelabel 1.")
    parser.add_argument("--second", type=Path, default=SECOND_PATH, help="Label pelabel 2.")
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH)
    parser.add_argument("--disagreements", type=Path, default=DISAGREEMENT_PATH)
    args = parser.parse_args(argv)

    sample = pd.read_csv(args.sample, dtype=str).fillna("")
    key = pd.read_csv(args.key, dtype=str).fillna("")
    first = load_labels(args.first, "label_1")
    second = load_labels(args.second, "label_2")

    merged = (
        sample[["id", "content"]]
        .merge(key[["id", "pilot_id", "stratum", "rating", "label_pilot"]], on="id", how="left")
        .merge(first, on="id", how="inner")
        .merge(second, on="id", how="inner")
    )
    if merged.empty:
        raise SystemExit("Tidak ada id yang cocok antara subset dan kedua berkas label.")
    if len(merged) < len(sample):
        print(f"Peringatan: {len(sample) - len(merged)} ulasan belum dilabeli lengkap.")

    y1 = merged["label_1"].tolist()
    y2 = merged["label_2"].tolist()
    kappa = safe_kappa(y1, y2)
    agreement = float((merged["label_1"] == merged["label_2"]).mean())
    matrix = confusion_matrix(y1, y2, labels=LABELS)

    per_class = {}
    for label in LABELS:
        a = merged["label_1"] == label
        b = merged["label_2"] == label
        both = int((a & b).sum())
        either = int((a | b).sum())
        per_class[label] = {
            "pelabel_1": int(a.sum()),
            "pelabel_2": int(b.sum()),
            "both": both,
            "only_pelabel_1": int((a & ~b).sum()),
            "only_pelabel_2": int((~a & b).sum()),
            "agreement_percent": round(100 * both / either, 2) if either else None,
        }

    per_stratum = {}
    for stratum, group in merged.groupby("stratum"):
        per_stratum[stratum] = {
            "n": int(len(group)),
            "agreement_percent": round(
                float((group["label_1"] == group["label_2"]).mean()) * 100, 2
            ),
            "kappa": safe_kappa(group["label_1"].tolist(), group["label_2"].tolist()),
        }

    disagreements = merged[merged["label_1"] != merged["label_2"]].copy()
    disagreements = disagreements[
        ["pilot_id", "stratum", "rating", "label_pilot", "label_1", "label_2", "content"]
    ]
    disagreements.to_csv(args.disagreements, index=False, encoding="utf-8")

    result = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "sample_file": relative_path(args.sample),
        "key_file": relative_path(args.key),
        "first_file": relative_path(args.first),
        "second_file": relative_path(args.second),
        "compared_reviews": int(len(merged)),
        "unlabeled": int(len(sample) - len(merged)),
        "cohen_kappa_human": kappa,
        "percent_agreement": round(agreement * 100, 2),
        "labels": LABELS,
        "confusion_matrix_rows_label_1_cols_label_2": matrix.tolist(),
        "distribution_label_1": {label: int((merged["label_1"] == label).sum()) for label in LABELS},
        "distribution_label_2": {label: int((merged["label_2"] == label).sum()) for label in LABELS},
        "per_class": per_class,
        "per_stratum": per_stratum,
        "disagreement_examples": int(len(disagreements)),
        "disagreement_file": relative_path(args.disagreements),
        "target_kappa": 0.6,
        "target_met": bool(kappa is not None and kappa >= 0.6),
        "interpretation": (
            "Kappa mengukur keandalan label antar-manusia. Nilai <0,40 lemah; "
            "0,40-0,60 sedang; >0,60 baik. Nilai rendah berarti panduan belum "
            "cukup jelas atau pelabel belum konsisten."
        ),
    }

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Ulasan dibandingkan   : {result['compared_reviews']}")
    print(f"Kesesuaian antar-manusia: {result['percent_agreement']}%")
    print(f"Cohen's kappa         : {kappa}")
    print(f"Target 0,60           : {'TERPENUHI' if result['target_met'] else 'BELUM TERPENUHI'}")
    print("\nConfusion matrix (baris=pelabel 1, kolom=pelabel 2):")
    print(pd.DataFrame(matrix, index=LABELS, columns=LABELS).to_string())
    print("\nPer kelas:")
    for label, info in per_class.items():
        print(
            f"  {label:8s} both={info['both']:2d} "
            f"only1={info['only_pelabel_1']:2d} only2={info['only_pelabel_2']:2d} "
            f"agreement={info['agreement_percent']}%"
        )
    print("\nPer stratum:")
    for stratum, info in per_stratum.items():
        print(
            f"  {stratum:24s} n={info['n']:3d} "
            f"agreement={info['agreement_percent']:5.1f}% kappa={info['kappa']}"
        )
    print(f"\nHasil disimpan di {args.output}")
    print(f"Contoh ketidaksesuaian disimpan di {args.disagreements}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
