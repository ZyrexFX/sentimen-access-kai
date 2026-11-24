"""Layanan pemuatan model dan prediksi sentimen."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import joblib

from core.preprocess import clean_text

logger = logging.getLogger(__name__)

LABELS = ["positif", "netral", "negatif"]


class SentimentModelService:
    """Memuat pipeline sekali dan melayani prediksi.

    Model dimuat pada lifespan aplikasi, bukan pada setiap permintaan.
    """

    def __init__(self, model_path: Path, card_path: Path) -> None:
        self.model_path = model_path
        self.card_path = card_path
        self.pipeline: Any | None = None
        self.card: dict | None = None
        self.load_error: str | None = None

    # --- status ---------------------------------------------------------

    @property
    def loaded(self) -> bool:
        return self.pipeline is not None

    @property
    def name(self) -> str:
        if self.card and self.card.get("name"):
            return str(self.card["name"])
        return "unknown"

    @property
    def version(self) -> str:
        if self.card and self.card.get("version"):
            return f"{self.name}-{self.card['version']}"
        return "unknown"

    # --- pemuatan -------------------------------------------------------

    def load(self) -> bool:
        self.load_error = None
        if not self.model_path.exists():
            self.load_error = f"Berkas model tidak ditemukan: {self.model_path}"
            logger.warning(self.load_error)
            return False
        try:
            self.pipeline = joblib.load(self.model_path)
        except Exception as exc:  # noqa: BLE001 - kegagalan apa pun harus dilaporkan
            self.load_error = f"Gagal memuat model: {exc}"
            logger.exception(self.load_error)
            return False

        if self.card_path.exists():
            try:
                self.card = json.loads(self.card_path.read_text(encoding="utf-8"))
            except Exception as exc:  # noqa: BLE001
                logger.warning("Gagal membaca model card: %s", exc)
                self.card = None
        else:
            logger.warning("Model card tidak ditemukan: %s", self.card_path)
            self.card = None

        logger.info("Model dimuat: %s (%s)", self.name, self.version)
        return True

    # --- prediksi -------------------------------------------------------

    def predict(self, text: str) -> dict:
        if self.pipeline is None:
            raise RuntimeError("Model belum dimuat.")

        cleaned = clean_text(text)
        mapping = self._raw_probabilities(cleaned)
        best_label = max(mapping, key=lambda label: mapping[label])
        probabilities = {
            label: round(float(mapping.get(label, 0.0)), 6) for label in LABELS
        }
        return {
            "label": best_label,
            "confidence": round(float(mapping[best_label]), 6),
            "probabilities": probabilities,
            "clean_text": cleaned,
            "model_version": self.version,
        }

    def _raw_probabilities(self, cleaned: str) -> dict[str, float]:
        assert self.pipeline is not None
        classes = [str(item) for item in self.pipeline.classes_]

        if hasattr(self.pipeline, "predict_proba"):
            values = self.pipeline.predict_proba([cleaned])[0]
            return {label: float(value) for label, value in zip(classes, values)}

        # Cadangan bila model tidak punya predict_proba: softmax atas
        # decision_function. Tidak dipakai model terpilih saat ini.
        scores = self.pipeline.decision_function([cleaned])
        scores = scores[0] if hasattr(scores[0], "__len__") else scores
        if isinstance(scores, (int, float)):
            positive = 1.0 / (1.0 + pow(2.718281828, -float(scores)))
            return {classes[0]: 1.0 - positive, classes[-1]: positive}
        exps = [pow(2.718281828, float(score)) for score in scores]
        total = sum(exps) or 1.0
        return {label: value / total for label, value in zip(classes, exps)}


def model_info_payload(service: SentimentModelService, active_in_db: bool) -> dict:
    """Bentuk data untuk GET /api/model/info."""
    card = service.card or {}
    return {
        "model_name": card.get("name", service.name),
        "version": card.get("version", "unknown"),
        "trained_at": card.get("trained_at"),
        "label_source": card.get("label_source"),
        "manual_labeling": card.get("manual_labeling"),
        "cohen_kappa": card.get("cohen_kappa"),
        "hyperparameters": card.get("hyperparameters", {}),
        "cv_macro_f1": card.get("cv_macro_f1"),
        "dataset": card.get("dataset", {}),
        "test_metrics": card.get("test_metrics", {}),
        "limitations": card.get("limitations", []),
        "files": {
            "model": str(service.model_path),
            "model_card": str(service.card_path),
            "comparison": card.get("comparison_file"),
            "error_analysis": card.get("error_analysis_file"),
            "top_features": card.get("top_features_file"),
        },
        "active_in_db": active_in_db,
        "model_loaded": service.loaded,
    }
