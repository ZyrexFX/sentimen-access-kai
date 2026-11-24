"""Evaluasi akhir model pada data uji — HANYA SEKALI.

Skrip ini memuat model yang sudah dilatih `ml/train.py`, mengevaluasi ketiga model
pada data uji, lalu menyimpan metrik, confusion matrix, analisis kesalahan, dan
model card final.

Jalankan:
    python ml\\evaluate.py

Jika sudah pernah dijalankan, skrip menolak kecuali `--force` (yang akan melanggar
aturan PRD: data uji hanya sekali).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.preprocess import NEGATION_WORDS

DATA_PATH = PROJECT_ROOT / "data" / "processed" / "reviews_labeled.csv"
SPLIT_PATH = PROJECT_ROOT / "data" / "splits" / "split_ids.csv"
MODELS_DIR = PROJECT_ROOT / "models"
CANDIDATES_DIR = MODELS_DIR / "candidates"
MODEL_CARD_PATH = MODELS_DIR / "model_card.json"
METRICS_DIR = PROJECT_ROOT / "artifacts" / "metrics"
FIGURES_DIR = PROJECT_ROOT / "artifacts" / "figures"
DOCS_FIGURES_DIR = PROJECT_ROOT / "docs" / "figures"
GUARD_PATH = METRICS_DIR / "final_evaluation_done.json"

LABELS = ["positif", "netral", "negatif"]
MODEL_NAMES = ["multinomial_nb", "linear_svc", "logistic_regression"]
MODEL_LABELS = {
    "multinomial_nb": "Multinomial Naive Bayes",
    "linear_svc": "LinearSVC",
    "logistic_regression": "Logistic Regression",
}

POSITIVE_CUES = {"bagus", "baik", "mudah", "cepat", "bantu", "puas", "mantap", "keren", "nyaman", "suka"}
NEGATIVE_CUES = {
    "error", "lambat", "susah", "gagal", "jelek", "parah", "tidak_bisa", "tidak_ada",
    "batal", "buruk", "kecewa", "ribet", "lemot",
}


def log(message: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def load_test_data() -> pd.DataFrame:
    if not DATA_PATH.exists() or not SPLIT_PATH.exists():
        raise SystemExit("Data berlabel atau split tidak ditemukan. Jalankan Fase 2 dan ml/train.py dulu.")
    df = pd.read_csv(DATA_PATH, dtype={"id": str})
    split = pd.read_csv(SPLIT_PATH, dtype={"id": str})
    test_ids = set(split.loc[split["split"] == "test", "id"])
    test = df[df["id"].isin(test_ids)].copy().reset_index(drop=True)
    if test.empty:
        raise SystemExit("Data uji kosong. Periksa data/splits/split_ids.csv.")
    log(f"Data uji: {len(test)} ulasan")
    return test


def evaluate_model(name: str, model, test: pd.DataFrame) -> dict:
    x_test = test["content_clean"].tolist()
    y_true = test["label"].tolist()

    start = time.perf_counter()
    y_pred = model.predict(x_test)
    predict_seconds = time.perf_counter() - start

    confidence = None
    if hasattr(model, "predict_proba"):
        probabilities = model.predict_proba(x_test)
        confidence = probabilities.max(axis=1).tolist()

    report = classification_report(
        y_true, y_pred, labels=LABELS, output_dict=True, zero_division=0
    )
    matrix = confusion_matrix(y_true, y_pred, labels=LABELS)

    metrics = {
        "model": name,
        "model_label": MODEL_LABELS.get(name, name),
        "n_test": int(len(test)),
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision_macro": round(float(precision_score(y_true, y_pred, average="macro", zero_division=0)), 4),
        "recall_macro": round(float(recall_score(y_true, y_pred, average="macro", zero_division=0)), 4),
        "f1_macro": round(float(f1_score(y_true, y_pred, average="macro", zero_division=0)), 4),
        "f1_weighted": round(float(f1_score(y_true, y_pred, average="weighted", zero_division=0)), 4),
        "per_class": {
            label: {
                "precision": round(float(report[label]["precision"]), 4),
                "recall": round(float(report[label]["recall"]), 4),
                "f1": round(float(report[label]["f1-score"]), 4),
                "support": int(report[label]["support"]),
            }
            for label in LABELS
        },
        "confusion_matrix": matrix.tolist(),
        "confusion_matrix_labels": LABELS,
        "predict_seconds": round(float(predict_seconds), 4),
        "predict_ms_per_review": round(float(predict_seconds) / len(test) * 1000, 4),
        "has_probability": bool(confidence is not None),
    }
    return {"metrics": metrics, "y_pred": y_pred, "confidence": confidence}


def plot_confusion_matrix(name: str, matrix: np.ndarray) -> Path:
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    DOCS_FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(5.6, 4.8))
    image = ax.imshow(matrix, cmap="Blues")
    ax.set_xticks(range(len(LABELS)))
    ax.set_yticks(range(len(LABELS)))
    ax.set_xticklabels(LABELS)
    ax.set_yticklabels(LABELS)
    ax.set_xlabel("Prediksi")
    ax.set_ylabel("Label sebenarnya")
    ax.set_title(f"Confusion Matrix — {MODEL_LABELS.get(name, name)}")
    for i in range(matrix.shape[0]):
        for j in range(matrix.shape[1]):
            value = int(matrix[i, j])
            color = "white" if value > matrix.max() * 0.55 else "black"
            ax.text(j, i, str(value), ha="center", va="center", color=color, fontsize=10)
    fig.colorbar(image, ax=ax, fraction=0.046, pad=0.04)
    fig.tight_layout()
    path = FIGURES_DIR / f"confusion_matrix_{name}.png"
    fig.savefig(path, dpi=150)
    fig.savefig(DOCS_FIGURES_DIR / f"fig-02_confusion-{name.replace('_', '-')}.png", dpi=150)
    plt.close(fig)
    return path


def plot_comparison(all_metrics: dict[str, dict]) -> Path:
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    DOCS_FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    metric_names = ["accuracy", "f1_macro", "f1_weighted"]
    metric_labels = ["Akurasi", "Macro-F1", "Weighted-F1"]
    names = list(all_metrics.keys())
    x = np.arange(len(names))
    width = 0.26

    fig, ax = plt.subplots(figsize=(8, 4.8))
    for offset, (metric, label) in enumerate(zip(metric_names, metric_labels)):
        values = [all_metrics[name][metric] for name in names]
        bars = ax.bar(x + (offset - 1) * width, values, width, label=label)
        for bar, value in zip(bars, values):
            ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.01,
                    f"{value:.3f}", ha="center", va="bottom", fontsize=7)
    ax.set_xticks(x)
    ax.set_xticklabels([MODEL_LABELS.get(name, name) for name in names], fontsize=9)
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("Skor")
    ax.set_title("Perbandingan Metrik Model pada Data Uji")
    ax.legend(loc="lower right", fontsize=8)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    path = FIGURES_DIR / "perbandingan_metrik_model.png"
    fig.savefig(path, dpi=150)
    fig.savefig(DOCS_FIGURES_DIR / "fig-03_perbandingan-metrik-model.png", dpi=150)
    plt.close(fig)
    return path


def guess_cause(text: str) -> str:
    """Dugaan penyebab kesalahan berdasarkan aturan sederhana (bukan opini manual)."""
    tokens = str(text).split()
    if any(token in NEGATION_WORDS or token.startswith(tuple(f"{w}_" for w in NEGATION_WORDS)) for token in tokens):
        return "mengandung negasi"
    has_pos = any(token in POSITIVE_CUES for token in tokens)
    has_neg = any(token in NEGATIVE_CUES for token in tokens)
    if has_pos and has_neg:
        return "kemungkinan sarkasme / ulasan campuran"
    if len(tokens) <= 8:
        return "ulasan singkat"
    if has_pos != has_neg:
        return "label rating tidak sesuai isi teks"
    return "ambiguitas bahasa"


def analyse_errors(name: str, test: pd.DataFrame, y_pred: list[str], confidence: list[float] | None) -> pd.DataFrame:
    errors = test.copy()
    errors["pred_label"] = y_pred
    errors["confidence"] = confidence if confidence is not None else np.nan
    errors = errors[errors["label"] != errors["pred_label"]].copy()
    errors["dugaan_penyebab"] = errors["content_clean"].apply(guess_cause)
    errors = errors.sort_values("confidence", ascending=False, na_position="last")
    output = errors[
        ["id", "content", "content_clean", "label", "pred_label", "confidence", "dugaan_penyebab"]
    ].rename(columns={"label": "true_label"})
    path = METRICS_DIR / f"error_analysis_{name}.csv"
    output.to_csv(path, index=False, encoding="utf-8")
    log(f"Analisis kesalahan disimpan di {path} ({len(output)} kesalahan)")
    return output


def extract_top_features(model, top_n: int = 20) -> dict:
    """Ambil fitur paling berpengaruh per kelas dari koefisien atau log-probabilitas."""
    classifier = model.named_steps["clf"]
    vectorizer = model.named_steps["tfidf"]
    feature_names = np.array(vectorizer.get_feature_names_out())
    classes = list(model.classes_)

    weights = None
    if hasattr(classifier, "coef_"):
        weights = classifier.coef_
    elif hasattr(classifier, "calibrated_classifiers_"):
        coefs = []
        for item in classifier.calibrated_classifiers_:
            estimator = getattr(item, "estimator", None)
            if estimator is not None and hasattr(estimator, "coef_"):
                coefs.append(np.asarray(estimator.coef_))
        if coefs:
            if len(coefs) == len(classes) and all(coef.shape[0] == 1 for coef in coefs):
                # CalibratedClassifierCV multikelas: satu estimator biner per kelas.
                weights = np.vstack([coef[0] for coef in coefs])
            elif all(coef.shape[0] == len(classes) for coef in coefs):
                weights = np.mean(coefs, axis=0)
            else:
                weights = np.vstack(coefs)
    elif hasattr(classifier, "feature_log_prob_"):
        weights = classifier.feature_log_prob_

    if weights is None:
        return {}

    if weights.ndim == 1:
        weights = np.vstack([-weights, weights])
    if weights.shape[0] != len(classes):
        log(f"Peringatan: bentuk koefisien {weights.shape} tidak cocok dengan {len(classes)} kelas; fitur dilewati.")
        return {}

    result = {}
    for index, label in enumerate(classes):
        row = weights[index]
        top_indices = np.argsort(row)[-top_n:][::-1]
        result[label] = [
            {"feature": str(feature_names[i]), "weight": round(float(row[i]), 6)}
            for i in top_indices
        ]
    return result


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Evaluasi akhir model pada data uji (sekali saja).")
    parser.add_argument("--force", action="store_true", help="Paksa evaluasi ulang (melanggar aturan PRD).")
    args = parser.parse_args(argv)

    METRICS_DIR.mkdir(parents=True, exist_ok=True)
    if GUARD_PATH.exists() and not args.force:
        raise SystemExit(
            f"Evaluasi akhir sudah pernah dijalankan ({GUARD_PATH}).\n"
            "PRD melarang mengevaluasi data uji lebih dari sekali. "
            "Gunakan --force hanya jika Anda benar-benar memahami konsekuensinya."
        )

    if not MODEL_CARD_PATH.exists():
        raise SystemExit("model_card.json tidak ditemukan. Jalankan ml/train.py dulu.")
    model_card = json.loads(MODEL_CARD_PATH.read_text(encoding="utf-8"))
    best_name = model_card["name"]
    log(f"Model terpilih berdasarkan CV: {best_name}")

    test = load_test_data()
    results = {}
    predictions = {}

    for name in MODEL_NAMES:
        path = CANDIDATES_DIR / f"{name}.joblib"
        if not path.exists():
            raise SystemExit(f"Model kandidat tidak ditemukan: {path}. Jalankan ml/train.py.")
        log(f"Mengevaluasi {MODEL_LABELS.get(name, name)} ...")
        model = joblib.load(path)
        evaluation = evaluate_model(name, model, test)
        results[name] = evaluation["metrics"]
        predictions[name] = evaluation
        (METRICS_DIR / f"{name}.json").write_text(
            json.dumps(evaluation["metrics"], ensure_ascii=False, indent=2), encoding="utf-8"
        )
        plot_confusion_matrix(name, np.array(evaluation["metrics"]["confusion_matrix"]))
        log(
            f"  accuracy={evaluation['metrics']['accuracy']:.4f} "
            f"macro-F1={evaluation['metrics']['f1_macro']:.4f} "
            f"weighted-F1={evaluation['metrics']['f1_weighted']:.4f}"
        )

    # Tambahkan waktu latih dari model card.
    train_seconds = {
        item["model"]: item["fit_seconds"] for item in model_card.get("candidates", [])
    }
    for name, metrics in results.items():
        metrics["fit_seconds"] = train_seconds.get(name)
        metrics["calibration_seconds"] = next(
            (item.get("calibration_seconds") for item in model_card.get("candidates", []) if item["model"] == name),
            None,
        )

    comparison_path = plot_comparison(results)
    comparison = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "best_model_by_cv": best_name,
        "test_size": int(len(test)),
        "models": results,
        "figures": {
            "comparison": str(comparison_path.relative_to(PROJECT_ROOT)),
            **{
                name: f"artifacts/figures/confusion_matrix_{name}.png"
                for name in results
            },
        },
    }
    (METRICS_DIR / "model_comparison.json").write_text(
        json.dumps(comparison, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    pd.DataFrame(
        [
            {
                "model": name,
                "accuracy": metrics["accuracy"],
                "precision_macro": metrics["precision_macro"],
                "recall_macro": metrics["recall_macro"],
                "f1_macro": metrics["f1_macro"],
                "f1_weighted": metrics["f1_weighted"],
                "fit_seconds": metrics["fit_seconds"],
                "predict_seconds": metrics["predict_seconds"],
                "predict_ms_per_review": metrics["predict_ms_per_review"],
            }
            for name, metrics in results.items()
        ]
    ).to_csv(METRICS_DIR / "model_comparison.csv", index=False, encoding="utf-8")

    # Analisis kesalahan model terbaik.
    best_result = predictions[best_name]
    errors = analyse_errors(best_name, test, best_result["y_pred"], best_result["confidence"])

    # Fitur paling berpengaruh model terbaik.
    best_model = joblib.load(MODELS_DIR / "sentiment_v1.joblib")
    top_features = extract_top_features(best_model)
    (METRICS_DIR / "top_features.json").write_text(
        json.dumps(top_features, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    if top_features:
        rows = []
        for label, features in top_features.items():
            for rank, item in enumerate(features, 1):
                rows.append({"label": label, "rank": rank, "feature": item["feature"], "weight": item["weight"]})
        pd.DataFrame(rows).to_csv(METRICS_DIR / "top_features.csv", index=False, encoding="utf-8")

    # Perbarui model card dengan hasil evaluasi akhir.
    model_card["status"] = "evaluated"
    model_card["evaluated_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    model_card["selected_by"] = "cv_macro_f1"
    model_card["test_metrics"] = results
    model_card["best_test_metrics"] = results[best_name]
    model_card["comparison_file"] = "artifacts/metrics/model_comparison.json"
    model_card["error_analysis_file"] = f"artifacts/metrics/error_analysis_{best_name}.csv"
    model_card["top_features_file"] = "artifacts/metrics/top_features.json" if top_features else None
    model_card["figures"] = comparison["figures"]
    MODEL_CARD_PATH.write_text(json.dumps(model_card, ensure_ascii=False, indent=2), encoding="utf-8")
    log(f"Model card final disimpan di {MODEL_CARD_PATH}")

    guard = {
        "evaluated_at": model_card["evaluated_at"],
        "test_size": int(len(test)),
        "best_model": best_name,
        "note": "Data uji hanya boleh dievaluasi sekali sesuai PRD.",
    }
    GUARD_PATH.write_text(json.dumps(guard, ensure_ascii=False, indent=2), encoding="utf-8")
    log(f"Guard evaluasi ditulis di {GUARD_PATH}")

    print("\n=== Hasil evaluasi data uji ===")
    header = f"{'Model':24s} {'Akurasi':>8s} {'Macro-F1':>9s} {'Weighted-F1':>11s}"
    print(header)
    print("-" * len(header))
    for name, metrics in results.items():
        print(
            f"{MODEL_LABELS.get(name, name):24s} {metrics['accuracy']:8.4f} "
            f"{metrics['f1_macro']:9.4f} {metrics['f1_weighted']:11.4f}"
        )
    print(f"\nModel terbaik berdasarkan CV: {best_name}")
    print(f"Kesalahan model terbaik: {len(errors)} dari {len(test)} ulasan uji")
    return 0


if __name__ == "__main__":
    sys.exit(main())
