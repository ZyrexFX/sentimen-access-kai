"""Informasi model aktif dan metriknya."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.schemas import ModelInfoResponse
from backend.app.security import TokenPayload, require_admin
from backend.app.services.model_service import model_info_payload
from backend.app.services.prediction_service import get_active_model

router = APIRouter(prefix="/api/model", tags=["Model"])


@router.get("/info", response_model=ModelInfoResponse)
def model_info(
    request: Request,
    db: Session = Depends(get_db),
    _: TokenPayload = Depends(require_admin),
) -> ModelInfoResponse:
    service = request.app.state.model_service
    active = get_active_model(db)
    payload = model_info_payload(service, active_in_db=active is not None)
    return ModelInfoResponse(**payload)
