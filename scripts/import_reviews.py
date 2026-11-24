"""Impor ulasan berlabel ke basis data MySQL.

Sumber: ``data/processed/reviews_labeled.csv`` (hasil Fase 2) dan
``data/splits/split_ids.csv`` (hasil Fase 3).

Catatan label: dataset proyek ini memakai label berbasis rating
(``label_source=rating_fallback``). Skema PRD tidak memiliki kolom
``label_source``, sehingga label referensi disimpan di ``label_manual``.
Kolom ``label_pred`` sengaja dibiarkan NULL karena bukan hasil prediksi model.
Provenance tetap tercatat di CSV dan ``models/model_card.json``.

Jalankan:
    python scripts\\import_reviews.py
    python scripts\\import_reviews.py --dry-run
"""

from __future__ import annotations

import argparse
import csv
import sys
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.exc import OperationalError, SQLAlchemyError

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.database import SessionLocal  # noqa: E402
from backend.app.models import Label, Review, ReviewSource, ReviewSplit  # noqa: E402

DEFAULT_CSV = PROJECT_ROOT / "data" / "processed" / "reviews_labeled.csv"
DEFAULT_SPLITS = PROJECT_ROOT / "data" / "splits" / "split_ids.csv"
BATCH_SIZE = 500
MAX_ERRORS = 20


def parse_datetime(value: str) -> datetime | None:
    text = (value or "").strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        raise ValueError(f"tanggal tidak dikenali: {value!r}") from None
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
    return parsed


def load_splits(path: Path) -> dict[str, ReviewSplit]:
    """Baca peta source_review_id -> train/test/none."""
    splits: dict[str, ReviewSplit] = {}
    if not path.exists():
        return splits
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            review_id = (row.get("id") or "").strip()
            split = (row.get("split") or "none").strip().lower()
            if review_id and split in {item.value for item in ReviewSplit}:
                splits[review_id] = ReviewSplit(split)
    return splits


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Impor ulasan berlabel ke MySQL.")
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV, help="CSV ulasan berlabel.")
    parser.add_argument("--splits", type=Path, default=DEFAULT_SPLITS, help="CSV split_ids.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Hitung baris yang akan diimpor tanpa menulis ke basis data.",
    )
    args = parser.parse_args(argv)

    if not args.csv.exists():
        raise SystemExit(f"Berkas tidak ditemukan: {args.csv}")

    splits = load_splits(args.splits)
    if not splits:
        print(f"Peringatan: {args.splits} tidak ditemukan/kosong; split diisi 'none'.")

    db = SessionLocal()
    inserted = 0
    skipped_duplicates = 0
    skipped_invalid = 0
    errors: list[str] = []
    pending: list[Review] = []

    def add_error(row_number: int, message: str) -> None:
        if len(errors) < MAX_ERRORS:
            errors.append(f"Baris {row_number}: {message}")

    try:
        if not args.dry_run:
            existing = set(db.scalars(select(Review.source_review_id)).all())
        else:
            existing = set()

        with args.csv.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            required = {"id", "content", "rating", "label"}
            missing = required - set(reader.fieldnames or [])
            if missing:
                raise SystemExit(
                    "Kolom wajib tidak ditemukan: " + ", ".join(sorted(missing))
                )

            for row_number, row in enumerate(reader, start=2):
                review_id = (row.get("id") or "").strip()
                content = (row.get("content") or "").strip()
                if not review_id or not content:
                    skipped_invalid += 1
                    add_error(row_number, "id/content kosong")
                    continue
                if review_id in existing:
                    skipped_duplicates += 1
                    continue

                try:
                    label = Label((row.get("label") or "").strip().lower())
                except ValueError:
                    skipped_invalid += 1
                    add_error(row_number, f"label tidak valid: {row.get('label')!r}")
                    continue

                try:
                    rating_raw = (row.get("rating") or "").strip()
                    rating = int(rating_raw) if rating_raw else None
                    if rating is not None and not 1 <= rating <= 5:
                        raise ValueError("rating harus 1-5")
                    review_date = parse_datetime(row.get("at", ""))
                except ValueError as exc:
                    skipped_invalid += 1
                    add_error(row_number, str(exc))
                    continue

                pending.append(
                    Review(
                        source=ReviewSource.GPLAY,
                        source_review_id=review_id,
                        content=content,
                        content_clean=(row.get("content_clean") or "").strip() or None,
                        rating=rating,
                        review_date=review_date,
                        app_version=(row.get("appVersion") or "").strip() or None,
                        # Label referensi dataset (rating fallback), bukan anotasi manual.
                        label_manual=label,
                        label_pred=None,
                        confidence=None,
                        split=splits.get(review_id, ReviewSplit.NONE),
                    )
                )
                existing.add(review_id)
                inserted += 1

                if not args.dry_run and len(pending) >= BATCH_SIZE:
                    db.add_all(pending)
                    db.commit()
                    pending.clear()

        if not args.dry_run and pending:
            db.add_all(pending)
            db.commit()
            pending.clear()

    except OperationalError as exc:
        db.rollback()
        raise SystemExit(
            "Gagal mengakses basis data. Pastikan MySQL berjalan dan skema sudah "
            f"dipasang (db/schema.sql).\nDetail: {exc}"
        ) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise SystemExit(f"Gagal menulis ke basis data: {exc}") from exc
    finally:
        db.close()

    mode = "DRY-RUN (tidak menulis)" if args.dry_run else "SELESAI"
    print(f"{mode}: inserted={inserted} skipped_duplicates={skipped_duplicates} "
          f"skipped_invalid={skipped_invalid}")
    for message in errors:
        print(f"  - {message}")
    return 0 if skipped_invalid == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
