"""Fixture pengujian API dengan SQLite in-memory.

Basis data MySQL baru dipasang pada Fase 5. Untuk Fase 4, tes memakai SQLite
in-memory agar endpoint dapat diuji tanpa MySQL. Model ORM memakai tipe yang
portabel (Enum native, JSON), sehingga perilaku query tetap terwakili.
"""

from __future__ import annotations

import os

# Harus diset sebelum modul backend diimpor.
os.environ["APP_ENV"] = "test"
os.environ["SECRET_KEY"] = "kunci-rahasia-uji-minimal-32-karakter-aman"
os.environ["DATABASE_URL"] = "sqlite+pysqlite:///:memory:"
os.environ["ACCESS_TOKEN_EXPIRE_MINUTES"] = "480"

from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.database import Base, get_db
from backend.app.main import app
from backend.app.models import (
    Label,
    ModelRegistry,
    Review,
    ReviewSource,
    ReviewSplit,
    User,
    UserRole,
)
from backend.app.security import create_access_token, hash_password

ADMIN_PASSWORD = "rahasia123"
ADMIN_HASH = hash_password(ADMIN_PASSWORD)


@pytest.fixture()
def engine():
    test_engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(test_engine)
    yield test_engine
    Base.metadata.drop_all(test_engine)
    test_engine.dispose()


@pytest.fixture()
def session_factory(engine):
    return sessionmaker(
        bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
    )


@pytest.fixture()
def db_session(session_factory):
    session = session_factory()
    yield session
    session.close()


@pytest.fixture()
def seeded(db_session):
    admin = User(
        username="admin", password_hash=ADMIN_HASH, role=UserRole.ADMIN
    )
    regular = User(
        username="biasa", password_hash=ADMIN_HASH, role=UserRole.USER
    )
    model_row = ModelRegistry(
        name="linear_svc",
        version="v1",
        file_path="models/sentiment_v1.joblib",
        metrics_json={"cv_macro_f1": 0.6001},
        is_active=True,
    )
    db_session.add_all([admin, regular, model_row])

    reviews = [
        Review(
            source=ReviewSource.GPLAY,
            source_review_id="r1",
            content="aplikasi bagus dan mudah dipakai",
            content_clean="aplikasi bagus mudah pakai",
            rating=5,
            review_date=datetime(2026, 9, 10, 8, 0),
            app_version="6.19.6",
            label_manual=Label.POSITIF,
            label_pred=Label.POSITIF,
            confidence=0.91,
            split=ReviewSplit.TRAIN,
        ),
        Review(
            source=ReviewSource.GPLAY,
            source_review_id="r2",
            content="aplikasi sering error saat pesan tiket",
            content_clean="aplikasi sering error pesan tiket",
            rating=1,
            review_date=datetime(2026, 9, 20, 9, 30),
            app_version="6.19.6",
            label_manual=Label.NEGATIF,
            label_pred=Label.NEGATIF,
            confidence=0.88,
            split=ReviewSplit.TRAIN,
        ),
        Review(
            source=ReviewSource.GPLAY,
            source_review_id="r3",
            content="aplikasi lambat dan error terus",
            content_clean="aplikasi lambat error terus",
            rating=2,
            review_date=datetime(2026, 10, 5, 10, 0),
            app_version="6.19.5",
            label_pred=Label.NEGATIF,
            confidence=0.77,
            split=ReviewSplit.TEST,
        ),
        Review(
            source=ReviewSource.GPLAY,
            source_review_id="r4",
            content="tolong tambah mode gelap",
            content_clean="tolong tambah mode gelap",
            rating=3,
            review_date=datetime(2026, 10, 20, 11, 15),
            label_pred=Label.NETRAL,
            confidence=0.52,
            split=ReviewSplit.NONE,
        ),
    ]
    db_session.add_all(reviews)
    db_session.commit()
    return {"admin": admin, "user": regular, "model": model_row}


@pytest.fixture()
def client(engine, session_factory):
    def override_get_db():
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def admin_headers():
    token, _ = create_access_token("admin", UserRole.ADMIN)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def user_headers():
    token, _ = create_access_token("biasa", UserRole.USER)
    return {"Authorization": f"Bearer {token}"}
