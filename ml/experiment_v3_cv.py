"""Eksperimen Jalur A: menaikkan macro-F1 tanpa label baru.

Semua eksperimen hanya memakai split latih (4.965 baris). Test set resmi tidak
dimuat. Tujuan utama: melihat apakah threshold tuning dan two-stage dapat
menaikkan F1 netral secara nyata.

Model yang diuji:
1. LinearSVC v1 (baseline, argmax).
2. Logistic Regression v2 (argmax).
3. Logistic Regression kata + char (argmax).
4. Two-stage: detektor netral + klasifikasi positif/negatif.
5. Threshold tuning pada OOF untuk LR v2 (optimistis).
6. Nested CV untuk LR v2 + threshold tuning (estimasi jujur).
7. Threshold tuning two-stage pada OOF (optimistis).

Jalankan:
    python ml\\experiment_v3_cv.py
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
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, f1_score
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.svm import LinearSVC

warnings.filterwarnings("ignore", category=UserWarning)
warnings.filterwarnings("ignore", category=FutureWarning)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = PROJECT_ROOT / "data" / "processed" / "reviews_labeled.csv"
SPLIT_PATH = PROJECT_ROOT / "data" / "splits" / "split_ids.csv"
OUTPUT_JSON = PROJECT_ROOT / "artifacts" / "metrics" / "v3_cv_experiments.json"
OUTPUT_REPORT = PROJECT_ROOT / "reports" / "v3_cv_experiments.md"

LABELS = ["positif", "netral", "negatif"]
RANDOM_STATE = 42
N_SPLITS = 5


def load_train() -> pd.DataFrame:
    df = pd.read_csv(DATA_PATH, dtype={"id": str})
    split = pd.read_csv(SPLIT_PATH, dtype={"id": str})
    train_ids = set(split.loc[split["split"] == "train", "id"])
    test_ids = set(split.loc[split["split"] == "test", "id"])
    train = df[df["id"].isin(train_ids)].copy()
    if set(train["id"]) & test_ids:
        raise SystemExit("Kebocoran split: baris uji ikut termuat.")
    train = train[train["content_clean"].fillna("").astype(str).str.strip() != ""].copy()
    return train


def build_v1() -> Pipeline:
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


def build_lr_word() -> Pipeline:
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


def build_lr_word_char() -> Pipeline:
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


def align_proba(pipe: Pipeline, proba: np.ndarray) -> np.ndarray:
    classes = list(pipe.named_steps["clf"].classes_)
    return proba[:, [classes.index(label) for label in LABELS]]


def align_scores(pipe: Pipeline, scores: np.ndarray) -> np.ndarray:
    classes = list(pipe.named_steps["clf"].classes_)
    return scores[:, [classes.index(label) for label in LABELS]]


def oof_proba(pipeline: Pipeline, x: np.ndarray, y: np.ndarray, folds) -> np.ndarray:
    proba = np.zeros((len(y), 3))
    for train_idx, valid_idx in folds:
        pipe = clone(pipeline)
        pipe.fit(x[train_idx], y[train_idx])
        raw = pipe.predict_proba(x[valid_idx])
        proba[valid_idx] = align_proba(pipe, raw)
    return proba


def oof_scores(pipeline: Pipeline, x: np.ndarray, y: np.ndarray, folds) -> np.ndarray:
    scores = np.zeros((len(y), 3))
    for train_idx, valid_idx in folds:
        pipe = clone(pipeline)
        pipe.fit(x[train_idx], y[train_idx])
        raw = pipe.decision_function(x[valid_idx])
        if raw.ndim == 1:
            raw = np.column_stack([-raw, raw])
        scores[valid_idx] = align_scores(pipe, raw)
    return scores


def metric_block(y_true, y_pred) -> dict:
    report = classification_report(
        y_true, y_pred, labels=LABELS, output_dict=True, zero_division=0
    )
    return {
        "n": int(len(y_true)),
        "accuracy": round(float(np.mean(np.asarray(y_true) == np.asarray(y_pred))), 4),
        "macro_f1": round(
            float(f1_score(y_true, y_pred, labels=LABELS, average="macro", zero_division=0)),
            4,
        ),
        "per_class_f1": {
            label: round(float(report[label]["f1-score"]), 4) for label in LABELS
        },
        "per_class": {
            label: {
                "precision": round(float(report[label]["precision"]), 4),
                "recall": round(float(report[label]["recall"]), 4),
                "f1": round(float(report[label]["f1-score"]), 4),
                "support": int(report[label]["support"]),
            }
            for label in LABELS
        },
    }


def predict_from_scores(scores: np.ndarray) -> np.ndarray:
    return np.asarray(LABELS)[np.argmax(scores, axis=1)]


def tune_weights(proba: np.ndarray, y: np.ndarray) -> tuple[float, tuple[float, float, float]]:
    """Cari bobot kelas yang memaksimalkan macro-F1 pada probabilitas OOF."""
    best_score = -1.0
    best_weights = (1.0, 1.0, 1.0)
    for weight_neutral in np.linspace(0.5, 4.0, 36):
        for weight_negative in (0.8, 1.0, 1.2):
            weights = np.array([1.0, float(weight_neutral), float(weight_negative)])
            pred = predict_from_scores(proba * weights)
            score = f1_score(y, pred, labels=LABELS, average="macro", zero_division=0)
            if score > best_score:
                best_score = float(score)
                best_weights = tuple(float(value) for value in weights)
    return round(best_score, 4), best_weights


def nested_threshold_eval(
    pipeline: Pipeline,
    x: np.ndarray,
    y: np.ndarray,
    outer_folds,
    inner_splits: int = 5,
) -> dict:
    fold_scores = []
    for train_idx, test_idx in outer_folds:
        x_train, y_train = x[train_idx], y[train_idx]
        inner = StratifiedKFold(
            n_splits=inner_splits, shuffle=True, random_state=7
        )
        inner_proba = np.zeros((len(y_train), 3))
        for inner_train, inner_valid in inner.split(x_train, y_train):
            pipe = clone(pipeline)
            pipe.fit(x_train[inner_train], y_train[inner_train])
            raw = pipe.predict_proba(x_train[inner_valid])
            inner_proba[inner_valid] = align_proba(pipe, raw)
        _, weights = tune_weights(inner_proba, y_train)

        pipe = clone(pipeline)
        pipe.fit(x_train, y_train)
        raw = pipe.predict_proba(x[test_idx])
        proba = align_proba(pipe, raw)
        pred = predict_from_scores(proba * np.array(weights))
        fold_scores.append(metric_block(y[test_idx], pred))

    def aggregate(key: str) -> dict:
        values = [fold[key] for fold in fold_scores]
        return {
            "mean": round(float(np.mean(values)), 4),
            "std": round(float(np.std(values)), 4),
            "folds": values,
        }

    return {
        "macro_f1": aggregate("macro_f1"),
        "accuracy": aggregate("accuracy"),
        "neutral_f1": {
            "mean": round(float(np.mean([f["per_class_f1"]["netral"] for f in fold_scores])), 4),
            "std": round(float(np.std([f["per_class_f1"]["netral"] for f in fold_scores])), 4),
        },
        "positive_f1": {
            "mean": round(float(np.mean([f["per_class_f1"]["positif"] for f in fold_scores])), 4),
            "std": round(float(np.std([f["per_class_f1"]["positif"] for f in fold_scores])), 4),
        },
        "negative_f1": {
            "mean": round(float(np.mean([f["per_class_f1"]["negatif"] for f in fold_scores])), 4),
            "std": round(float(np.std([f["per_class_f1"]["negatif"] for f in fold_scores])), 4),
        },
    }


def build_binary_lr() -> Pipeline:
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


def oof_two_stage(x: np.ndarray, y: np.ndarray, folds) -> tuple[np.ndarray, np.ndarray]:
    n = len(y)
    neutral_proba = np.zeros(n)
    polar_proba = np.zeros((n, 2))  # negatif, positif
    for train_idx, valid_idx in folds:
        y_train = y[train_idx]
        y_neutral = (y_train == "netral").astype(int)
        stage1 = build_binary_lr()
        stage1.fit(x[train_idx], y_neutral)
        proba1 = stage1.predict_proba(x[valid_idx])
        neutral_proba[valid_idx] = proba1[
            :, list(stage1.named_steps["clf"].classes_).index(1)
        ]

        polar_mask = y_train != "netral"
        stage2 = build_binary_lr()
        stage2.fit(x[train_idx][polar_mask], y_train[polar_mask])
        proba2 = stage2.predict_proba(x[valid_idx])
        classes = list(stage2.named_steps["clf"].classes_)
        polar_proba[valid_idx, 0] = proba2[:, classes.index("negatif")]
        polar_proba[valid_idx, 1] = proba2[:, classes.index("positif")]
    return neutral_proba, polar_proba


def two_stage_predict(
    neutral_proba: np.ndarray, polar_proba: np.ndarray, threshold: float
) -> np.ndarray:
    pred = np.where(
        polar_proba[:, 0] >= polar_proba[:, 1], "negatif", "positif"
    )
    return np.where(neutral_proba >= threshold, "netral", pred)


def tune_neutral_threshold(
    neutral_proba: np.ndarray, polar_proba: np.ndarray, y: np.ndarray
) -> tuple[float, float]:
    best_score = -1.0
    best_threshold = 0.5
    for threshold in np.linspace(0.05, 0.95, 91):
        pred = two_stage_predict(neutral_proba, polar_proba, float(threshold))
        score = f1_score(y, pred, labels=LABELS, average="macro", zero_division=0)
        if score > best_score:
            best_score = float(score)
            best_threshold = float(threshold)
    return round(best_score, 4), round(best_threshold, 2)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    train = load_train()
    x = np.asarray(train["content_clean"].tolist(), dtype=object)
    y = np.asarray(train["label"].tolist(), dtype=object)
    print(f"Data latih: {len(train)} baris")
    print("Distribusi label: " + str(pd.Series(y).value_counts().to_dict()))

    folds = list(
        StratifiedKFold(
            n_splits=N_SPLITS, shuffle=True, random_state=RANDOM_STATE
        ).split(x, y)
    )

    results: dict[str, dict] = {}

    print("\n[1/5] LinearSVC v1 (argmax) ...")
    scores_v1 = oof_scores(build_v1(), x, y, folds)
    results["v1_linear_svc_argmax"] = metric_block(y, predict_from_scores(scores_v1))

    print("[2/5] Logistic Regression v2 (argmax) ...")
    proba_lr = oof_proba(build_lr_word(), x, y, folds)
    results["v2_logreg_argmax"] = metric_block(y, predict_from_scores(proba_lr))

    print("[3/5] Logistic Regression kata + char (argmax) ...")
    proba_lr_char = oof_proba(build_lr_word_char(), x, y, folds)
    results["v3_logreg_word_char_argmax"] = metric_block(
        y, predict_from_scores(proba_lr_char)
    )

    print("[4/5] Two-stage: netral + positif/negatif ...")
    neutral_proba, polar_proba = oof_two_stage(x, y, folds)
    pred_two_stage = two_stage_predict(neutral_proba, polar_proba, 0.5)
    results["two_stage_argmax"] = metric_block(y, pred_two_stage)

    print("[5/5] Threshold tuning ...")
    best_lr_score, best_lr_weights = tune_weights(proba_lr, y)
    results["v2_logreg_threshold_oof_optimistic"] = {
        **metric_block(y, predict_from_scores(proba_lr * np.array(best_lr_weights))),
        "weights": {"positif": best_lr_weights[0], "netral": best_lr_weights[1], "negatif": best_lr_weights[2]},
        "note": "Ambang dipilih pada OOF yang sama; angka ini optimistis.",
    }

    best_two_score, best_two_threshold = tune_neutral_threshold(
        neutral_proba, polar_proba, y
    )
    results["two_stage_threshold_oof_optimistic"] = {
        **metric_block(
            y, two_stage_predict(neutral_proba, polar_proba, best_two_threshold)
        ),
        "threshold": best_two_threshold,
        "note": "Ambang dipilih pada OOF yang sama; angka ini optimistis.",
    }

    print("    Nested CV untuk LR + threshold tuning (lebih jujur) ...")
    nested = nested_threshold_eval(build_lr_word(), x, y, folds)
    results["v2_logreg_threshold_nested"] = nested

    payload = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "protocol": {
            "data": "split latih saja",
            "rows": int(len(train)),
            "test_set_used": False,
            "test_rows_ignored": 1242,
            "folds": N_SPLITS,
            "random_state": RANDOM_STATE,
            "primary_metric": "macro-F1",
        },
        "label_distribution": {key: int(value) for key, value in pd.Series(y).value_counts().items()},
        "results": results,
        "notes": [
            "Tidak ada label baru dan test set resmi tidak dipakai.",
            "Hasil threshold tuning OOF bersifat optimistis karena ambang dipilih pada data yang sama.",
            "Nested CV memberi estimasi yang lebih jujur untuk LR + threshold tuning.",
            "Angka ini bukan skor data uji dan tidak boleh disebut sebagai skor resmi.",
        ],
    }
    OUTPUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    # Laporan markdown.
    def row(name: str, block: dict) -> str:
        return (
            f"| {name} | {block['accuracy']:.4f} | {block['macro_f1']:.4f} | "
            f"{block['per_class_f1']['positif']:.4f} | "
            f"{block['per_class_f1']['netral']:.4f} | "
            f"{block['per_class_f1']['negatif']:.4f} |"
        )

    lines = [
        "# Eksperimen CV v3: Menaikkan Macro-F1 Tanpa Label Baru",
        "",
        "Tanggal: " + datetime.now().astimezone().strftime("%d %B %Y"),
        "",
        "## Protokol",
        "",
        f"- Data: {len(train)} baris split latih saja.",
        "- Test set resmi 1.242 baris **tidak dimuat**.",
        f"- {N_SPLITS}-fold stratified CV, `random_state={RANDOM_STATE}`.",
        "- Metrik utama: macro-F1; metrik pendukung: F1 netral.",
        "",
        "## Hasil OOF",
        "",
        "| Model | Akurasi | Macro-F1 | F1 positif | F1 netral | F1 negatif |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
        row("LinearSVC v1 (argmax)", results["v1_linear_svc_argmax"]),
        row("LogReg v2 (argmax)", results["v2_logreg_argmax"]),
        row("LogReg kata+char (argmax)", results["v3_logreg_word_char_argmax"]),
        row("Two-stage (argmax)", results["two_stage_argmax"]),
        row(
            "LogReg + threshold (optimistis)",
            results["v2_logreg_threshold_oof_optimistic"],
        ),
        row(
            "Two-stage + threshold (optimistis)",
            results["two_stage_threshold_oof_optimistic"],
        ),
        "",
        "## Estimasi jujur: nested CV untuk LogReg + threshold",
        "",
        "| Metrik | Mean | Std |",
        "| --- | ---: | ---: |",
        f"| Macro-F1 | {nested['macro_f1']['mean']:.4f} | {nested['macro_f1']['std']:.4f} |",
        f"| Akurasi | {nested['accuracy']['mean']:.4f} | {nested['accuracy']['std']:.4f} |",
        f"| F1 positif | {nested['positive_f1']['mean']:.4f} | {nested['positive_f1']['std']:.4f} |",
        f"| F1 netral | {nested['neutral_f1']['mean']:.4f} | {nested['neutral_f1']['std']:.4f} |",
        f"| F1 negatif | {nested['negative_f1']['mean']:.4f} | {nested['negative_f1']['std']:.4f} |",
        "",
        "## Kesimpulan",
        "",
        "Semua model masih jauh dari target macro-F1 0,75. Penyebab utamanya",
        "tetap F1 netral yang rendah dan label netral yang bising, bukan",
        "kekurangan algoritma. Threshold tuning dan two-stage dapat menaikkan",
        "F1 netral, tetapi tidak cukup untuk mencapai 0,75 tanpa perbaikan label.",
        "",
        "Angka ini bukan skor data uji. Test set resmi dan model v1 tidak diubah.",
    ]
    OUTPUT_REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print("\n=== Ringkasan OOF ===")
    for name, block in results.items():
        if "macro_f1" in block and isinstance(block["macro_f1"], float):
            print(
                f"{name:45s} macro-F1={block['macro_f1']:.4f} "
                f"F1 netral={block['per_class_f1']['netral']:.4f} "
                f"akurasi={block['accuracy']:.4f}"
            )
    print(
        "nested LR+threshold: macro-F1="
        f"{nested['macro_f1']['mean']:.4f} ± {nested['macro_f1']['std']:.4f}, "
        f"F1 netral={nested['neutral_f1']['mean']:.4f} ± {nested['neutral_f1']['std']:.4f}"
    )
    print(f"\nHasil disimpan di {OUTPUT_JSON}")
    print(f"Laporan disimpan di {OUTPUT_REPORT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
