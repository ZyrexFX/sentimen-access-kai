"""Diagnostik Random Forest vs baseline linear pada data latih saja.

Tujuan
------
Menjawab: apakah Random Forest dapat menembus plafon macro-F1 sekitar 0,60
dan mendeteksi kelas netral?

Protokol
--------
- Hanya split latih. Test set resmi 1.242 baris tidak dimuat.
- Dua skenario label:
  1. `rating`: label asli berbasis rating (protokol v1).
  2. `strict_neutral`: 305 kandidat netral diganti label teks final
     (290 negatif, 12 netral, 3 positif), teks pilot 300 dikeluarkan.
- 5-fold StratifiedGroupKFold dengan grup = teks ternormalisasi, sehingga
  duplikat tidak bocor antar-fold.
- Model dibandingkan: LinearSVC (v1), Logistic Regression, Random Forest.
- Semua model memakai TF-IDF kata yang sama dalam satu skenario.

Jalankan:
    python ml\\diagnose_random_forest.py
"""

from __future__ import annotations

import json
import sys
import time
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    f1_score,
    precision_recall_fscore_support,
)
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline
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

OUTPUT_JSON = PROJECT_ROOT / "artifacts" / "metrics" / "random_forest_diagnostic.json"
OUTPUT_REPORT = PROJECT_ROOT / "reports" / "random_forest_diagnostic.md"

LABELS = ["positif", "netral", "negatif"]
RANDOM_STATE = 42
N_SPLITS = 5


def build_linear_svc() -> Pipeline:
    return Pipeline(
        [
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), min_df=5, max_features=5000)),
            (
                "clf",
                LinearSVC(
                    C=0.1,
                    class_weight="balanced",
                    random_state=RANDOM_STATE,
                    max_iter=5000,
                ),
            ),
        ]
    )


def build_logreg() -> Pipeline:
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


def build_random_forest() -> Pipeline:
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
                RandomForestClassifier(
                    n_estimators=300,
                    class_weight="balanced_subsample",
                    min_samples_leaf=1,
                    max_features="sqrt",
                    n_jobs=-1,
                    random_state=RANDOM_STATE,
                ),
            ),
        ]
    )


MODELS = {
    "linear_svc": build_linear_svc,
    "logreg_word": build_logreg,
    "random_forest_word": build_random_forest,
}


def metric_block(y_true, y_pred) -> dict:
    report = classification_report(
        y_true, y_pred, labels=LABELS, output_dict=True, zero_division=0
    )
    yt = np.asarray(y_true) == "netral"
    yp = np.asarray(y_pred) == "netral"
    precision, recall, f1, _ = precision_recall_fscore_support(
        yt, yp, average="binary", zero_division=0
    )
    return {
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
        "neutral_binary": {
            "precision": round(float(precision), 4),
            "recall": round(float(recall), 4),
            "f1": round(float(f1), 4),
            "support_neutral": int(yt.sum()),
            "predicted_neutral": int(yp.sum()),
            "correct_neutral": int((yt & yp).sum()),
        },
    }


def load_labeled_data():
    df = pd.read_csv(DATA_PATH, dtype={"id": str})
    split = pd.read_csv(SPLIT_PATH, dtype={"id": str})
    pilot = pd.read_csv(PILOT_PATH, dtype=str).fillna("")
    pilot_labels = pd.read_csv(PILOT_LABELS_PATH, dtype=str).fillna("")
    neutral_sample = pd.read_csv(NEUTRAL_SAMPLE_PATH, dtype={"id": str})
    neutral_labels = pd.read_csv(NEUTRAL_LABELS_PATH, dtype={"id": str})

    for path in (DATA_PATH, SPLIT_PATH, PILOT_PATH, PILOT_LABELS_PATH,
                 NEUTRAL_SAMPLE_PATH, NEUTRAL_LABELS_PATH):
        if not path.exists():
            raise SystemExit(f"Berkas tidak ditemukan: {path}")

    if len(neutral_labels) != len(neutral_sample):
        raise SystemExit(
            f"Label netral tidak lengkap: {len(neutral_labels)} / {len(neutral_sample)}."
        )

    train_ids = set(split.loc[split["split"] == "train", "id"])
    test_ids = set(split.loc[split["split"] == "test", "id"])

    df["norm"] = df["content_clean"].astype(str).str.strip().str.lower()
    df = df[df["content_clean"].fillna("").astype(str).str.strip() != ""].copy()

    train = df[df["id"].isin(train_ids)].copy()
    if set(train["id"]) & test_ids:
        raise SystemExit("Kebocoran split: baris uji ikut termuat.")

    labels = pilot_labels[["id", "label"]].drop_duplicates("id")
    pilot = pilot.merge(labels, on="id", how="inner")
    if len(pilot) != 300:
        raise SystemExit(f"Pilot harus 300 baris berlabel; ditemukan {len(pilot)}.")
    pilot["norm"] = pilot["content_clean"].astype(str).str.strip().str.lower()

    neutral_map = (
        df[df["id"].isin(set(neutral_labels["id"]))][["id", "norm"]]
        .merge(neutral_labels[["id", "label"]], on="id", how="left")
        .drop_duplicates("norm")
    )
    if neutral_map["label"].isna().any():
        raise SystemExit("Ada teks netral yang gagal dipetakan ke label.")
    correction = dict(zip(neutral_map["norm"], neutral_map["label"]))

    return df, train, pilot, correction


def scenario_frames(train: pd.DataFrame, pilot: pd.DataFrame, correction: dict):
    rating = train.copy()
    rating["label_eval"] = rating["label"]

    strict = train[~train["norm"].isin(set(pilot["norm"]))].copy()
    strict["label_old"] = strict["label"]
    strict["label_eval"] = [
        correction.get(norm, old) for norm, old in zip(strict["norm"], strict["label_old"])
    ]

    return {
        "rating": {
            "train": rating,
            "y_col": "label_eval",
            "pilot": None,
            "note": "Label rating asli, seluruh split latih, tanpa eksklusi pilot.",
        },
        "strict_neutral": {
            "train": strict,
            "y_col": "label_eval",
            "pilot": pilot[pilot["label"].isin(LABELS)].copy(),
            "note": "Label netral final hasil review; teks pilot dikeluarkan dari latih.",
        },
    }


def run_cv(builder, x, y, groups):
    splitter = StratifiedGroupKFold(
        n_splits=N_SPLITS, shuffle=True, random_state=RANDOM_STATE
    )
    fold_metrics = []
    oof_pred = np.empty(len(y), dtype=object)
    for fold, (tr, va) in enumerate(splitter.split(x, y, groups), start=1):
        model = builder()
        model.fit(x[tr], y[tr])
        pred = model.predict(x[va])
        oof_pred[va] = pred
        block = metric_block(y[va], pred)
        block["fold"] = fold
        fold_metrics.append(block)

    summary = {
        "macro_f1_mean": round(float(np.mean([m["macro_f1"] for m in fold_metrics])), 4),
        "macro_f1_std": round(float(np.std([m["macro_f1"] for m in fold_metrics])), 4),
        "accuracy_mean": round(float(np.mean([m["accuracy"] for m in fold_metrics])), 4),
        "neutral_f1_mean": round(
            float(np.mean([m["per_class"]["netral"]["f1"] for m in fold_metrics])), 4
        ),
        "neutral_f1_std": round(
            float(np.std([m["per_class"]["netral"]["f1"] for m in fold_metrics])), 4
        ),
        "predicted_neutral_total": int(
            sum(m["neutral_binary"]["predicted_neutral"] for m in fold_metrics)
        ),
        "correct_neutral_total": int(
            sum(m["neutral_binary"]["correct_neutral"] for m in fold_metrics)
        ),
        "support_neutral_total": int(
            sum(m["neutral_binary"]["support_neutral"] for m in fold_metrics)
        ),
        "folds": fold_metrics,
    }
    oof = metric_block(y, oof_pred)
    return summary, oof


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    df, train, pilot, correction = load_labeled_data()
    scenarios = scenario_frames(train, pilot, correction)

    output = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "protocol": {
            "data": "split latih saja; test set resmi tidak dimuat",
            "cv": f"{N_SPLITS}-fold StratifiedGroupKFold (grup = teks ternormalisasi)",
            "random_state": RANDOM_STATE,
            "note": "Angka CV, bukan skor test set resmi.",
        },
        "scenarios": {},
    }

    for name, cfg in scenarios.items():
        data = cfg["train"]
        x = np.asarray(data["content_clean"].tolist(), dtype=object)
        y = np.asarray(data[cfg["y_col"]].tolist(), dtype=object)
        groups = np.asarray(data["norm"].tolist(), dtype=object)
        print(f"\n=== Skenario {name}: {len(data)} baris ===")
        print("Distribusi label: " + str(pd.Series(y).value_counts().to_dict()))

        result = {
            "note": cfg["note"],
            "rows": int(len(data)),
            "label_distribution": {
                str(k): int(v) for k, v in pd.Series(y).value_counts().items()
            },
            "models": {},
        }

        for model_name, builder in MODELS.items():
            started = time.time()
            summary, oof = run_cv(builder, x, y, groups)
            elapsed = round(time.time() - started, 1)
            result["models"][model_name] = {
                "cv": summary,
                "oof": oof,
                "elapsed_seconds": elapsed,
            }
            print(
                f"{model_name:20s} CV macro-F1={summary['macro_f1_mean']:.4f} "
                f"+/- {summary['macro_f1_std']:.4f} | "
                f"F1 netral={summary['neutral_f1_mean']:.4f} | "
                f"prediksi netral={summary['predicted_neutral_total']} | "
                f"{elapsed}s"
            )

        if cfg["pilot"] is not None:
            xp = np.asarray(cfg["pilot"]["content_clean"].tolist(), dtype=object)
            yp = np.asarray(cfg["pilot"]["label"].tolist(), dtype=object)
            result["pilot_text_test"] = {}
            for model_name, builder in MODELS.items():
                model = builder()
                model.fit(x, y)
                pred = model.predict(xp)
                block = metric_block(yp, pred)
                result["pilot_text_test"][model_name] = block
                print(
                    f"{model_name:20s} UJI PILOT macro-F1={block['macro_f1']:.4f} "
                    f"F1 netral={block['per_class']['netral']['f1']:.4f} "
                    f"netral benar={block['neutral_binary']['correct_neutral']}"
                    f"/{block['neutral_binary']['support_neutral']}"
                )

        output["scenarios"][name] = result

    OUTPUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_JSON.write_text(
        json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    lines = [
        "# Diagnostik Random Forest",
        "",
        "Tanggal: " + datetime.now().astimezone().strftime("%d %B %Y"),
        "",
        "## Protokol",
        "",
        "- Hanya split latih; test set resmi 1.242 baris **tidak dimuat**.",
        f"- {N_SPLITS}-fold StratifiedGroupKFold, grup = teks ternormalisasi.",
        "- Angka di bawah adalah CV, bukan skor test set resmi.",
        "",
    ]

    for name, result in output["scenarios"].items():
        lines += [
            f"## Skenario `{name}`",
            "",
            f"{result['note']} ({result['rows']} baris)",
            "",
            "| Model | Macro-F1 (mean ± std) | F1 netral (mean) | Prediksi netral | Waktu |",
            "| --- | ---: | ---: | ---: | ---: |",
        ]
        for model_name, m in result["models"].items():
            cv = m["cv"]
            lines.append(
                f"| {model_name} | {cv['macro_f1_mean']:.4f} ± {cv['macro_f1_std']:.4f} | "
                f"{cv['neutral_f1_mean']:.4f} | {cv['predicted_neutral_total']} | "
                f"{m['elapsed_seconds']}s |"
            )
        if "pilot_text_test" in result:
            lines += [
                "",
                "Uji pada 300 label teks pilot (diagnostik):",
                "",
                "| Model | Akurasi | Macro-F1 | F1 netral | Netral benar |",
                "| --- | ---: | ---: | ---: | ---: |",
            ]
            for model_name, b in result["pilot_text_test"].items():
                nb = b["neutral_binary"]
                lines.append(
                    f"| {model_name} | {b['accuracy']:.4f} | {b['macro_f1']:.4f} | "
                    f"{b['per_class']['netral']['f1']:.4f} | "
                    f"{nb['correct_neutral']} / {nb['support_neutral']} |"
                )
        lines.append("")

    lines += [
        "## Catatan",
        "",
        "Random Forest tidak mengubah definisi label maupun prevalensi netral.",
        "Jika F1 netral tetap 0,0000, maka kegagalan bukan pada pilihan algoritma.",
        "Berkas angka: `artifacts/metrics/random_forest_diagnostic.json`.",
    ]

    OUTPUT_REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nHasil disimpan di {OUTPUT_JSON}")
    print(f"Laporan disimpan di {OUTPUT_REPORT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
