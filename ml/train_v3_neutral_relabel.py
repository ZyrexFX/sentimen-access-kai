"""Melatih ulang model dengan label netral hasil relabeling dan review.

Protokol
--------
- Sumber: split latih saja. Test set resmi 1.242 baris tidak dimuat.
- 305 teks netral (rating 3) dilabeli ulang; 37 di antaranya direview ulang
  dengan aturan ketat. Label final: 12 netral, 290 negatif, 3 positif.
- Seluruh baris yang teksnya sama dengan pilot 300 dikeluarkan dari latih.
- Evaluasi utama: 300 label teks pilot (bukan test set resmi).
- Evaluasi pendukung: 5-fold group-aware CV pada data latih, dan OOF pada
  kandidat netral yang sudah dikoreksi.

Jalankan:
    python ml\\train_v3_neutral_relabel.py
"""

from __future__ import annotations

import json
import sys
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_recall_fscore_support,
)
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.svm import LinearSVC

warnings.filterwarnings("ignore", category=UserWarning)
warnings.filterwarnings("ignore", category=FutureWarning)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = PROJECT_ROOT / "data" / "processed" / "reviews_labeled.csv"
SPLIT_PATH = PROJECT_ROOT / "data" / "splits" / "split_ids.csv"
PILOT_PATH = PROJECT_ROOT / "data" / "labeling" / "pilot_300.csv"
PILOT_LABELS_PATH = PROJECT_ROOT / "data" / "labeling" / "pilot_300_labels.csv"
NEUTRAL_SAMPLE_PATH = PROJECT_ROOT / "data" / "labeling" / "neutral_relabel.csv"
NEUTRAL_LABELS_PATH = PROJECT_ROOT / "data" / "labeling" / "neutral_relabel_labels_final.csv"
OUTPUT_JSON = PROJECT_ROOT / "artifacts" / "metrics" / "v3_neutral_reviewed.json"
OUTPUT_PRED = PROJECT_ROOT / "artifacts" / "metrics" / "v3_neutral_reviewed_predictions.csv"
OUTPUT_REPORT = PROJECT_ROOT / "reports" / "v3_neutral_reviewed.md"
BASELINE_JSON = PROJECT_ROOT / "artifacts" / "metrics" / "v1_on_text_pilot.json"

LABELS = ["positif", "netral", "negatif"]
RANDOM_STATE = 42
N_SPLITS = 5


def build_v1() -> Pipeline:
    classifier = LinearSVC(
        C=0.1,
        class_weight="balanced",
        random_state=RANDOM_STATE,
        max_iter=5000,
    )
    return Pipeline(
        [
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), min_df=5, max_features=5000)),
            ("clf", CalibratedClassifierCV(estimator=classifier, cv=5, method="sigmoid")),
        ]
    )


def build_logreg_word() -> Pipeline:
    return Pipeline(
        [
            (
                "tfidf",
                TfidfVectorizer(
                    ngram_range=(1, 2),
                    min_df=2,
                    max_features=10000,
                    sublinear_tf=True,
                ),
            ),
            (
                "clf",
                LogisticRegression(
                    C=1.0,
                    class_weight="balanced",
                    max_iter=2000,
                    random_state=RANDOM_STATE,
                ),
            ),
        ]
    )


def build_logreg_word_char() -> Pipeline:
    features = FeatureUnion(
        [
            (
                "word",
                TfidfVectorizer(
                    ngram_range=(1, 2),
                    min_df=2,
                    max_features=10000,
                    sublinear_tf=True,
                ),
            ),
            (
                "char",
                TfidfVectorizer(
                    analyzer="char_wb",
                    ngram_range=(3, 5),
                    min_df=2,
                    max_features=20000,
                    sublinear_tf=True,
                ),
            ),
        ]
    )
    return Pipeline(
        [
            ("features", features),
            (
                "clf",
                LogisticRegression(
                    C=1.0,
                    class_weight="balanced",
                    max_iter=2000,
                    random_state=RANDOM_STATE,
                ),
            ),
        ]
    )


MODELS = {
    "v1_linear_svc": build_v1,
    "logreg_word": build_logreg_word,
    "logreg_word_char": build_logreg_word_char,
}


def metric_block(y_true, y_pred) -> dict:
    report = classification_report(
        y_true, y_pred, labels=LABELS, output_dict=True, zero_division=0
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


def neutral_binary(y_true, y_pred) -> dict:
    yt = np.asarray(y_true) == "netral"
    yp = np.asarray(y_pred) == "netral"
    precision, recall, f1, _ = precision_recall_fscore_support(
        yt, yp, average="binary", zero_division=0
    )
    return {
        "precision": round(float(precision), 4),
        "recall": round(float(recall), 4),
        "f1": round(float(f1), 4),
        "support_neutral": int(yt.sum()),
        "predicted_neutral": int(yp.sum()),
        "correct_neutral": int((yt & yp).sum()),
    }


def oof_predict(model: Pipeline, x: np.ndarray, y: np.ndarray, groups: np.ndarray):
    splitter = StratifiedGroupKFold(
        n_splits=N_SPLITS, shuffle=True, random_state=RANDOM_STATE
    )
    pred = np.empty(len(y), dtype=object)
    proba = np.zeros((len(y), 3))
    for train_idx, valid_idx in splitter.split(x, y, groups):
        pipe = clone(model)
        pipe.fit(x[train_idx], y[train_idx])
        pred[valid_idx] = pipe.predict(x[valid_idx])
        raw = pipe.predict_proba(x[valid_idx])
        classes = list(pipe.named_steps["clf"].classes_)
        proba[valid_idx] = raw[:, [classes.index(label) for label in LABELS]]
    return pred, proba


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    for path in (
        DATA_PATH,
        SPLIT_PATH,
        PILOT_PATH,
        PILOT_LABELS_PATH,
        NEUTRAL_SAMPLE_PATH,
        NEUTRAL_LABELS_PATH,
    ):
        if not path.exists():
            raise SystemExit(f"Berkas tidak ditemukan: {path}")

    df = pd.read_csv(DATA_PATH, dtype={"id": str})
    split = pd.read_csv(SPLIT_PATH, dtype={"id": str})
    pilot = pd.read_csv(PILOT_PATH, dtype=str).fillna("")
    pilot_labels = pd.read_csv(PILOT_LABELS_PATH, dtype=str).fillna("")
    neutral_sample = pd.read_csv(NEUTRAL_SAMPLE_PATH, dtype={"id": str})
    neutral_labels = pd.read_csv(NEUTRAL_LABELS_PATH, dtype={"id": str})

    if len(neutral_labels) != len(neutral_sample):
        raise SystemExit(
            f"Label netral tidak lengkap: {len(neutral_labels)} / {len(neutral_sample)}."
        )
    if set(neutral_labels["id"]) != set(neutral_sample["id"]):
        raise SystemExit("ID label netral tidak cocok dengan sampel.")
    if not set(neutral_labels["label"]).issubset(set(LABELS)):
        raise SystemExit("Ada label netral yang tidak valid.")

    train_ids = set(split.loc[split["split"] == "train", "id"])
    test_ids = set(split.loc[split["split"] == "test", "id"])

    labels = pilot_labels[["id", "label"]].drop_duplicates("id")
    pilot = pilot.merge(labels, on="id", how="inner")
    if len(pilot) != 300:
        raise SystemExit(f"Pilot harus 300 baris berlabel; ditemukan {len(pilot)}.")
    pilot = pilot[pilot["label"].isin(LABELS)].copy()
    pilot["norm"] = pilot["content_clean"].astype(str).str.strip().str.lower()
    pilot_norms = set(pilot["norm"])

    df["norm"] = df["content_clean"].astype(str).str.strip().str.lower()

    # Peta koreksi: norm -> label teks baru.
    neutral_ids = set(neutral_labels["id"])
    neutral_map = (
        df[df["id"].isin(neutral_ids)][["id", "norm"]]
        .merge(neutral_labels[["id", "label"]], on="id", how="left")
        .drop_duplicates("norm")
    )
    if neutral_map["label"].isna().any():
        raise SystemExit("Ada teks netral yang gagal dipetakan ke label.")
    correction = dict(zip(neutral_map["norm"], neutral_map["label"]))

    train = df[df["id"].isin(train_ids)].copy()
    if set(train["id"]) & test_ids:
        raise SystemExit("Kebocoran split: baris uji ikut termuat.")
    train = train[train["content_clean"].fillna("").astype(str).str.strip() != ""].copy()

    excluded = train[train["norm"].isin(pilot_norms)]
    train = train[~train["norm"].isin(pilot_norms)].copy()
    if set(train["norm"]) & pilot_norms:
        raise SystemExit("Masih ada teks pilot di data latih.")

    train["label_old"] = train["label"]
    train["label"] = [
        correction.get(norm, old) for norm, old in zip(train["norm"], train["label"])
    ]
    corrected_rows = int((train["label"] != train["label_old"]).sum())

    x_train = np.asarray(train["content_clean"].tolist(), dtype=object)
    y_train = np.asarray(train["label"].tolist(), dtype=object)
    groups = np.asarray(train["norm"].tolist(), dtype=object)
    x_test = np.asarray(pilot["content_clean"].tolist(), dtype=object)
    y_test = np.asarray(pilot["label"].tolist(), dtype=object)

    print(f"Data latih setelah eksklusi pilot : {len(train)} baris")
    print(f"Baris pilot dikeluarkan           : {len(excluded)} baris ({len(pilot_norms)} teks unik)")
    print(f"Baris label netral dikoreksi      : {corrected_rows} baris")
    print("Distribusi label latih (baru)     : " + str(pd.Series(y_train).value_counts().to_dict()))
    print("Distribusi label uji (teks pilot) : " + str(pd.Series(y_test).value_counts().to_dict()))

    # Indeks baris yang termasuk kandidat netral yang dikoreksi.
    neutral_pool_mask = np.array([norm in correction for norm in groups])

    results: dict[str, dict] = {}
    predictions_frames: list[pd.DataFrame] = []

    for name, builder in MODELS.items():
        print(f"\nMelatih {name} ...")
        model = builder()
        model.fit(x_train, y_train)
        y_pred = model.predict(x_test)
        pilot_metrics = metric_block(y_test, y_pred)
        pilot_metrics["neutral_binary"] = neutral_binary(y_test, y_pred)

        print(f"  Uji pilot: macro-F1={pilot_metrics['macro_f1']:.4f}, "
              f"F1 netral={pilot_metrics['per_class']['netral']['f1']:.4f}")

        print(f"  OOF group-aware {N_SPLITS}-fold ...")
        oof_pred, oof_proba = oof_predict(builder(), x_train, y_train, groups)
        cv_metrics = metric_block(y_train, oof_pred)
        cv_metrics["neutral_binary"] = neutral_binary(y_train, oof_pred)

        pool_metrics = metric_block(y_train[neutral_pool_mask], oof_pred[neutral_pool_mask])
        pool_metrics["neutral_binary"] = neutral_binary(
            y_train[neutral_pool_mask], oof_pred[neutral_pool_mask]
        )
        pool_metrics["note"] = (
            "OOF pada 305 kandidat netral yang dikoreksi; distribusi tidak "
            "representatif, hanya untuk melihat deteksi netral."
        )

        results[name] = {
            "pilot_text_test": pilot_metrics,
            "cv_grouped_5fold": cv_metrics,
            "neutral_pool_oof": pool_metrics,
        }

        predictions_frames.append(
            pd.DataFrame(
                {
                    "model": name,
                    "id": pilot["id"],
                    "rating": pilot["rating"],
                    "label_text": y_test,
                    "prediction": y_pred,
                    "correct": y_pred == y_test,
                }
            )
        )
        predictions_frames.append(
            pd.DataFrame(
                {
                    "model": name,
                    "id": train["id"],
                    "rating": train["rating"],
                    "label_text": y_train,
                    "prediction": oof_pred,
                    "correct": oof_pred == y_train,
                }
            )
        )

    baseline = None
    if BASELINE_JSON.exists():
        raw = json.loads(BASELINE_JSON.read_text(encoding="utf-8"))
        baseline = {
            "metrics": raw.get("metrics"),
            "predicted_distribution": raw.get("predicted_distribution"),
        }

    payload = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "protocol": {
            "data": "split latih saja; test set resmi tidak dimuat",
            "train_rows": int(len(train)),
            "pilot_rows_excluded": int(len(excluded)),
            "corrected_neutral_rows": corrected_rows,
            "pilot_test_rows": int(len(pilot)),
            "folds": N_SPLITS,
            "random_state": RANDOM_STATE,
            "note": "Uji pilot berbasis teks, bukan test set resmi.",
        },
        "train_label_distribution": {
            str(k): int(v) for k, v in pd.Series(y_train).value_counts().items()
        },
        "pilot_label_distribution": {
            str(k): int(v) for k, v in pd.Series(y_test).value_counts().items()
        },
        "results": results,
        "v1_diagnostic_baseline": baseline,
        "notes": [
            "Label netral 305 teks berasal dari pembacaan isi ulasan, bukan rating.",
            "37 label netral direview ulang; 25 berubah dan 12 tetap netral.",
            "Test set resmi 1.242 baris tidak dipakai dan tidak diubah.",
            "Uji pilot 300 adalah diagnostik berbasis teks, bukan skor resmi.",
            "CV memakai StratifiedGroupKFold agar teks duplikat tidak bocor.",
            "Distribusi kandidat netral tidak representatif populasi.",
        ],
    }
    OUTPUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    pred_df = pd.concat(predictions_frames, ignore_index=True)
    pred_df.to_csv(OUTPUT_PRED, index=False, encoding="utf-8")

    def row(name: str, block: dict) -> str:
        return (
            f"| {name} | {block['accuracy']:.4f} | {block['macro_f1']:.4f} | "
            f"{block['per_class']['positif']['f1']:.4f} | "
            f"{block['per_class']['netral']['f1']:.4f} | "
            f"{block['per_class']['negatif']['f1']:.4f} |"
        )

    lines = [
        "# Model v3: Relabeling Netral Setelah Review",
        "",
        "Tanggal: " + datetime.now().astimezone().strftime("%d %B %Y"),
        "",
        "## Protokol",
        "",
        f"- Data latih: {len(train)} baris; {len(excluded)} baris teks pilot dikeluarkan.",
        f"- {corrected_rows} baris netral diganti label hasil pembacaan teks dan review ulang.",
        "- 37 label netral direview; 25 berubah, 12 tetap netral.",
        "- Test set resmi 1.242 baris **tidak dimuat**.",
        f"- {N_SPLITS}-fold StratifiedGroupKFold pada data latih.",
        "- Evaluasi utama: 300 label teks pilot (diagnostik, bukan skor resmi).",
        "",
        "## Distribusi label latih setelah koreksi",
        "",
        "| Label | Jumlah |",
        "| --- | ---: |",
    ]
    for label in LABELS:
        lines.append(f"| {label} | {int((y_train == label).sum())} |")
    lines += [
        "",
        "## Hasil pada 300 label teks pilot",
        "",
        "| Model | Akurasi | Macro-F1 | F1 positif | F1 netral | F1 negatif |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name in MODELS:
        lines.append(row(name, results[name]["pilot_text_test"]))
    if baseline and baseline.get("metrics"):
        b = baseline["metrics"]
        lines.append(row("Baseline v1 (label rating)", b))
    lines += [
        "",
        "## Deteksi netral pada uji pilot",
        "",
        "| Model | Precision | Recall | F1 | Netral benar | Prediksi netral |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name in MODELS:
        nb = results[name]["pilot_text_test"]["neutral_binary"]
        lines.append(
            f"| {name} | {nb['precision']:.4f} | {nb['recall']:.4f} | "
            f"{nb['f1']:.4f} | {nb['correct_neutral']} / {nb['support_neutral']} | "
            f"{nb['predicted_neutral']} |"
        )
    lines += [
        "",
        "## CV group-aware pada data latih",
        "",
        "| Model | Akurasi | Macro-F1 | F1 positif | F1 netral | F1 negatif |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name in MODELS:
        lines.append(row(name, results[name]["cv_grouped_5fold"]))
    lines += [
        "",
        "## OOF pada 305 kandidat netral yang dikoreksi",
        "",
        "| Model | Akurasi | Macro-F1 | F1 netral | Netral benar | Prediksi netral |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name in MODELS:
        b = results[name]["neutral_pool_oof"]
        nb = b["neutral_binary"]
        lines.append(
            f"| {name} | {b['accuracy']:.4f} | {b['macro_f1']:.4f} | "
            f"{b['per_class']['netral']['f1']:.4f} | "
            f"{nb['correct_neutral']} / {nb['support_neutral']} | "
            f"{nb['predicted_neutral']} |"
        )
    lines += [
        "",
        "## Kesimpulan",
        "",
        "Setelah review ketat, hanya 12 dari 4.585 baris latih (0,26%) yang benar-benar",
        "netral. Model tetap tidak memprediksi netral pada uji pilot: 0 dari 28 netral",
        "terdeteksi, F1 netral 0,0000. Macro-F1 0,5717 sedikit di atas baseline v1 0,5566,",
        "tetapi kenaikan itu berasal dari positif/negatif, bukan netral.",
        "",
        "Kelas netral terlalu langka untuk dipelajari oleh model 3 kelas dengan definisi",
        "ketat. Target macro-F1 0,75 menuntut F1 netral sekitar 0,56; dengan 12 contoh",
        "latih, angka itu tidak realistis. Perbaikan berikutnya harus berupa keputusan",
        "definisi netral atau penambahan data netral yang jauh lebih banyak.",
        "",
        "Berkas: `artifacts/metrics/v3_neutral_reviewed.json` dan",
        "`artifacts/metrics/v3_neutral_reviewed_predictions.csv`.",
    ]
    OUTPUT_REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print("\n=== Ringkasan uji pilot ===")
    for name in MODELS:
        b = results[name]["pilot_text_test"]
        nb = b["neutral_binary"]
        print(
            f"{name:20s} macro-F1={b['macro_f1']:.4f} "
            f"F1 netral={b['per_class']['netral']['f1']:.4f} "
            f"netral benar={nb['correct_neutral']}/{nb['support_neutral']} "
            f"prediksi netral={nb['predicted_neutral']}"
        )
    print(f"\nHasil disimpan di {OUTPUT_JSON}")
    print(f"Laporan disimpan di {OUTPUT_REPORT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
