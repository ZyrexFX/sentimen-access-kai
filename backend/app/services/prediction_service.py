"""Pendaftaran model aktif dan pencatatan prediksi."""

from __future__ import annotations

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from backend.app.config import settings
from backend.app.models import Label, ModelRegistry, Prediction
from backend.app.services.model_service import SentimentModelService


def get_active_model(db: Session) -> ModelRegistry | None:
    return db.scalar(
        select(ModelRegistry)
        .where(ModelRegistry.is_active.is_(True))
        .order_by(ModelRegistry.id.desc())
    )


def _deactivate_all(db: Session) -> None:
    db.execute(update(ModelRegistry).values(is_active=False))


def register_model_from_card(
    db: Session, service: SentimentModelService
) -> ModelRegistry | None:
    """Daftarkan model dari model_card.json bila belum ada (PRD fase 5 aturan 2)."""
    card = service.card
    if not card:
        return None

    name = str(card.get("name", service.name))
    version = str(card.get("version", "v1"))

    existing = db.scalar(
        select(ModelRegistry).where(
            ModelRegistry.name == name, ModelRegistry.version == version
        )
    )
    if existing is None:
        existing = ModelRegistry(
            name=name,
            version=version,
            file_path=settings.model_path,
            metrics_json={
                "cv_macro_f1": card.get("cv_macro_f1"),
                "best_test_metrics": card.get("best_test_metrics"),
            },
            is_active=False,
        )
        db.add(existing)

    _deactivate_all(db)
    existing.is_active = True
    db.commit()
    db.refresh(existing)
    return existing


def ensure_active_model(
    db: Session, service: SentimentModelService
) -> ModelRegistry | None:
    """Ambil model aktif; daftarkan dari model card bila tabel masih kosong."""
    active = get_active_model(db)
    if active is not None:
        return active
    return register_model_from_card(db, service)


def record_prediction(
    db: Session,
    *,
    input_text: str,
    clean_text: str,
    label: str,
    confidence: float,
    model_id: int,
    user_id: int | None,
) -> Prediction:
    prediction = Prediction(
        input_text=input_text,
        clean_text=clean_text,
        label=Label(label),
        confidence=confidence,
        model_id=model_id,
        user_id=user_id,
    )
    db.add(prediction)
    db.commit()
    db.refresh(prediction)
    return prediction
