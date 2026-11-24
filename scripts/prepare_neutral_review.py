"""Menyiapkan halaman review untuk 37 label netral hasil relabeling.

Hanya memuat teks yang sebelumnya ditandai netral. Label awal diisi "netral"
agar dapat dipertahankan atau diubah. Rating tetap disembunyikan.

Output:
    data/labeling/neutral_review.csv
    data/labeling/neutral_review_labels.csv
    data/labeling/neutral_review_metadata.json

Jalankan:
    python scripts\\prepare_neutral_review.py
"""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SAMPLE_PATH = PROJECT_ROOT / "data" / "labeling" / "neutral_relabel.csv"
LABELS_PATH = PROJECT_ROOT / "data" / "labeling" / "neutral_relabel_labels.csv"
REVIEW_PATH = PROJECT_ROOT / "data" / "labeling" / "neutral_review.csv"
REVIEW_LABELS_PATH = PROJECT_ROOT / "data" / "labeling" / "neutral_review_labels.csv"
METADATA_PATH = PROJECT_ROOT / "data" / "labeling" / "neutral_review_metadata.json"


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    for path in (SAMPLE_PATH, LABELS_PATH):
        if not path.exists():
            raise SystemExit(f"Berkas tidak ditemukan: {path}")

    sample = pd.read_csv(SAMPLE_PATH, dtype={"id": str})
    labels = pd.read_csv(LABELS_PATH, dtype={"id": str})
    merged = sample.merge(labels[["id", "label"]], on="id", how="inner")
    review = merged[merged["label"] == "netral"].copy()
    if review.empty:
        raise SystemExit("Tidak ada label netral untuk direview.")

    output = pd.DataFrame(
        {
            "id": review["id"],
            "content": review["content"],
            "rating": "",
            "suggested_label": "",
        }
    )
    output.to_csv(REVIEW_PATH, index=False, encoding="utf-8")

    now = datetime.now().astimezone().isoformat(timespec="seconds")
    initial = pd.DataFrame(
        {
            "id": review["id"],
            "label": "netral",
            "sarkasme": 0,
            "labeled_at": now,
        }
    )
    initial.to_csv(REVIEW_LABELS_PATH, index=False, encoding="utf-8")

    metadata = {
        "generated_at": now,
        "source_sample": "data/labeling/neutral_relabel.csv",
        "source_labels": "data/labeling/neutral_relabel_labels.csv",
        "review_rows": int(len(output)),
        "initial_label": "netral",
        "notes": [
            "Hanya 37 teks yang sebelumnya ditandai netral.",
            "Label awal netral; ubah hanya jika teks memuat polaritas.",
            "Rating dan label lama disembunyikan saat review.",
            "Aturan: netral hanya jika tidak ada polaritas sama sekali.",
            "Campuran pujian+keluhan mengikuti polaritas dominan, lalu kalimat penutup, lalu negatif.",
        ],
    }
    METADATA_PATH.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Review disimpan di {REVIEW_PATH} ({len(output)} baris)")
    print(f"Label awal disimpan di {REVIEW_LABELS_PATH}")
    print(f"Metadata disimpan di {METADATA_PATH}")
    print("\nLangkah berikutnya:")
    print(
        "  python scripts\\labeling_tool.py --input data\\labeling\\neutral_review.csv "
        "--output data\\labeling\\neutral_review_labels.csv --port 8772 --blind "
        "--title \"Review 37 Label Netral\" "
        "--note \"Pilih NETRAL hanya jika tidak ada polaritas sama sekali. Campuran pujian+keluhan atau keluhan ringan bukan netral: ikuti polaritas dominan, lalu kalimat penutup, lalu negatif.\""
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
