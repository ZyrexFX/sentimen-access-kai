"""Diagnostik: performa pipeline v1 pada 300 label teks pilot.

Tujuan
------
Mengukur seberapa baik model yang dilatih dengan label rating ketika diuji pada
label yang dibaca dari isi kalimat. Ini BUKAN model produksi dan BUKAN
pengganti test set resmi.

Protokol
--------
- Latih ulang pipeline v1 (TF-IDF kata 1-2 gram, LinearSVC C=0,1 balanced,
  kalibrasi sigmoid) pada split latih lama.
- Keluarkan seluruh 300 teks pilot dari data latih agar tidak ada kebocoran.
- Uji pada 300 teks pilot dengan label teks pengguna.
- Test set resmi 1.242 baris tidak dimuat.

Jalankan:
    python ml\\diagnose_v1_on_text_pilot.py
"""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = PROJECT_ROOT / "data" / "processed" / "reviews_labeled.csv"
SPLIT_PATH = PROJECT_ROOT / "data" / "splits" / "split_ids.csv"
PILOT_PATH = PROJECT_ROOT / "data" / "labeling" / "pilot_300.csv"
PILOT_LABELS_PATH = PROJECT_ROOT / "data" / "labeling" / "pilot_300_labels.csv"
OUTPUT_JSON = PROJECT_ROOT / "artifacts" / "metrics" / "v1_on_text_pilot.json"
OUTPUT_PRED = PROJECT_ROOT / "artifacts" / "metrics" / "v1_on_text_pilot_predictions.csv"
OUTPUT_REPORT = PROJECT_ROOT / "reports" / "v1_text_pilot_diagnostic.md"

LABELS = ["positif", "netral", "negatif"]
RANDOM_STATE = 42


def build_pipeline() -> Pipeline:
    """Pipeline yang sama dengan v1 terpilih."""
    classifier = LinearSVC(
        C=0.1,
        class_weight="balanced",
        random_state=RANDOM_STATE,
        max_iter=5000,
    )
    return Pipeline(
        [
            (
                "tfidf",
                TfidfVectorizer(
                    ngram_range=(1, 2),
                    min_df=5,
                    max_features=5000,
                ),
            ),
            (
                "clf",
                CalibratedClassifierCV(
                    estimator=classifier,
                    cv=5,
                    method="sigmoid",
                ),
            ),
        ]
    )


def metric_block(y_true: list[str], y_pred: list[str]) -> dict:
    report = classification_report(
        y_true,
        y_pred,
        labels=LABELS,
        output_dict=True,
        zero_division=0,
    )
    matrix = confusion_matrix(y_true, y_pred, labels=LABELS)
    return {
        "n": int(len(y_true)),
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "macro_f1": round(
            float(f1_score(y_true, y_pred, labels=LABELS, average="macro", zero_division=0)),
            4,
        ),
        "weighted_f1": round(
            float(f1_score(y_true, y_pred, labels=LABELS, average="weighted", zero_division=0)),
            4,
        ),
        "per_class": {
            label: {
                "precision": round(float(report[label]["precision"]), 4),
                "recall": round(float(report[label]["recall"]), 4),
                "f1": round(float(report[label]["f1-score"]), 4),
                "support": int(report[label]["support"]),
            }
            for label in LABELS
        },
        "confusion_matrix_rows_true_cols_pred": matrix.tolist(),
        "confusion_matrix_labels": LABELS,
    }


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    for path in (DATA_PATH, SPLIT_PATH, PILOT_PATH, PILOT_LABELS_PATH):
        if not path.exists():
            raise SystemExit(f"Berkas tidak ditemukan: {path}")

    df = pd.read_csv(DATA_PATH, dtype={"id": str})
    split = pd.read_csv(SPLIT_PATH, dtype={"id": str})
    pilot = pd.read_csv(PILOT_PATH, dtype=str).fillna("")
    pilot_labels = pd.read_csv(PILOT_LABELS_PATH, dtype=str).fillna("")

    train_ids = set(split.loc[split["split"] == "train", "id"])
    test_ids = set(split.loc[split["split"] == "test", "id"])

    labels = pilot_labels[["id", "label"]].drop_duplicates("id")
    pilot = pilot.merge(labels, on="id", how="inner")
    if len(pilot) != 300:
        raise SystemExit(f"Pilot harus 300 baris berlabel; ditemukan {len(pilot)}.")

    pilot = pilot[pilot["label"].isin(LABELS)].copy()
    pilot["norm"] = pilot["content_clean"].astype(str).str.strip().str.lower()
    pilot_norms = set(pilot["norm"])
    if not pilot_norms:
        raise SystemExit("Teks pilot kosong.")

    train = df[df["id"].isin(train_ids)].copy()
    if set(train["id"]) & test_ids:
        raise SystemExit("Kebocoran split: baris uji ikut termuat.")
    train = train[train["content_clean"].fillna("").astype(str).str.strip() != ""].copy()
    train["norm"] = train["content_clean"].astype(str).str.strip().str.lower()

    excluded = train[train["norm"].isin(pilot_norms)]
    train = train[~train["norm"].isin(pilot_norms)].copy()

    if set(train["norm"]) & pilot_norms:
        raise SystemExit("Masih ada teks pilot di data latih.")
    if set(train["id"]) & test_ids:
        raise SystemExit("Kebocoran: id uji masuk data latih.")

    x_train = train["content_clean"].tolist()
    y_train = train["label"].tolist()
    x_test = pilot["content_clean"].tolist()
    y_test = pilot["label"].tolist()

    print(f"Data latih setelah eksklusi : {len(train)} baris")
    print(f"Baris pilot dikeluarkan     : {len(excluded)} baris ({len(pilot_norms)} teks unik)")
    print(f"Data uji (label teks)       : {len(pilot)} baris")
    print("Melatih pipeline v1 ...")
    pipeline = build_pipeline()
    pipeline.fit(x_train, y_train)

    y_pred = pipeline.predict(x_test)
    probabilities = pipeline.predict_proba(x_test)
    class_order = list(pipeline.named_steps["clf"].classes_)

    result = metric_block(y_test, y_pred)

    # Baseline: selalu prediksi kelas mayoritas data latih.
    majority = pd.Series(y_train).value_counts().idxmax()
    baseline_pred = [majority] * len(y_test)
    baseline = metric_block(y_test, baseline_pred)

    # Proxy rating: label rating dianggap prediksi.
    rating_pred = pilot["suggested_label"].tolist()
    rating_proxy = metric_block(y_test, rating_pred)

    per_stratum = {}
    for stratum, group in pilot.groupby("stratum"):
        idx = group.index
        yt = group["label"].tolist()
        yp = [y_pred[pilot.index.get_loc(i)] for i in idx]
        per_stratum[stratum] = metric_block(yt, yp)

    predictions = pd.DataFrame(
        {
            "pilot_id": pilot["pilot_id"],
            "id": pilot["id"],
            "stratum": pilot["stratum"],
            "rating": pilot["rating"],
            "rating_label": pilot["suggested_label"],
            "label_text": pilot["label"],
            "predicted": y_pred,
        }
    )
    for index, label in enumerate(class_order):
        predictions[f"prob_{label}"] = np.round(probabilities[:, index], 6)
    OUTPUT_PRED.parent.mkdir(parents=True, exist_ok=True)
    predictions.to_csv(OUTPUT_PRED, index=False, encoding="utf-8")

    payload = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "purpose": "Diagnostik pipeline v1 pada label teks pilot; bukan model produksi.",
        "pipeline": {
            "tfidf": {
                "ngram_range": [1, 2],
                "min_df": 5,
                "max_features": 5000,
            },
            "classifier": {
                "type": "LinearSVC",
                "C": 0.1,
                "class_weight": "balanced",
                "max_iter": 5000,
                "calibration": "sigmoid, cv=5",
            },
            "random_state": RANDOM_STATE,
        },
        "data": {
            "train_rows": int(len(train)),
            "train_rows_excluded_as_pilot": int(len(excluded)),
            "pilot_unique_texts_excluded": int(len(pilot_norms)),
            "test_rows": int(len(pilot)),
            "test_label_distribution": {
                label: int((pilot["label"] == label).sum()) for label in LABELS
            },
            "official_test_set_used": False,
            "official_test_rows": int(len(test_ids)),
        },
        "metrics": result,
        "majority_baseline": {
            "class": majority,
            **baseline,
        },
        "rating_proxy": {
            "note": "Label rating dipakai langsung sebagai prediksi.",
            **rating_proxy,
        },
        "per_stratum": per_stratum,
        "predicted_distribution": {
            label: int((pd.Series(y_pred) == label).sum()) for label in LABELS
        },
        "predictions_file": str(OUTPUT_PRED.relative_to(PROJECT_ROOT)),
        "caveats": [
            "Sampel pilot sengaja diperkaya kasus kontradiktif dan rating 3; angka ini bukan estimasi populasi.",
            "Hanya 300 ulasan dan 28 di antaranya netral; interval kepercayaan lebar.",
            "Test set resmi tidak dipakai; hasil ini tidak menggantikan skor uji v1.",
            "Eksklusi duplikat hanya berdasarkan content_clean yang dinormalisasi; near-duplicate tetap mungkin ada.",
        ],
    }

    OUTPUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    # Laporan markdown.
    lines = [
        "# Diagnostik v1 pada Label Teks Pilot",
        "",
        "Tanggal: " + datetime.now().astimezone().strftime("%d %B %Y"),
        "",
        "## Tujuan",
        "",
        "Mengukur performa pipeline v1 yang dilatih dengan label rating ketika diuji",
        "pada 300 label yang dibaca dari isi kalimat. Ini diagnostik, bukan model",
        "produksi dan bukan pengganti test set resmi.",
        "",
        "## Protokol",
        "",
        f"- Data latih: {len(train)} baris dari split latih lama.",
        f"- Dikeluarkan: {len(excluded)} baris yang teksnya sama dengan 300 teks pilot.",
        f"- Data uji: {len(pilot)} ulasan pilot dengan label teks pengguna.",
        "- Test set resmi 1.242 baris tidak dimuat.",
        "",
        "## Hasil",
        "",
        "| Metrik | Nilai |",
        "| --- | ---: |",
        f"| Akurasi | {result['accuracy']:.4f} |",
        f"| Macro-F1 | {result['macro_f1']:.4f} |",
        f"| Weighted-F1 | {result['weighted_f1']:.4f} |",
        "",
        "### Per kelas",
        "",
        "| Kelas | Precision | Recall | F1 | Support |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for label in LABELS:
        info = result["per_class"][label]
        lines.append(
            f"| {label} | {info['precision']:.4f} | {info['recall']:.4f} | "
            f"{info['f1']:.4f} | {info['support']} |"
        )
    matrix = result["confusion_matrix_rows_true_cols_pred"]
    lines += [
        "",
        "### Confusion matrix (baris = label teks, kolom = prediksi)",
        "",
        "| teks \\ prediksi | positif | netral | negatif |",
        "| --- | ---: | ---: | ---: |",
    ]
    for label, row in zip(LABELS, matrix):
        lines.append(f"| {label} | {row[0]} | {row[1]} | {row[2]} |")
    lines += [
        "",
        "### Pembanding",
        "",
        "| Sumber prediksi | Akurasi | Macro-F1 |",
        "| --- | ---: | ---: |",
        f"| Pipeline v1 (label rating) | {result['accuracy']:.4f} | {result['macro_f1']:.4f} |",
        f"| Proxy rating langsung | {rating_proxy['accuracy']:.4f} | {rating_proxy['macro_f1']:.4f} |",
        f"| Baseline mayoritas ({majority}) | {baseline['accuracy']:.4f} | {baseline['macro_f1']:.4f} |",
        "",
        "### Per stratum",
        "",
        "| Stratum | n | Akurasi | Macro-F1 |",
        "| --- | ---: | ---: | ---: |",
    ]
    for stratum, info in per_stratum.items():
        lines.append(
            f"| {stratum} | {info['n']} | {info['accuracy']:.4f} | {info['macro_f1']:.4f} |"
        )
    lines += [
        "",
        "## Interpretasi",
        "",
        f"Pipeline v1 mencapai akurasi {result['accuracy']:.4f} dan macro-F1 "
        f"{result['macro_f1']:.4f} pada label teks.",
        "",
        f"Namun model **tidak memprediksi netral satu kali pun** (F1 netral "
        f"{result['per_class']['netral']['f1']:.4f}). Akurasi tinggi sebagian "
        f"besar karena {result['per_class']['negatif']['support']} dari 300 "
        f"ulasan berlabel negatif dan model memprediksi negatif "
        f"{payload['predicted_distribution']['negatif']} kali.",
        "",
        f"Model masih lebih baik daripada proxy rating langsung (macro-F1 "
        f"{rating_proxy['macro_f1']:.4f}) dan baseline mayoritas (macro-F1 "
        f"{baseline['macro_f1']:.4f}), jadi ia belajar sesuatu dari teks. "
        f"Tetapi kelas netral hilang sepenuhnya.",
        "",
        "Ini konsisten dengan skor uji resmi v1: F1 netral 0,0000. Artinya "
        "kegagalan netral bukan hanya masalah model, tetapi juga masalah label "
        "latih yang hampir tidak pernah memberi contoh netral yang jelas.",
        "",
        "## Keterbatasan",
        "",
        "- Sampel pilot sengaja diperkaya kasus kontradiktif dan rating 3, sehingga",
        "  angka ini bukan estimasi populasi.",
        "- Hanya 300 ulasan dan 28 netral; interval kepercayaan lebar.",
        "- Test set resmi tidak dipakai; hasil ini tidak menggantikan skor uji v1.",
        "- Eksklusi duplikat hanya berdasarkan teks yang dinormalisasi; near-duplicate",
        "  masih mungkin ada.",
        "",
        "## Kesimpulan",
        "",
        "Diagnostik ini menunjukkan bahwa model berbasis label rating belum mampu",
        "mengenali netral ketika diuji pada label teks, meskipun performa",
        "positif/negatif cukup baik. Untuk memperbaiki kelas netral, diperlukan",
        "label teks yang cukup banyak dan seimbang, bukan sekadar pergantian",
        "algoritma.",
        "",
        "Model v1 dan test set resmi tidak diubah.",
    ]
    OUTPUT_REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print("\n=== Hasil ===")
    print(f"Akurasi   : {result['accuracy']:.4f}")
    print(f"Macro-F1  : {result['macro_f1']:.4f}")
    print(f"Baseline  : akurasi {baseline['accuracy']:.4f}, macro-F1 {baseline['macro_f1']:.4f} ({majority})")
    print(f"Proxy rating: akurasi {rating_proxy['accuracy']:.4f}, macro-F1 {rating_proxy['macro_f1']:.4f}")
    print("\nConfusion matrix (baris=teks, kolom=prediksi):")
    print(pd.DataFrame(matrix, index=LABELS, columns=LABELS).to_string())
    print("\nPer kelas:")
    for label in LABELS:
        info = result["per_class"][label]
        print(
            f"  {label:8s} P={info['precision']:.4f} R={info['recall']:.4f} "
            f"F1={info['f1']:.4f} support={info['support']}"
        )
    print(f"\nHasil disimpan di {OUTPUT_JSON}")
    print(f"Prediksi disimpan di {OUTPUT_PRED}")
    print(f"Laporan disimpan di {OUTPUT_REPORT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
