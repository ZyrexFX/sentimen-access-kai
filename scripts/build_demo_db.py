"""Membuat basis data SQLite demo untuk deployment Vercel.

Skrip ini menyalin 6.207 ulasan berlabel, satu baris model aktif, dan satu akun
admin ke satu berkas SQLite kecil. Berkas itu dipakai oleh demo publik
(``app.py`` menyalinnya ke /tmp saat function dingin), bukan oleh sistem
penelitian yang tetap memakai MySQL 8.

Jalankan:
    python scripts\\build_demo_db.py
    python scripts\\build_demo_db.py --out demo/sentimen_demo.db
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.models import (  # noqa: E402
    Base,
    Label,
    ModelRegistry,
    Review,
    ReviewSource,
    ReviewSplit,
    User,
    UserRole,
)
from backend.app.security import hash_password  # noqa: E402

DEFAULT_CSV = PROJECT_ROOT / "data" / "processed" / "reviews_labeled.csv"
DEFAULT_SPLITS = PROJECT_ROOT / "data" / "splits" / "split_ids.csv"
DEFAULT_CARD = PROJECT_ROOT / "models" / "model_card.json"
DEFAULT_OUT = PROJECT_ROOT / "demo" / "sentimen_demo.db"

DEMO_USERNAME = "admin"
DEMO_PASSWORD = "demo-admin-2026"
BATCH_SIZE = 500


def parse_datetime(value: str) -> datetime | None:
    text = (value or "").strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
    return parsed


def load_splits(path: Path) -> dict[str, ReviewSplit]:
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

    parser = argparse.ArgumentParser(description="Bangun SQLite demo dari dataset proyek.")
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV)
    parser.add_argument("--splits", type=Path, default=DEFAULT_SPLITS)
    parser.add_argument("--card", type=Path, default=DEFAULT_CARD)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)

    if not args.csv.exists():
        raise SystemExit(f"Berkas tidak ditemukan: {args.csv}")

    if args.out.exists():
        args.out.unlink()
    args.out.parent.mkdir(parents=True, exist_ok=True)

    engine = create_engine(f"sqlite:///{args.out.as_posix()}")
    Base.metadata.create_all(engine)
    splits = load_splits(args.splits)

    inserted = 0
    with Session(engine) as db, args.csv.open("r", encoding="utf-8-sig", newline="") as handle:
        pending: list[Review] = []
        for row in csv.DictReader(handle):
            review_id = (row.get("id") or "").strip()
            content = (row.get("content") or "").strip()
            if not review_id or not content:
                continue
            label = Label((row.get("label") or "").strip().lower())
            rating_raw = (row.get("rating") or "").strip()
            pending.append(
                Review(
                    source=ReviewSource.GPLAY,
                    source_review_id=review_id,
                    content=content,
                    content_clean=(row.get("content_clean") or "").strip() or None,
                    rating=int(rating_raw) if rating_raw else None,
                    review_date=parse_datetime(row.get("at", "")),
                    app_version=(row.get("appVersion") or "").strip() or None,
                    label_manual=label,
                    label_pred=None,
                    confidence=None,
                    split=splits.get(review_id, ReviewSplit.NONE),
                )
            )
            inserted += 1
            if len(pending) >= BATCH_SIZE:
                db.add_all(pending)
                db.commit()
                pending.clear()
        if pending:
            db.add_all(pending)
            db.commit()

    card = json.loads(args.card.read_text(encoding="utf-8"))
    with Session(engine) as db:
        db.add(
            ModelRegistry(
                name=str(card.get("name", "linear_svc")),
                version=str(card.get("version", "v1")),
                file_path="models/sentiment_v1.joblib",
                metrics_json={
                    "cv_macro_f1": card.get("cv_macro_f1"),
                    "best_test_metrics": card.get("best_test_metrics"),
                },
                is_active=True,
            )
        )
        if db.scalar(select(User).where(User.username == DEMO_USERNAME)) is None:
            db.add(
                User(
                    username=DEMO_USERNAME,
                    password_hash=hash_password(DEMO_PASSWORD),
                    role=UserRole.ADMIN,
                )
            )
        db.commit()

    size_mb = args.out.stat().st_size / (1024 * 1024)
    print(f"SELESAI: {args.out} ({size_mb:.2f} MB)")
    print(f"  ulasan     : {inserted}")
    print(f"  model aktif: {card.get('name')} {card.get('version')}")
    print(f"  akun demo  : {DEMO_USERNAME} / {DEMO_PASSWORD}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
