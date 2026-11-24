"""Penanganan galat seragam: {"detail": "pesan"}."""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, OperationalError, SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)

DEFAULT_MESSAGES = {
    400: "Permintaan tidak valid.",
    401: "Autentikasi diperlukan.",
    403: "Akses ditolak.",
    404: "Sumber daya tidak ditemukan.",
    405: "Metode HTTP tidak diizinkan.",
    500: "Terjadi kesalahan pada server.",
}

FIELD_LABELS = {
    "text": "Teks",
    "username": "Username",
    "password": "Password",
    "page": "Halaman",
    "page_size": "Ukuran halaman",
    "label": "Label",
    "rating": "Rating",
    "n": "Jumlah kata",
}


def _validation_message(exc: RequestValidationError) -> str:
    error = exc.errors()[0]
    location = [part for part in error.get("loc", ()) if part not in ("body", "query", "path")]
    field = ".".join(str(part) for part in location) or "masukan"
    label = FIELD_LABELS.get(field, field)

    error_type = error.get("type", "")
    message = str(error.get("msg", "Nilai tidak valid."))
    if message.startswith("Value error, "):
        message = message[len("Value error, ") :]

    if error_type == "missing":
        return f"Kolom '{field}' wajib diisi."
    if error_type == "string_too_short":
        minimum = error.get("ctx", {}).get("min_length")
        return f"{label} minimal {minimum} karakter."
    if error_type == "string_too_long":
        maximum = error.get("ctx", {}).get("max_length")
        return f"{label} maksimal {maximum} karakter."
    return message


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException):
        detail = exc.detail
        if isinstance(detail, str) and detail in {
            "Bad Request",
            "Unauthorized",
            "Forbidden",
            "Not Found",
            "Method Not Allowed",
            "Internal Server Error",
        }:
            detail = DEFAULT_MESSAGES.get(exc.status_code, detail)
        elif not isinstance(detail, str):
            detail = DEFAULT_MESSAGES.get(exc.status_code, "Permintaan gagal.")
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": detail},
            headers=getattr(exc, "headers", None),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"detail": _validation_message(exc)},
        )

    @app.exception_handler(IntegrityError)
    async def integrity_error_handler(request: Request, exc: IntegrityError):
        logger.warning("IntegrityError: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"detail": "Data bertentangan dengan data yang sudah ada."},
        )

    @app.exception_handler(OperationalError)
    async def operational_error_handler(request: Request, exc: OperationalError):
        logger.error("OperationalError: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"detail": "Basis data tidak tersedia. Coba lagi nanti."},
        )

    @app.exception_handler(SQLAlchemyError)
    async def sqlalchemy_error_handler(request: Request, exc: SQLAlchemyError):
        logger.exception("SQLAlchemyError")
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "Terjadi kesalahan pada basis data."},
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        logger.exception("Kesalahan tak tertangani")
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "Terjadi kesalahan pada server."},
        )
