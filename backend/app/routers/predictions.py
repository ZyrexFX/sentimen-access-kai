"""Riwayat prediksi: daftar dan hapus."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.models import Prediction
from backend.app.schemas import DeleteResponse, PredictionItem, PredictionPage
from backend.app.security import TokenPayload, require_admin

router = APIRouter(prefix="/api", tags=["Riwayat Prediksi"])


@router.get("/predictions", response_model=PredictionPage)
def list_predictions(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: TokenPayload = Depends(require_admin),
) -> PredictionPage:
    total = db.scalar(select(func.count()).select_from(Prediction)) or 0
    items = db.scalars(
        select(Prediction)
        .order_by(Prediction.created_at.desc(), Prediction.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return PredictionPage(
        items=[PredictionItem.model_validate(item) for item in items],
        page=page,
        page_size=page_size,
        total=total,
        total_pages=(total + page_size - 1) // page_size,
    )


@router.delete("/predictions/{prediction_id}", response_model=DeleteResponse)
def delete_prediction(
    prediction_id: int,
    db: Session = Depends(get_db),
    _: TokenPayload = Depends(require_admin),
) -> DeleteResponse:
    prediction = db.get(Prediction, prediction_id)
    if prediction is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Riwayat prediksi tidak ditemukan.",
        )
    db.delete(prediction)
    db.commit()
    return DeleteResponse(deleted=True, id=prediction_id)
