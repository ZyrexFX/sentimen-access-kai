"""Eksperimen model sentimen v2: fitur teks lebih kaya, label tetap rating.

Konteks:
- Pengguna memilih "ganti model saja, label tetap rating".
- Label latih tetap berasal dari rating (1-2 negatif, 3 netral, 4-5 positif).
- Rating TIDAK dipakai sebagai fitur. Inferensi hanya memakai teks.
- Data uji resmi (1.242 baris) TIDAK disentuh dan TIDAK dievaluasi di sini.
- Pemilihan model hanya memakai 5-fold stratified cross-validation pada data latih.

Perbedaan dengan v1:
- Kandidat Logistic Regression dan ComplementNB, bukan hanya LinearSVC/MNB.
- TF-IDF kata (1-2 gram) dengan sublinear_tf dan min_df lebih kecil.
- Kandidat tambahan word + char_wb (3-5 gram) untuk typo/singkatan.
- class_weight diuji, termasuk bobot netral yang lebih besar.
- Dilaporkan juga grouped CV (teks duplikat tidak terpisah antar-fold) sebagai
  pemeriksaan kebocoran, dan pembanding v1 yang dilatih ulang pada fold yang sama.

Jalankan:
    python ml\\train_v2.py
    python ml\\train_v2.py --n-jobs 4
    python ml\\train_v2.py --smoke-test
"""

from __future__ import annotations

import argparse
import importlib.metadata as metadata
import json
import sys
import time
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix, f1_score
from sklearn.model_selection import (
    GridSearchCV,
    StratifiedGroupKFold,
    StratifiedKFold,
    cross_val_predict,
    cross_val_score,
)
from sklearn.naive_bayes import ComplementNB
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.svm import LinearSVC

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = PROJECT_ROOT / "data" / "processed" / "reviews_labeled.csv"
SPLIT_PATH = PROJECT_ROOT / "data" / "splits" / "split_ids.csv"
MODELS_DIR = PROJECT_ROOT / "models"
METRICS_DIR = PROJECT_ROOT / "artifacts" / "metrics"
V2_MODEL_PATH = MODELS_DIR / "sentiment_v2.joblib"
V2_CARD_PATH = MODELS_DIR / "model_card_v2.json"
V2_RESULTS_PATH = METRICS_DIR / "v2_cv_results.json"
V2_OOF_PATH = METRICS_DIR / "v2_oof_predictions.csv"
V1_CARD_PATH = MODELS_DIR / "model_card.json"

LABELS = ["positif", "netral", "negatif"]
RANDOM_STATE = 42
CV_FOLDS = 5


def log(message: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def library_versions() -> dict:
    packages = [
        "scikit-learn",
        "pandas",
        "numpy",
        "joblib",
        "PySastrawi",
        "nltk",
    ]
    versions = {}
    for package in packages:
        try:
            versions[package] = metadata.version(package)
        except metadata.PackageNotFoundError:
            versions[package] = None
    versions["python"] = sys.version.split()[0]
    return versions


def load_train_only() -> tuple[pd.DataFrame, int]:
    """Muat HANYA baris split=train. Data uji tidak pernah masuk ke X/y."""
    if not DATA_PATH.exists():
        raise SystemExit(f"Data berlabel tidak ditemukan: {DATA_PATH}")
    if not SPLIT_PATH.exists():
        raise SystemExit(f"Split tidak ditemukan: {SPLIT_PATH}")

    split = pd.read_csv(SPLIT_PATH, dtype={"id": str})
    train_ids = set(split.loc[split["split"] == "train", "id"])
    test_ids = set(split.loc[split["split"] == "test", "id"])
    if train_ids & test_ids:
        raise SystemExit("Split tidak valid: ada id yang masuk train dan test sekaligus.")
    if not train_ids:
        raise SystemExit("Split tidak berisi baris train.")

    df = pd.read_csv(DATA_PATH, dtype={"id": str})
    df = df[df["content_clean"].fillna("").astype(str).str.strip() != ""].copy()

    missing = train_ids - set(df["id"])
    if missing:
        raise SystemExit(f"{len(missing)} id train tidak ditemukan di data berlabel.")

    train_df = df[df["id"].isin(train_ids)].copy()
    if set(train_df["id"]) & test_ids:
        raise SystemExit("Kebocoran split: baris uji ikut termuat ke data latih.")
    if not set(LABELS).issubset(set(train_df["label"].unique())):
        raise SystemExit(f"Label tidak lengkap: {sorted(train_df['label'].unique())}")

    return train_df.reset_index(drop=True), len(test_ids)


def word_pipeline() -> Pipeline:
    return Pipeline(
        [
            (
                "tfidf",
                TfidfVectorizer(
                    ngram_range=(1, 2),
                    min_df=2,
                    max_features=20000,
                    sublinear_tf=True,
                ),
            ),
            ("clf", LogisticRegression(random_state=RANDOM_STATE, max_iter=2000)),
        ]
    )


def word_char_pipeline() -> Pipeline:
    features = FeatureUnion(
        [
            (
                "word",
                TfidfVectorizer(
                    ngram_range=(1, 2),
                    min_df=2,
                    max_features=20000,
                    sublinear_tf=True,
                ),
            ),
            (
                "char",
                TfidfVectorizer(
                    analyzer="char_wb",
                    ngram_range=(3, 5),
                    min_df=2,
                    max_features=30000,
                    sublinear_tf=True,
                ),
            ),
        ]
    )
    return Pipeline(
        [
            ("features", features),
            ("clf", LogisticRegression(random_state=RANDOM_STATE, max_iter=2000)),
        ]
    )


def svc_word_pipeline() -> Pipeline:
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
            ("clf", LinearSVC(random_state=RANDOM_STATE, max_iter=5000)),
        ]
    )


def cnb_word_pipeline() -> Pipeline:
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
            ("clf", ComplementNB()),
        ]
    )


def build_experiments() -> list[dict]:
    neutral_heavy = {"negatif": 1.0, "positif": 1.0, "netral": 10.0}

    return [
        {
            "name": "logistic_regression_word",
            "pipeline": word_pipeline(),
            "param_grid": {
                "tfidf__min_df": [2, 3],
                "tfidf__max_features": [10000, 20000],
                "clf__C": [0.5, 1.0, 2.0],
                "clf__class_weight": ["balanced", neutral_heavy],
            },
            "needs_calibration": False,
        },
        {
            "name": "logistic_regression_word_char",
            "pipeline": word_char_pipeline(),
            "param_grid": {
                "features__char__max_features": [30000, 50000],
                "clf__C": [0.5, 1.0],
                "clf__class_weight": ["balanced"],
            },
            "needs_calibration": False,
        },
        {
            "name": "linear_svc_word",
            "pipeline": svc_word_pipeline(),
            "param_grid": {
                "tfidf__min_df": [2, 5],
                "tfidf__max_features": [10000],
                "clf__C": [0.1, 0.3, 1.0],
                "clf__class_weight": ["balanced"],
            },
            "needs_calibration": True,
        },
        {
            "name": "complement_nb_word",
            "pipeline": cnb_word_pipeline(),
            "param_grid": {
                "tfidf__min_df": [2],
                "tfidf__max_features": [10000],
                "clf__alpha": [0.1, 0.3, 1.0],
            },
            "needs_calibration": False,
        },
    ]


def v1_reference_pipeline() -> Pipeline:
    """Konfigurasi v1 terpilih, untuk pembanding pada fold yang sama."""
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
                LinearSVC(
                    C=0.1,
                    class_weight="balanced",
                    random_state=RANDOM_STATE,
                    max_iter=5000,
                ),
            ),
        ]
    )


def cv_summary(search: GridSearchCV, name: str, fit_seconds: float) -> dict:
    results = search.cv_results_
    order = np.argsort(results["rank_test_score"])
    top = []
    for idx in order[:10]:
        top.append(
            {
                "rank": int(results["rank_test_score"][idx]),
                "mean_test_score": round(float(results["mean_test_score"][idx]), 4),
                "std_test_score": round(float(results["std_test_score"][idx]), 4),
                "params": results["params"][idx],
            }
        )
    return {
        "model": name,
        "best_params": search.best_params_,
        "best_cv_macro_f1": round(float(search.best_score_), 4),
        "best_cv_std": round(float(results["std_test_score"][search.best_index_]), 4),
        "n_candidates": int(len(results["params"])),
        "fit_seconds": round(fit_seconds, 2),
        "top_10": top,
    }


def oof_metrics(
    estimator: Pipeline, X: list[str], y: np.ndarray, cv, groups=None
) -> dict:
    predictions = cross_val_predict(estimator, X, y, cv=cv, groups=groups, n_jobs=1)
    report = classification_report(
        y, predictions, labels=LABELS, output_dict=True, zero_division=0
    )
    matrix = confusion_matrix(y, predictions, labels=LABELS)
    return {
        "macro_f1": round(float(f1_score(y, predictions, average="macro")), 4),
        "accuracy": round(float((predictions == y).mean()), 4),
        "per_class": {
            label: {
                "precision": round(float(report[label]["precision"]), 4),
                "recall": round(float(report[label]["recall"]), 4),
                "f1": round(float(report[label]["f1-score"]), 4),
                "support": int(report[label]["support"]),
            }
            for label in LABELS
        },
        "confusion_matrix": {
            "labels": LABELS,
            "matrix": matrix.tolist(),
        },
        "neutral_predicted": int((predictions == "netral").sum()),
        "predictions": predictions,
    }


def calibrate_linear_svc(pipeline: Pipeline, X: list[str], y: np.ndarray) -> tuple[Pipeline, float]:
    classifier = pipeline.named_steps["clf"]
    vectorizer = pipeline.named_steps["tfidf"]
    calibrated = CalibratedClassifierCV(
        estimator=LinearSVC(**classifier.get_params()),
        cv=5,
        method="sigmoid",
    )
    calibrated_pipeline = Pipeline([("tfidf", vectorizer), ("clf", calibrated)])
    start = time.perf_counter()
    calibrated_pipeline.fit(X, y)
    return calibrated_pipeline, round(time.perf_counter() - start, 2)


def top_features(pipeline: Pipeline, top_n: int = 15) -> dict:
    """Ambil fitur paling berpengaruh per kelas (hanya untuk model linear/NB)."""
    if "features" in pipeline.named_steps:
        names = pipeline.named_steps["features"].get_feature_names_out()
    elif "tfidf" in pipeline.named_steps:
        names = pipeline.named_steps["tfidf"].get_feature_names_out()
    else:
        return {}

    classifier = pipeline.named_steps["clf"]
    classes = [str(item) for item in classifier.classes_]
    result: dict[str, dict] = {}

    if hasattr(classifier, "coef_"):
        coefficients = classifier.coef_
        for index, label in enumerate(classes):
            row = coefficients[index]
            order = np.argsort(row)
            result[label] = {
                "top_positive": [
                    {"feature": str(names[j]), "weight": round(float(row[j]), 4)}
                    for j in order[-top_n:][::-1]
                ],
                "top_negative": [
                    {"feature": str(names[j]), "weight": round(float(row[j]), 4)}
                    for j in order[:top_n]
                ],
            }
    elif hasattr(classifier, "feature_log_prob_"):
        log_probabilities = classifier.feature_log_prob_
        for index, label in enumerate(classes):
            row = log_probabilities[index]
            order = np.argsort(row)
            result[label] = {
                "top_positive": [
                    {"feature": str(names[j]), "log_probability": round(float(row[j]), 4)}
                    for j in order[-top_n:][::-1]
                ]
            }
    return result


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(
        description="Latih kandidat model sentimen v2 memakai data latih saja."
    )
    parser.add_argument("--n-jobs", type=int, default=4, help="Proses paralel (default 4).")
    parser.add_argument("--cv", type=int, default=CV_FOLDS, help="Jumlah fold (default 5).")
    parser.add_argument("--verbose", type=int, default=1, help="Verbose GridSearchCV.")
    parser.add_argument(
        "--smoke-test",
        action="store_true",
        help="Grid dipotong untuk uji cepat; hasil bukan untuk laporan.",
    )
    args = parser.parse_args(argv)

    train_df, ignored_test_rows = load_train_only()
    log(f"Data latih: {len(train_df)} baris; {ignored_test_rows} baris uji diabaikan (tidak dimuat).")
    log("Distribusi latih: " + ", ".join(f"{k}={v}" for k, v in train_df["label"].value_counts().items()))

    X = train_df["content_clean"].astype(str).tolist()
    y = train_df["label"].to_numpy()
    groups = train_df["content_clean"].astype(str).str.strip().str.lower().to_numpy()
    duplicate_rows = int(pd.Series(groups).duplicated(keep=False).sum())

    cv = StratifiedKFold(n_splits=args.cv, shuffle=True, random_state=RANDOM_STATE)
    grouped_cv = StratifiedGroupKFold(
        n_splits=args.cv, shuffle=True, random_state=RANDOM_STATE
    )

    experiments = build_experiments()
    if args.smoke_test:
        for experiment in experiments:
            experiment["param_grid"] = {
                key: values[:1] for key, values in experiment["param_grid"].items()
            }
        log("MODE SMOKE TEST: grid dipotong; hasil bukan untuk laporan final.")

    METRICS_DIR.mkdir(parents=True, exist_ok=True)
    MODELS_DIR.mkdir(parents=True, exist_ok=True)

    summaries = []
    best_name = None
    best_score = -1.0
    best_summary = None
    best_estimator = None

    for experiment in experiments:
        name = experiment["name"]
        log(f"=== Tuning {name} ===")
        search = GridSearchCV(
            estimator=experiment["pipeline"],
            param_grid=experiment["param_grid"],
            scoring="f1_macro",
            cv=cv,
            n_jobs=args.n_jobs,
            verbose=args.verbose,
            refit=True,
        )
        start = time.perf_counter()
        search.fit(X, y)
        fit_seconds = time.perf_counter() - start
        summary = cv_summary(search, name, fit_seconds)

        # Metrik per kelas dari out-of-fold predictions pada data latih.
        oof = oof_metrics(search.best_estimator_, X, y, cv)
        summary["oof_macro_f1"] = oof["macro_f1"]
        summary["oof_accuracy"] = oof["accuracy"]
        summary["oof_per_class"] = oof["per_class"]
        summary["oof_confusion_matrix"] = oof["confusion_matrix"]
        summary["oof_neutral_predicted"] = oof["neutral_predicted"]
        summary.pop("predictions", None)

        if experiment["needs_calibration"]:
            log(f"Kalibrasi {name} agar menghasilkan probabilitas ...")
            estimator, calibration_seconds = calibrate_linear_svc(
                search.best_estimator_, X, y
            )
            summary["calibration_seconds"] = calibration_seconds
        else:
            estimator = search.best_estimator_

        summaries.append(summary)
        log(
            f"{name}: CV macro-F1 = {summary['best_cv_macro_f1']} "
            f"(OOF {summary['oof_macro_f1']}) | neutral F1={summary['oof_per_class']['netral']['f1']}"
        )

        if summary["best_cv_macro_f1"] > best_score:
            best_score = summary["best_cv_macro_f1"]
            best_name = name
            best_summary = summary
            best_estimator = estimator

    if best_name is None or best_estimator is None or best_summary is None:
        raise SystemExit("Tidak ada model yang berhasil dilatih.")

    log(f"Model terpilih berdasarkan CV: {best_name} (macro-F1={best_score})")

    # Pemeriksaan kebocoran: fold tidak memisahkan teks duplikat.
    log("Menghitung grouped CV untuk model terpilih ...")
    grouped = oof_metrics(best_estimator, X, y, grouped_cv, groups=groups)
    grouped.pop("predictions", None)

    # Pembanding v1 pada fold yang sama (bukan evaluasi data uji).
    log("Menghitung pembanding v1 pada fold yang sama ...")
    v1_pipeline = v1_reference_pipeline()
    v1_fold_scores = cross_val_score(
        v1_pipeline, X, y, cv=cv, scoring="f1_macro", n_jobs=args.n_jobs
    )
    v1_oof = oof_metrics(v1_pipeline, X, y, cv)
    v1_predictions = v1_oof.pop("predictions")
    v1_grouped = oof_metrics(v1_pipeline, X, y, grouped_cv, groups=groups)
    v1_grouped.pop("predictions", None)

    joblib.dump(best_estimator, V2_MODEL_PATH)
    log(f"Model v2 disimpan di {V2_MODEL_PATH}")

    oof_predictions = cross_val_predict(best_estimator, X, y, cv=cv, n_jobs=1)
    oof_frame = pd.DataFrame(
        {
            "id": train_df["id"],
            "rating": train_df["rating"],
            "label": y,
            "prediction": oof_predictions,
        }
    )
    oof_frame.to_csv(V2_OOF_PATH, index=False, encoding="utf-8")

    features = top_features(best_estimator)

    v1_reported_cv = None
    if V1_CARD_PATH.exists():
        try:
            v1_card = json.loads(V1_CARD_PATH.read_text(encoding="utf-8"))
            v1_reported_cv = v1_card.get("cv_macro_f1")
        except json.JSONDecodeError:
            v1_reported_cv = None

    results = {
        "experiment": "sentiment_v2",
        "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "protocol": {
            "train_rows": int(len(train_df)),
            "ignored_test_rows": int(ignored_test_rows),
            "test_set_used": False,
            "selection_metric": "macro-F1",
            "cv": f"StratifiedKFold({args.cv}, shuffle=True, random_state={RANDOM_STATE})",
            "grouped_cv": f"StratifiedGroupKFold({args.cv}, shuffle=True, random_state={RANDOM_STATE})",
            "group_key": "content_clean yang dinormalisasi (deteksi duplikat)",
            "duplicate_rows_in_train": duplicate_rows,
            "label_source": "rating_fallback",
        },
        "selected_model": {
            "name": best_name,
            "params": best_summary["best_params"],
            "cv_macro_f1": best_summary["best_cv_macro_f1"],
            "cv_std": best_summary["best_cv_std"],
            "oof_macro_f1": best_summary["oof_macro_f1"],
            "oof_accuracy": best_summary["oof_accuracy"],
            "oof_per_class": best_summary["oof_per_class"],
            "oof_confusion_matrix": best_summary["oof_confusion_matrix"],
            "grouped_cv_macro_f1": grouped["macro_f1"],
            "grouped_cv_per_class": grouped["per_class"],
            "grouped_cv_accuracy": grouped["accuracy"],
        },
        "v1_reference": {
            "params": {
                "tfidf__ngram_range": [1, 2],
                "tfidf__min_df": 5,
                "tfidf__max_features": 5000,
                "clf__C": 0.1,
                "clf__class_weight": "balanced",
            },
            "reported_cv_macro_f1": v1_reported_cv,
            "recomputed_fold_mean_macro_f1": round(float(v1_fold_scores.mean()), 4),
            "recomputed_fold_std": round(float(v1_fold_scores.std()), 4),
            "oof_macro_f1": v1_oof["macro_f1"],
            "oof_accuracy": v1_oof["accuracy"],
            "oof_per_class": v1_oof["per_class"],
            "grouped_cv_macro_f1": v1_grouped["macro_f1"],
            "grouped_cv_per_class": v1_grouped["per_class"],
        },
        "comparison": {
            "delta_cv_vs_v1_reported": round(best_summary["best_cv_macro_f1"] - (v1_reported_cv or 0.0), 4),
            "delta_oof_vs_v1_recomputed": round(
                best_summary["oof_macro_f1"] - v1_oof["macro_f1"], 4
            ),
            "delta_neutral_f1_vs_v1": round(
                best_summary["oof_per_class"]["netral"]["f1"]
                - v1_oof["per_class"]["netral"]["f1"],
                4,
            ),
        },
        "candidates": summaries,
        "top_features": features,
        "notes": [
            "Data uji resmi tidak dipakai; angka di sini adalah CV/OOF pada data latih.",
            "Label tetap berasal dari rating, sehingga plafon kualitas masih ditentukan label.",
            "Grouped CV memberi gambaran performa bila teks duplikat tidak tersebar antar-fold.",
            "Model v2 belum diaktifkan di .env; v1 tetap menjadi model produksi sampai disetujui.",
        ],
    }
    V2_RESULTS_PATH.write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    log(f"Hasil CV disimpan di {V2_RESULTS_PATH}")

    model_card = {
        "name": best_name,
        "version": "v2",
        "trained_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "label_source": "rating_fallback",
        "manual_labeling": False,
        "cohen_kappa": None,
        "inference_input": "text_only",
        "preprocessing": "clean_text (core/preprocess.py)",
        "hyperparameters": best_summary["best_params"],
        "cv_macro_f1": best_summary["best_cv_macro_f1"],
        "cv_macro_f1_std": best_summary["best_cv_std"],
        "cv_accuracy": best_summary["oof_accuracy"],
        "cv_per_class": best_summary["oof_per_class"],
        "cv_confusion_matrix": best_summary["oof_confusion_matrix"],
        "grouped_cv_macro_f1": grouped["macro_f1"],
        "grouped_cv_per_class": grouped["per_class"],
        "dataset": {
            "total_labeled": 6207,
            "train": int(len(train_df)),
            "test": int(ignored_test_rows),
            "distribution_train": {
                k: int(v) for k, v in train_df["label"].value_counts().items()
            },
            "test_used_for_training_or_selection": False,
        },
        "library_versions": library_versions(),
        "candidates": [
            {
                "model": summary["model"],
                "best_params": summary["best_params"],
                "best_cv_macro_f1": summary["best_cv_macro_f1"],
                "best_cv_std": summary["best_cv_std"],
                "oof_macro_f1": summary["oof_macro_f1"],
                "oof_per_class": summary["oof_per_class"],
            }
            for summary in summaries
        ],
        "comparison_to_v1": results["comparison"],
        "v1_reference": results["v1_reference"],
        "status": "cv_only_pending_new_test_set",
        "test_metrics": None,
        "test_set_used": False,
        "test_set_note": (
            "Data uji v1 (1.242 baris) tidak dievaluasi ulang. Model v2 belum memiliki "
            "skor data uji resmi; skor tersebut hanya sah bila diukur pada test set baru "
            "yang disegel setelah perbaikan label."
        ),
        "limitations": [
            "Label masih berasal dari rating, bukan verifikasi manual isi teks.",
            "Cohen's kappa tidak dapat dihitung karena tidak ada label manual.",
            "Kelas netral tetap lemah; rating 3 sering berisi keluhan sehingga definisinya kabur.",
            "Teks duplikat masih ada; grouped CV dilaporkan untuk mengukur dampaknya.",
            "Ulasan sarkastik, campuran, dan sangat pendek tetap sulit.",
            "Model hanya dilatih pada ulasan Access by KAI dalam rentang data terkumpul.",
            "Belum ada skor data uji resmi untuk v2; angka CV tidak boleh disebut skor uji.",
        ],
        "files": {
            "model": "models/sentiment_v2.joblib",
            "results": "artifacts/metrics/v2_cv_results.json",
            "oof_predictions": "artifacts/metrics/v2_oof_predictions.csv",
        },
    }
    V2_CARD_PATH.write_text(
        json.dumps(model_card, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    log(f"Model card v2 disimpan di {V2_CARD_PATH}")

    print("\n=== Ringkasan CV (data latih saja) ===")
    for summary in summaries:
        print(
            f"{summary['model']:32s} CV={summary['best_cv_macro_f1']:.4f} "
            f"(±{summary['best_cv_std']:.4f})  OOF={summary['oof_macro_f1']:.4f}  "
            f"netral F1={summary['oof_per_class']['netral']['f1']:.4f}"
        )
    print(f"\nModel terpilih (CV): {best_name}")
    print(
        f"v1 pembanding: fold mean={v1_fold_scores.mean():.4f}, "
        f"OOF={v1_oof['macro_f1']:.4f}, netral F1={v1_oof['per_class']['netral']['f1']:.4f}"
    )
    print("Data uji TIDAK dipakai. v2 belum diaktifkan di .env.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
