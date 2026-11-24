"""Daftar ulasan dan impor CSV ulasan berlabel."""

from __future__ import annotations

import csv
import io
from datetime import date, datetime, time, timezone

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.models import Label, Review, ReviewSource, ReviewSplit
from backend.app.schemas import ImportResponse, ReviewItem, ReviewPage
from backend.app.security import TokenPayload, require_admin
from core.preprocess import clean_text

router = APIRouter(prefix="/api", tags=["Ulasan"])

MAX_IMPORT_BYTES = 10 * 1024 * 1024
MAX_IMPORT_ROWS = 10_000
MAX_ERROR_MESSAGES = 20
LABELS = {"positif", "netral", "negatif"}


def _parse_datetime(value: str) -> datetime | None:
    text = (value or "").strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        parsed = None
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%d/%m/%Y"):
            try:
                parsed = datetime.strptime(text, fmt)
                break
            except ValueError:
                continue
        if parsed is None:
            raise ValueError("format tanggal tidak dikenali") from None
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
    return parsed


def _parse_label(value: str, field: str) -> Label | None:
    text = (value or "").strip().lower()
    if not text:
        return None
    if text not in LABELS:
        raise ValueError(f"{field} harus salah satu dari positif/netral/negatif")
    return Label(text)


@router.get("/reviews", response_model=ReviewPage)
def list_reviews(
    label: str | None = Query(None),
    rating: int | None = Query(None, ge=1, le=5),
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    q: str | None = Query(None, max_length=200),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: TokenPayload = Depends(require_admin),
) -> ReviewPage:
    conditions = []

    if label:
        normalized = label.strip().lower()
        if normalized not in LABELS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Filter label harus positif, netral, atau negatif.",
            )
        conditions.append(
            func.coalesce(Review.label_manual, Review.label_pred) == Label(normalized)
        )
    if rating is not None:
        conditions.append(Review.rating == rating)
    if date_from is not None:
        conditions.append(Review.review_date >= datetime.combine(date_from, time.min))
    if date_to is not None:
        conditions.append(Review.review_date <= datetime.combine(date_to, time.max))
    if q:
        escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{escaped}%"
        conditions.append(
            or_(
                Review.content.ilike(pattern, escape="\\"),
                Review.content_clean.ilike(pattern, escape="\\"),
            )
        )

    total = db.scalar(
        select(func.count()).select_from(Review).where(*conditions)
    ) or 0
    # MySQL tidak mendukung NULLS LAST; pakai CASE agar portabel.
    items = db.scalars(
        select(Review)
        .where(*conditions)
        .order_by(
            case((Review.review_date.is_(None), 1), else_=0),
            Review.review_date.desc(),
            Review.id.desc(),
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return ReviewPage(
        items=[ReviewItem.model_validate(item) for item in items],
        page=page,
        page_size=page_size,
        total=total,
        total_pages=(total + page_size - 1) // page_size,
    )


@router.post("/admin/reviews/import", response_model=ImportResponse)
async def import_reviews(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    _: TokenPayload = Depends(require_admin),
) -> ImportResponse:
    raw = await file.read()
    if not raw:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Berkas CSV kosong.",
        )
    if len(raw) > MAX_IMPORT_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ukuran berkas maksimal 10 MB.",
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
    missing = [name for name in ("source_review_id", "content") if name not in fieldnames]
    if missing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"CSV wajib memiliki kolom: {', '.join(missing)}.",
        )
    reader.fieldnames = fieldnames

    rows = list(reader)
    if len(rows) > MAX_IMPORT_ROWS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"CSV maksimal {MAX_IMPORT_ROWS} baris.",
        )
    if not rows:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV tidak berisi data.",
        )

    existing_ids = set(
        db.scalars(select(Review.source_review_id)).all()
    )
    seen_in_file: set[str] = set()

    inserted = 0
    skipped_duplicates = 0
    skipped_invalid = 0
    errors: list[str] = []

    def add_error(row_number: int, message: str) -> None:
        if len(errors) < MAX_ERROR_MESSAGES:
            errors.append(f"Baris {row_number}: {message}")

    for row_number, row in enumerate(rows, start=2):
        values = [(value or "").strip() for value in row.values() if isinstance(value, str)]
        if not any(values):
            continue

        source_review_id = (row.get("source_review_id") or "").strip()
        text = (row.get("content") or "").strip()

        if not source_review_id:
            skipped_invalid += 1
            add_error(row_number, "source_review_id wajib diisi")
            continue
        if not text:
            skipped_invalid += 1
            add_error(row_number, "content wajib diisi")
            continue
        if source_review_id in existing_ids or source_review_id in seen_in_file:
            skipped_duplicates += 1
            continue

        try:
            rating_raw = (row.get("rating") or "").strip()
            rating = int(rating_raw) if rating_raw else None
            if rating is not None and not 1 <= rating <= 5:
                raise ValueError("rating harus 1-5")

            label_manual = _parse_label(row.get("label_manual", ""), "label_manual")
            label_pred = _parse_label(row.get("label_pred", ""), "label_pred")

            confidence_raw = (row.get("confidence") or "").strip()
            confidence = float(confidence_raw) if confidence_raw else None
            if confidence is not None and not 0.0 <= confidence <= 1.0:
                raise ValueError("confidence harus 0-1")

            split_raw = (row.get("split") or "").strip().lower() or ReviewSplit.NONE.value
            if split_raw not in {item.value for item in ReviewSplit}:
                raise ValueError("split harus train/test/none")

            source_raw = (row.get("source") or "").strip().lower() or ReviewSource.GPLAY.value
            if source_raw not in {item.value for item in ReviewSource}:
                raise ValueError("source harus gplay/appstore")

            review_date = _parse_datetime(row.get("review_date", ""))
        except ValueError as exc:
            skipped_invalid += 1
            add_error(row_number, str(exc))
            continue

        cleaned = (row.get("content_clean") or "").strip() or clean_text(text)
        db.add(
            Review(
                source=ReviewSource(source_raw),
                source_review_id=source_review_id,
                content=text,
                content_clean=cleaned,
                rating=rating,
                review_date=review_date,
                app_version=((row.get("app_version") or "").strip() or None),
                label_manual=label_manual,
                label_pred=label_pred,
                confidence=confidence,
                split=ReviewSplit(split_raw),
            )
        )
        existing_ids.add(source_review_id)
        seen_in_file.add(source_review_id)
        inserted += 1

    db.commit()
    return ImportResponse(
        inserted=inserted,
        skipped_duplicates=skipped_duplicates,
        skipped_invalid=skipped_invalid,
        errors=errors,
    )
