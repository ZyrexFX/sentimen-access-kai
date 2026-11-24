"""Entrypoint deployment Vercel: FastAPI + SQLite demo.

Demo publik memakai salinan SQLite dari ``demo/sentimen_demo.db`` yang disalin
ke /tmp saat function dingin, karena filesystem function bersifat hanya-baca.
Sistem penelitian tetap memakai MySQL 8; lihat README bagian "Demo publik".
"""

from __future__ import annotations

import hashlib
import os
import shutil
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEMO_DB = ROOT / "demo" / "sentimen_demo.db"


def _prepare_demo_db() -> Path:
    """Salin basis data demo ke /tmp sekali per versi berkas."""
    digest = hashlib.sha1(DEMO_DB.read_bytes()).hexdigest()[:10]
    target = Path(tempfile.gettempdir()) / f"sentimen_demo_{digest}.db"
    if not target.exists():
        shutil.copyfile(DEMO_DB, target)
        # Berkas proyek di Vercel hanya-baca; salinan di /tmp harus bisa ditulis
        # karena setiap prediksi dicatat ke tabel predictions.
        target.chmod(0o666)
    return target


os.environ.setdefault("APP_ENV", "production")
os.environ.setdefault("SECRET_KEY", "demo-publik-jangan-dipakai-untuk-produksi-32")
os.environ.setdefault("FRONTEND_ORIGIN", "http://localhost:5173")
os.environ["DATABASE_URL"] = f"sqlite:///{_prepare_demo_db().as_posix()}"

from backend.app.main import app  # noqa: E402  (harus setelah env disiapkan)

__all__ = ["app"]
