"""Titik masuk aplikasi FastAPI."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import SQLAlchemyError

from backend.app.config import settings
from backend.app.database import SessionLocal, engine
from backend.app.errors import register_exception_handlers
from backend.app.routers import auth, health, model, predict, predictions, reviews, stats
from backend.app.services.model_service import SentimentModelService
from backend.app.services.prediction_service import register_model_from_card

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Muat model sekali saat start; jangan gagal bila DB/model belum siap."""
    service = SentimentModelService(settings.model_file, settings.model_card_file)
    service.load()
    app.state.model_service = service

    if not settings.is_test:
        db = SessionLocal()
        try:
            register_model_from_card(db, service)
        except SQLAlchemyError as exc:
            logger.warning("Model belum dapat didaftarkan ke basis data: %s", exc)
        finally:
            db.close()

    yield
    engine.dispose()


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        description=(
            "API analisis sentimen ulasan Access by KAI. "
            "Semua endpoint berada di bawah /api dan mengembalikan JSON."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )

    origins = [origin.strip() for origin in settings.frontend_origin.split(",") if origin.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)

    for module in (health, auth, predict, predictions, reviews, stats, model):
        app.include_router(module.router)

    @app.get("/", tags=["Informasi"])
    def root() -> dict:
        return {
            "app": settings.app_name,
            "docs": "/docs",
            "openapi": "/openapi.json",
            "health": "/api/health",
        }

    return app


app = create_app()
