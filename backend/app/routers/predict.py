"""Prediksi sentimen tunggal dan massal (CSV)."""

from __future__ import annotations

import csv
import io

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.models import Label, Prediction, User
from backend.app.schemas import (
    BatchResponse,
    BatchRowResult,
    PredictRequest,
    PredictResponse,
)
from backend.app.security import TokenPayload, require_admin
from backend.app.services.prediction_service import ensure_active_model

router = APIRouter(prefix="/api", tags=["Prediksi"])

MAX_BATCH_BYTES = 5 * 1024 * 1024
MAX_BATCH_ROWS = 2000
LABELS = ["positif", "netral", "negatif"]


def _service(request: Request):
    service = request.app.state.model_service
    if not service.loaded:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Model belum dimuat. Hubungi administrator.",
        )
    return service


@router.post("/predict", response_model=PredictResponse)
def predict_single(
    payload: PredictRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> PredictResponse:
    service = _service(request)
    model_row = ensure_active_model(db, service)
    if model_row is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Model belum terdaftar di basis data.",
        )

    result = service.predict(payload.text)
    db.add(
        Prediction(
            input_text=payload.text,
            clean_text=result["clean_text"],
            label=Label(result["label"]),
            confidence=result["confidence"],
            model_id=model_row.id,
            user_id=None,
        )
    )
    db.commit()
    return PredictResponse(**result)


@router.post("/predict/batch", response_model=BatchResponse)
async def predict_batch(
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    token: TokenPayload = Depends(require_admin),
) -> BatchResponse:
    service = _service(request)
    user = db.scalar(select(User).where(User.username == token.username))
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Akun pada token tidak ditemukan.",
        )

    raw = await file.read()
    if not raw:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Berkas CSV kosong.",
        )
    if len(raw) > MAX_BATCH_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ukuran berkas maksimal 5 MB.",
        )
    try:
        content = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Berkas harus berenkode UTF-8.",
        ) from None

    reader = csv.DictReader(io.StringIO(content))
    fieldnames = [name.strip() for name in (reader.fieldnames or [])]
    if "text" not in fieldnames:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV wajib memiliki kolom 'text'.",
        )
    reader.fieldnames = fieldnames

    model_row = ensure_active_model(db, service)
    if model_row is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Model belum terdaftar di basis data.",
        )

    results: list[BatchRowResult] = []
    label_counts = {label: 0 for label in LABELS}
    confidences: list[float] = []
    predictions: list[Prediction] = []

    for index, row in enumerate(reader, start=2):  # baris 1 adalah header
        if len(results) >= MAX_BATCH_ROWS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"CSV maksimal {MAX_BATCH_ROWS} baris.",
            )

        values = [(value or "").strip() for value in row.values() if isinstance(value, str)]
        if not any(values):
            continue

        text = (row.get("text") or "").strip()
        if len(text) < 3:
            results.append(
                BatchRowResult(row=index, text=text, error="Teks minimal 3 karakter.")
            )
            continue
        if len(text) > 1000:
            results.append(
                BatchRowResult(row=index, text=text, error="Teks maksimal 1.000 karakter.")
            )
            continue

        prediction = service.predict(text)
        label = prediction["label"]
        label_counts[label] += 1
        confidences.append(prediction["confidence"])
        predictions.append(
            Prediction(
                input_text=text,
                clean_text=prediction["clean_text"],
                label=Label(label),
                confidence=prediction["confidence"],
                model_id=model_row.id,
                user_id=user.id,
            )
        )
        results.append(
            BatchRowResult(
                row=index,
                text=text,
                label=label,
                confidence=prediction["confidence"],
                probabilities=prediction["probabilities"],
                clean_text=prediction["clean_text"],
            )
        )

    if not results:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV tidak berisi data yang dapat diproses.",
        )

    if predictions:
        db.add_all(predictions)
        db.commit()

    processed = sum(label_counts.values())
    return BatchResponse(
        total_rows=len(results),
        processed=processed,
        failed=len(results) - processed,
        label_counts=label_counts,
        average_confidence=round(sum(confidences) / len(confidences), 6)
        if confidences
        else None,
        results=results,
    )
