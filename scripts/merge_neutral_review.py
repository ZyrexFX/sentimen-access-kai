"""Menggabungkan hasil review 37 label netral ke label 305 teks.

Label awal 305 teks tetap disimpan. Hasil review menggantikan label untuk 37
teks yang direview. Keluaran utama: `neutral_relabel_labels_final.csv`.

Jalankan:
    python scripts\\merge_neutral_review.py
"""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SAMPLE_PATH = PROJECT_ROOT / "data" / "labeling" / "neutral_relabel.csv"
BASE_LABELS_PATH = PROJECT_ROOT / "data" / "labeling" / "neutral_relabel_labels.csv"
REVIEW_PATH = PROJECT_ROOT / "data" / "labeling" / "neutral_review.csv"
REVIEW_LABELS_PATH = PROJECT_ROOT / "data" / "labeling" / "neutral_review_labels.csv"
FINAL_LABELS_PATH = PROJECT_ROOT / "data" / "labeling" / "neutral_relabel_labels_final.csv"
CHANGES_PATH = PROJECT_ROOT / "data" / "labeling" / "neutral_review_changes.csv"
RESULT_PATH = PROJECT_ROOT / "data" / "labeling" / "neutral_review_result.json"

LABELS = ["positif", "netral", "negatif"]


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    for path in (SAMPLE_PATH, BASE_LABELS_PATH, REVIEW_PATH, REVIEW_LABELS_PATH):
        if not path.exists():
            raise SystemExit(f"Berkas tidak ditemukan: {path}")

    sample = pd.read_csv(SAMPLE_PATH, dtype={"id": str})
    base = pd.read_csv(BASE_LABELS_PATH, dtype={"id": str})
    review = pd.read_csv(REVIEW_PATH, dtype={"id": str})
    reviewed = pd.read_csv(REVIEW_LABELS_PATH, dtype={"id": str})

    if set(reviewed["id"]) != set(review["id"]):
        raise SystemExit("ID hasil review tidak cocok dengan daftar review.")
    if not set(reviewed["label"]).issubset(set(LABELS)):
        raise SystemExit("Ada label review yang tidak valid.")

    review_ids = set(review["id"])
    base = base.copy()
    base["label_initial"] = base["label"]

    reviewed_map = dict(zip(reviewed["id"], reviewed["label"]))
    base.loc[base["id"].isin(review_ids), "label"] = base.loc[
        base["id"].isin(review_ids), "id"
    ].map(reviewed_map)

    if base["label"].isna().any():
        raise SystemExit("Ada label yang gagal digabung.")

    content = sample.set_index("id")["content"]
    changes = base[base["id"].isin(review_ids)][["id", "label_initial", "label"]].copy()
    changes = changes.rename(columns={"label_initial": "label_awal", "label": "label_final"})
    changes["changed"] = (changes["label_awal"] != changes["label_final"]).astype(int)
    changes["content"] = changes["id"].map(content)
    changes.to_csv(CHANGES_PATH, index=False, encoding="utf-8")

    base[["id", "label", "sarkasme", "labeled_at"]].to_csv(
        FINAL_LABELS_PATH, index=False, encoding="utf-8"
    )

    old_counts = changes["label_awal"].value_counts().to_dict()
    new_counts = changes["label_final"].value_counts().to_dict()
    transitions = (
        changes.groupby(["label_awal", "label_final"]).size().reset_index(name="count")
    )
    transitions = {
        f"{row.label_awal} -> {row.label_final}": int(row.count)
        for row in transitions.itertuples()
    }
    final_counts = base["label"].value_counts().to_dict()

    result = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "review_rows": int(len(reviewed)),
        "changed_rows": int(changes["changed"].sum()),
        "unchanged_rows": int((changes["changed"] == 0).sum()),
        "review_label_distribution_initial": {
            str(k): int(v) for k, v in old_counts.items()
        },
        "review_label_distribution_final": {
            str(k): int(v) for k, v in new_counts.items()
        },
        "transitions": transitions,
        "final_305_label_distribution": {
            str(k): int(final_counts.get(k, 0)) for k in LABELS
        },
        "notes": [
            "Label awal 305 teks tetap tersimpan di neutral_relabel_labels.csv.",
            "Hasil review menggantikan label 37 teks yang sebelumnya netral.",
            "Kelas netral final hanya berisi teks yang lolos aturan ketat.",
        ],
    }
    RESULT_PATH.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Label final disimpan di {FINAL_LABELS_PATH}")
    print(f"Perubahan review disimpan di {CHANGES_PATH}")
    print(f"Ringkasan disimpan di {RESULT_PATH}")
    print(f"\nReview: {len(reviewed)} teks; berubah {int(changes['changed'].sum())}, tetap {int((changes['changed'] == 0).sum())}")
    print("Transisi label review: " + str(transitions))
    print("Distribusi 305 label final: " + str(result["final_305_label_distribution"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
