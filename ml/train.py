"""Melatih dan memilih model sentimen (Fase 3).

Aturan penting:
- Data uji TIDAK disentuh di skrip ini. Skrip hanya memakai data latih.
- Tuning memakai 5-fold stratified cross-validation dengan scoring macro-F1.
- Model terbaik dipilih dari skor CV, bukan dari skor data uji.
- Data uji dievaluasi sekali oleh ml/evaluate.py.

Jalankan:
    python ml\\train.py
    python ml\\train.py --n-jobs 4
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
from sklearn.model_selection import GridSearchCV, StratifiedKFold, train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = PROJECT_ROOT / "data" / "processed" / "reviews_labeled.csv"
SPLIT_PATH = PROJECT_ROOT / "data" / "splits" / "split_ids.csv"
MODELS_DIR = PROJECT_ROOT / "models"
CANDIDATES_DIR = MODELS_DIR / "candidates"
METRICS_DIR = PROJECT_ROOT / "artifacts" / "metrics"
MODEL_CARD_PATH = MODELS_DIR / "model_card.json"
BEST_MODEL_PATH = MODELS_DIR / "sentiment_v1.joblib"

LABELS = ["positif", "netral", "negatif"]
RANDOM_STATE = 42
TEST_SIZE = 0.20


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
        "matplotlib",
        "seaborn",
    ]
    versions = {}
    for package in packages:
        try:
            versions[package] = metadata.version(package)
        except metadata.PackageNotFoundError:
            versions[package] = None
    versions["python"] = sys.version.split()[0]
    return versions


def load_data() -> pd.DataFrame:
    if not DATA_PATH.exists():
        raise SystemExit(f"Data berlabel tidak ditemukan: {DATA_PATH}. Jalankan Fase 2 dulu.")
    df = pd.read_csv(DATA_PATH, dtype={"id": str})
    df = df[df["content_clean"].fillna("").astype(str).str.strip() != ""].copy()
    if not set(LABELS).issubset(set(df["label"].unique())):
        raise SystemExit(f"Label tidak lengkap. Ditemukan: {sorted(df['label'].unique())}")
    log(f"Data berlabel: {len(df)} ulasan")
    log("Distribusi label: " + ", ".join(f"{k}={v}" for k, v in df["label"].value_counts().items()))
    return df


def load_or_create_split(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Bagi data 80/20 berstrata dan simpan id-nya agar bisa dipakai IndoBERT."""
    SPLIT_PATH.parent.mkdir(parents=True, exist_ok=True)
    if SPLIT_PATH.exists():
        existing = pd.read_csv(SPLIT_PATH, dtype={"id": str})
        if set(existing["id"]) == set(df["id"]):
            log(f"Memakai split yang sudah ada: {SPLIT_PATH}")
            train_ids = set(existing.loc[existing["split"] == "train", "id"])
            train_df = df[df["id"].isin(train_ids)].copy()
            test_df = df[~df["id"].isin(train_ids)].copy()
            return train_df, test_df
        log("Split lama tidak cocok dengan data; membuat split baru.")

    train_df, test_df = train_test_split(
        df,
        test_size=TEST_SIZE,
        stratify=df["label"],
        random_state=RANDOM_STATE,
    )
    split = pd.concat(
        [
            train_df.assign(split="train")[["id", "split", "label", "rating"]],
            test_df.assign(split="test")[["id", "split", "label", "rating"]],
        ]
    ).sort_values(["split", "id"])
    split.to_csv(SPLIT_PATH, index=False, encoding="utf-8")
    log(f"Split disimpan di {SPLIT_PATH}")
    return train_df.copy(), test_df.copy()


def build_experiments() -> list[dict]:
    tfidf_grid = {
        "tfidf__ngram_range": [(1, 1), (1, 2)],
        "tfidf__min_df": [2, 3, 5],
        "tfidf__max_features": [5_000, 10_000, 20_000],
    }

    nb_grid = {
        **tfidf_grid,
        "clf__alpha": [0.1, 0.5, 1.0, 1.5, 2.0],
    }
    svm_grid = {
        **tfidf_grid,
        "clf__C": [0.1, 1.0, 10.0],
        "clf__class_weight": [None, "balanced"],
    }
    lr_grid = {
        **svm_grid,
        "clf__max_iter": [1000],
    }

    return [
        {
            "name": "multinomial_nb",
            "pipeline": Pipeline(
                [
                    ("tfidf", TfidfVectorizer()),
                    ("clf", MultinomialNB()),
                ]
            ),
            "param_grid": nb_grid,
            "needs_calibration": False,
        },
        {
            "name": "linear_svc",
            "pipeline": Pipeline(
                [
                    ("tfidf", TfidfVectorizer()),
                    # max_iter dinaikkan dari 1000 agar liblinear tidak gagal konvergen
                    # pada kombinasi class_weight=balanced + C kecil.
                    ("clf", LinearSVC(random_state=RANDOM_STATE, max_iter=5000)),
                ]
            ),
            "param_grid": svm_grid,
            "needs_calibration": True,
        },
        {
            "name": "logistic_regression",
            "pipeline": Pipeline(
                [
                    ("tfidf", TfidfVectorizer()),
                    ("clf", LogisticRegression(random_state=RANDOM_STATE)),
                ]
            ),
            "param_grid": lr_grid,
            "needs_calibration": False,
        },
    ]


def cv_summary(search: GridSearchCV, name: str, fit_seconds: float) -> dict:
    """Ringkas hasil GridSearchCV agar JSON tidak terlalu besar."""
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


def calibrate_linear_svc(pipeline: Pipeline, x_train, y_train) -> tuple[Pipeline, float]:
    """Bungkus LinearSVC dengan CalibratedClassifierCV agar punya predict_proba."""
    classifier = pipeline.named_steps["clf"]
    vectorizer = pipeline.named_steps["tfidf"]
    calibrated = CalibratedClassifierCV(
        estimator=LinearSVC(**classifier.get_params()),
        cv=5,
        method="sigmoid",
    )
    calibrated_pipeline = Pipeline([("tfidf", vectorizer), ("clf", calibrated)])
    start = time.perf_counter()
    calibrated_pipeline.fit(x_train, y_train)
    return calibrated_pipeline, round(time.perf_counter() - start, 2)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Latih tiga model sentimen dan pilih yang terbaik via CV.")
    parser.add_argument("--n-jobs", type=int, default=-1, help="Jumlah proses paralel GridSearchCV (default -1).")
    parser.add_argument("--cv", type=int, default=5, help="Jumlah fold validasi silang (default 5).")
    parser.add_argument("--verbose", type=int, default=1, help="Verbose GridSearchCV (default 1).")
    parser.add_argument("--smoke-test", action="store_true", help="Uji cepat dengan grid kecil (bukan hasil final).")
    args = parser.parse_args(argv)

    df = load_data()
    train_df, test_df = load_or_create_split(df)
    log(f"Data latih: {len(train_df)} | Data uji: {len(test_df)} (data uji tidak dipakai di sini)")
    log("Distribusi latih: " + ", ".join(f"{k}={v}" for k, v in train_df["label"].value_counts().items()))
    log("Distribusi uji  : " + ", ".join(f"{k}={v}" for k, v in test_df["label"].value_counts().items()))

    x_train = train_df["content_clean"].tolist()
    y_train = train_df["label"].tolist()

    experiments = build_experiments()
    if args.smoke_test:
        # Grid kecil untuk memastikan kode berjalan; jangan dipakai untuk hasil final.
        for experiment in experiments:
            experiment["param_grid"] = {
                key: values[:1] for key, values in experiment["param_grid"].items()
            }
        log("MODE SMOKE TEST: grid dipotong, hasil bukan untuk laporan final.")

    CANDIDATES_DIR.mkdir(parents=True, exist_ok=True)
    METRICS_DIR.mkdir(parents=True, exist_ok=True)

    summaries = []
    best_name = None
    best_score = -1.0
    best_summary = None

    for experiment in experiments:
        name = experiment["name"]
        log(f"=== Tuning {name} ===")
        cv = StratifiedKFold(n_splits=args.cv, shuffle=True, random_state=RANDOM_STATE)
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
        search.fit(x_train, y_train)
        fit_seconds = time.perf_counter() - start
        summary = cv_summary(search, name, fit_seconds)

        estimator = search.best_estimator_
        if experiment["needs_calibration"]:
            log(f"Kalibrasi {name} agar menghasilkan probabilitas ...")
            estimator, calibration_seconds = calibrate_linear_svc(estimator, x_train, y_train)
            summary["calibration_seconds"] = calibration_seconds

        joblib.dump(estimator, CANDIDATES_DIR / f"{name}.joblib")
        (METRICS_DIR / f"cv_{name}.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        summaries.append(summary)
        log(f"{name}: CV macro-F1 = {summary['best_cv_macro_f1']} | params = {summary['best_params']}")

        if summary["best_cv_macro_f1"] > best_score:
            best_score = summary["best_cv_macro_f1"]
            best_name = name
            best_summary = summary

    if best_name is None:
        raise SystemExit("Tidak ada model yang berhasil dilatih.")

    log(f"Model terpilih berdasarkan CV: {best_name} (macro-F1={best_score})")
    best_estimator = joblib.load(CANDIDATES_DIR / f"{best_name}.joblib")
    joblib.dump(best_estimator, BEST_MODEL_PATH)
    log(f"Model terbaik disimpan di {BEST_MODEL_PATH}")

    model_card = {
        "name": best_name,
        "version": "v1",
        "trained_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "label_source": "rating_fallback",
        "manual_labeling": False,
        "cohen_kappa": None,
        "hyperparameters": best_summary["best_params"],
        "cv_macro_f1": best_score,
        "dataset": {
            "total_labeled": int(len(df)),
            "train": int(len(train_df)),
            "test": int(len(test_df)),
            "distribution_all": {k: int(v) for k, v in df["label"].value_counts().items()},
            "distribution_train": {k: int(v) for k, v in train_df["label"].value_counts().items()},
            "distribution_test": {k: int(v) for k, v in test_df["label"].value_counts().items()},
        },
        "library_versions": library_versions(),
        "candidates": summaries,
        "status": "trained_pending_test_evaluation",
        "limitations": [
            "Label berasal dari rating, bukan verifikasi manual isi teks.",
            "Cohen's kappa tidak dapat dihitung karena tidak ada label manual.",
            "Ulasan sarkastik dan campuran berpotensi salah label.",
            "Model hanya dilatih pada ulasan Access by KAI dalam rentang data terkumpul.",
        ],
    }
    MODEL_CARD_PATH.write_text(json.dumps(model_card, ensure_ascii=False, indent=2), encoding="utf-8")
    log(f"Model card sementara disimpan di {MODEL_CARD_PATH}")

    print("\n=== Ringkasan CV ===")
    for summary in summaries:
        print(
            f"{summary['model']:22s} macro-F1={summary['best_cv_macro_f1']:.4f} "
            f"(±{summary['best_cv_std']:.4f})  {summary['fit_seconds']:.1f}s"
        )
    print(f"\nModel terpilih (berdasarkan CV): {best_name}")
    print("Langkah berikutnya: python ml\\evaluate.py (evaluasi data uji SEKALI).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
