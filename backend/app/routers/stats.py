"""Statistik ringkasan, tren bulanan, dan kata teratas."""

from __future__ import annotations

from collections import Counter
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.models import Label, Review
from backend.app.schemas import (
    SummaryResponse,
    TopWord,
    TopWordsResponse,
    TrendPoint,
    TrendResponse,
)
from backend.app.security import TokenPayload, require_admin

router = APIRouter(prefix="/api/stats", tags=["Statistik"])

LABELS = ["positif", "netral", "negatif"]
effective_label = func.coalesce(Review.label_manual, Review.label_pred)


@router.get("/summary", response_model=SummaryResponse)
def summary(
    db: Session = Depends(get_db),
    _: TokenPayload = Depends(require_admin),
) -> SummaryResponse:
    total_reviews = db.scalar(select(func.count()).select_from(Review)) or 0
    rows = db.execute(
        select(effective_label, func.count())
        .select_from(Review)
        .where(effective_label.is_not(None))
        .group_by(effective_label)
    ).all()

    label_counts = {label: 0 for label in LABELS}
    for label_value, count in rows:
        key = label_value.value if isinstance(label_value, Label) else str(label_value)
        if key in label_counts:
            label_counts[key] = int(count)

    labeled_total = sum(label_counts.values())
    percentages = {
        label: (round(count / labeled_total * 100, 2) if labeled_total else 0.0)
        for label, count in label_counts.items()
    }
    average_rating = db.scalar(select(func.avg(Review.rating)))

    return SummaryResponse(
        total_reviews=total_reviews,
        label_counts=label_counts,
        label_percentages=percentages,
        average_rating=round(float(average_rating), 2) if average_rating is not None else None,
    )


@router.get("/trend", response_model=TrendResponse)
def trend(
    granularity: Literal["month"] = Query("month"),
    db: Session = Depends(get_db),
    _: TokenPayload = Depends(require_admin),
) -> TrendResponse:
    rows = db.execute(
        select(Review.review_date, effective_label)
        .where(Review.review_date.is_not(None), effective_label.is_not(None))
    ).all()

    buckets: dict[str, dict[str, int]] = {}
    for review_date, label_value in rows:
        period = review_date.strftime("%Y-%m")
        bucket = buckets.setdefault(
            period, {"positif": 0, "netral": 0, "negatif": 0, "total": 0}
        )
        key = label_value.value if isinstance(label_value, Label) else str(label_value)
        if key in ("positif", "netral", "negatif"):
            bucket[key] += 1
            bucket["total"] += 1

    points = [
        TrendPoint(period=period, **buckets[period]) for period in sorted(buckets)
    ]
    return TrendResponse(granularity=granularity, points=points)


@router.get("/top-words", response_model=TopWordsResponse)
def top_words(
    label: Literal["positif", "netral", "negatif"] = Query(...),
    n: int = Query(15, ge=1, le=100),
    db: Session = Depends(get_db),
    _: TokenPayload = Depends(require_admin),
) -> TopWordsResponse:
    selected = Label(label)
    texts = db.scalars(
        select(Review.content_clean).where(
            effective_label == selected,
            Review.content_clean.is_not(None),
            Review.content_clean != "",
        )
    ).all()

    counter: Counter[str] = Counter()
    for text in texts:
        counter.update(token for token in str(text).split() if len(token) > 1)

    return TopWordsResponse(
        label=label,
        total_reviews=len(texts),
        words=[TopWord(word=word, count=count) for word, count in counter.most_common(n)],
    )
