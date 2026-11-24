"""Endpoint status layanan."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.app.config import settings
from backend.app.database import get_db
from backend.app.schemas import HealthResponse

router = APIRouter(prefix="/api", tags=["Kesehatan"])


@router.get("/health", response_model=HealthResponse)
def health(request: Request, db: Session = Depends(get_db)) -> HealthResponse:
    database = "connected"
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        database = "disconnected"

    service = request.app.state.model_service
    return HealthResponse(
        status="ok" if database == "connected" else "degraded",
        app=settings.app_name,
        environment=settings.app_env,
        database=database,
        model_loaded=service.loaded,
        model_version=service.version if service.loaded else None,
        time=datetime.now(timezone.utc),
    )
