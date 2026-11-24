"""Model ORM untuk empat tabel: users, models, reviews, predictions."""

from __future__ import annotations

import enum
from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database import Base


class Label(str, enum.Enum):
    POSITIF = "positif"
    NETRAL = "netral"
    NEGATIF = "negatif"


class UserRole(str, enum.Enum):
    ADMIN = "admin"
    USER = "user"


class ReviewSource(str, enum.Enum):
    GPLAY = "gplay"
    APPSTORE = "appstore"


class ReviewSplit(str, enum.Enum):
    TRAIN = "train"
    TEST = "test"
    NONE = "none"


def enum_type(enum_class, name: str) -> Enum:
    """Enum native di MySQL, VARCHAR + CHECK di SQLite.

    `values_callable` memastikan yang tersimpan adalah nilai huruf kecil
    ("positif"), bukan nama anggota ("POSITIF").
    """
    return Enum(
        enum_class,
        name=name,
        values_callable=lambda members: [member.value for member in members],
        native_enum=True,
    )


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        enum_type(UserRole, "user_role"), nullable=False, default=UserRole.USER
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now, server_default=func.now()
    )

    predictions: Mapped[list["Prediction"]] = relationship(back_populates="user")


class ModelRegistry(Base):
    __tablename__ = "models"
    __table_args__ = (
        UniqueConstraint("name", "version", name="uq_models_name_version"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    version: Mapped[str] = mapped_column(String(30), nullable=False)
    file_path: Mapped[str] = mapped_column(String(255), nullable=False)
    metrics_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now, server_default=func.now()
    )

    reviews: Mapped[list["Review"]] = relationship(back_populates="model")
    predictions: Mapped[list["Prediction"]] = relationship(back_populates="model")


class Review(Base):
    __tablename__ = "reviews"
    __table_args__ = (
        Index("idx_reviews_date", "review_date"),
        Index("idx_reviews_pred", "label_pred"),
        CheckConstraint(
            "rating IS NULL OR (rating >= 1 AND rating <= 5)",
            name="chk_reviews_rating",
        ),
        CheckConstraint(
            "confidence IS NULL OR (confidence >= 0 AND confidence <= 1)",
            name="chk_reviews_confidence",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source: Mapped[ReviewSource] = mapped_column(
        enum_type(ReviewSource, "review_source"), nullable=False, default=ReviewSource.GPLAY
    )
    source_review_id: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    content_clean: Mapped[str | None] = mapped_column(Text, nullable=True)
    rating: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    review_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    app_version: Mapped[str | None] = mapped_column(String(30), nullable=True)
    label_manual: Mapped[Label | None] = mapped_column(
        enum_type(Label, "sentiment_label"), nullable=True
    )
    label_pred: Mapped[Label | None] = mapped_column(
        enum_type(Label, "sentiment_label"), nullable=True
    )
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    model_id: Mapped[int | None] = mapped_column(ForeignKey("models.id"), nullable=True)
    split: Mapped[ReviewSplit] = mapped_column(
        enum_type(ReviewSplit, "review_split"), nullable=False, default=ReviewSplit.NONE
    )

    model: Mapped[ModelRegistry | None] = relationship(back_populates="reviews")


class Prediction(Base):
    __tablename__ = "predictions"
    __table_args__ = (
        Index("idx_predictions_created", "created_at"),
        CheckConstraint(
            "confidence >= 0 AND confidence <= 1",
            name="chk_predictions_confidence",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    input_text: Mapped[str] = mapped_column(Text, nullable=False)
    clean_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    label: Mapped[Label] = mapped_column(enum_type(Label, "sentiment_label"), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    model_id: Mapped[int] = mapped_column(ForeignKey("models.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now, server_default=func.now()
    )

    user: Mapped[User | None] = relationship(back_populates="predictions")
    model: Mapped[ModelRegistry] = relationship(back_populates="predictions")
