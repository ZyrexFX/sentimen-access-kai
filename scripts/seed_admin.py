"""Membuat akun admin awal dari kredensial di .env.

Jalankan setelah skema basis data terpasang:
    python scripts\\seed_admin.py
    python scripts\\seed_admin.py --update-password
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.config import settings  # noqa: E402
from backend.app.database import SessionLocal  # noqa: E402
from backend.app.models import User, UserRole  # noqa: E402
from backend.app.security import hash_password  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Buat akun admin awal dari .env.")
    parser.add_argument(
        "--update-password",
        action="store_true",
        help="Perbarui kata sandi bila akun sudah ada.",
    )
    args = parser.parse_args(argv)

    username = settings.admin_username.strip()
    password = settings.admin_password

    if not username:
        raise SystemExit("ADMIN_USERNAME di .env belum diisi.")
    if len(password) < 8:
        raise SystemExit("ADMIN_PASSWORD minimal 8 karakter.")
    if password == "ganti-saya":
        raise SystemExit(
            "ADMIN_PASSWORD masih nilai contoh. Ganti dulu di .env sebelum menjalankan skrip."
        )

    db = SessionLocal()
    try:
        existing = db.scalar(select(User).where(User.username == username))
        if existing is not None:
            if args.update_password:
                existing.password_hash = hash_password(password)
                existing.role = UserRole.ADMIN
                db.commit()
                print(f"Kata sandi admin '{username}' diperbarui.")
            else:
                print(f"Akun admin '{username}' sudah ada. Tidak ada perubahan.")
                print("Gunakan --update-password bila ingin mengganti kata sandi.")
            return 0

        db.add(
            User(
                username=username,
                password_hash=hash_password(password),
                role=UserRole.ADMIN,
            )
        )
        db.commit()
        print(f"Akun admin '{username}' dibuat.")
        return 0
    except SQLAlchemyError as exc:
        db.rollback()
        raise SystemExit(
            "Gagal mengakses basis data. Pastikan MySQL berjalan dan skema sudah "
            f"dipasang (lihat db/schema.sql).\nDetail: {exc}"
        ) from exc
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
