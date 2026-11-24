"""Koneksi SQLAlchemy dan sesi basis data."""

from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from backend.app.config import settings


class Base(DeclarativeBase):
    """Kelas dasar seluruh model ORM."""


def _engine_kwargs() -> dict:
    kwargs: dict = {"pool_pre_ping": True, "future": True}
    if settings.sqlalchemy_url.startswith("sqlite"):
        # SQLite dipakai pada pengujian; sesi dipakai lintas thread TestClient.
        kwargs["connect_args"] = {"check_same_thread": False}
    else:
        kwargs["connect_args"] = {"connect_timeout": 5}
        kwargs["pool_recycle"] = 3600
    return kwargs


engine = create_engine(settings.sqlalchemy_url, **_engine_kwargs())
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    """Dependency FastAPI: satu sesi per permintaan, selalu ditutup."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
