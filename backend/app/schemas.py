"""Skema Pydantic untuk validasi masukan dan bentuk keluaran API."""

from __future__ import annotations

import enum
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class SentimentLabel(str, enum.Enum):
    """Enum label sentimen untuk validasi dan dokumentasi OpenAPI."""

    POSITIF = "positif"
    NETRAL = "netral"
    NEGATIF = "negatif"


class ApiModel(BaseModel):
    model_config = ConfigDict(protected_namespaces=(), from_attributes=True)


# --- Autentikasi ---------------------------------------------------------


class LoginRequest(ApiModel):
    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(ApiModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    username: str
    role: str


# --- Prediksi ------------------------------------------------------------


class PredictRequest(ApiModel):
    text: str

    @field_validator("text")
    @classmethod
    def validate_text(cls, value: str) -> str:
        text = value.strip()
        if len(text) < 3:
            raise ValueError("Teks minimal 3 karakter.")
        if len(text) > 1000:
            raise ValueError("Teks maksimal 1.000 karakter.")
        return text


class PredictResponse(ApiModel):
    label: SentimentLabel
    confidence: float
    probabilities: dict[str, float]
    clean_text: str
    model_version: str


class BatchRowResult(ApiModel):
    row: int
    text: str
    label: SentimentLabel | None = None
    confidence: float | None = None
    probabilities: dict[str, float] | None = None
    clean_text: str | None = None
    error: str | None = None


class BatchResponse(ApiModel):
    total_rows: int
    processed: int
    failed: int
    label_counts: dict[str, int]
    average_confidence: float | None
    results: list[BatchRowResult]


# --- Riwayat prediksi ----------------------------------------------------


class PredictionItem(ApiModel):
    id: int
    input_text: str
    clean_text: str | None
    label: SentimentLabel
    confidence: float
    model_id: int
    user_id: int | None
    created_at: datetime


class PredictionPage(ApiModel):
    items: list[PredictionItem]
    page: int
    page_size: int
    total: int
    total_pages: int


class DeleteResponse(ApiModel):
    deleted: bool
    id: int


# --- Ulasan --------------------------------------------------------------


class ReviewItem(ApiModel):
    id: int
    source: str
    source_review_id: str
    content: str
    content_clean: str | None
    rating: int | None
    review_date: datetime | None
    app_version: str | None
    label_manual: SentimentLabel | None
    label_pred: SentimentLabel | None
    confidence: float | None
    split: str


class ReviewPage(ApiModel):
    items: list[ReviewItem]
    page: int
    page_size: int
    total: int
    total_pages: int


class ImportResponse(ApiModel):
    inserted: int
    skipped_duplicates: int
    skipped_invalid: int
    errors: list[str]


# --- Statistik -----------------------------------------------------------


class SummaryResponse(ApiModel):
    total_reviews: int
    label_counts: dict[str, int]
    label_percentages: dict[str, float]
    average_rating: float | None


class TrendPoint(ApiModel):
    period: str
    positif: int
    netral: int
    negatif: int
    total: int


class TrendResponse(ApiModel):
    granularity: str
    points: list[TrendPoint]


class TopWord(ApiModel):
    word: str
    count: int


class TopWordsResponse(ApiModel):
    label: SentimentLabel
    total_reviews: int
    words: list[TopWord]


# --- Info model ----------------------------------------------------------


class ModelInfoResponse(ApiModel):
    model_name: str
    version: str
    trained_at: str | None
    label_source: str | None
    manual_labeling: bool | None
    cohen_kappa: float | None
    hyperparameters: dict
    cv_macro_f1: float | None
    dataset: dict
    test_metrics: dict
    limitations: list[str]
    files: dict
    active_in_db: bool
    model_loaded: bool


# --- Kesehatan layanan ---------------------------------------------------


class HealthResponse(ApiModel):
    status: str
    app: str
    environment: str
    database: str
    model_loaded: bool
    model_version: str | None
    time: datetime
