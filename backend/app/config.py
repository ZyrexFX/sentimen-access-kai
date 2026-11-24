"""Konfigurasi aplikasi dari variabel lingkungan dan berkas .env."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Semua konfigurasi dibaca dari .env (lihat .env.example)."""

    # field diawali "model_" bentrok dengan namespace proteksi Pydantic;
    # proyek ini memakai nama tersebut dengan sengaja.
    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
        protected_namespaces=(),
    )

    app_env: str = "development"
    app_name: str = "Analisis Sentimen Access by KAI"
    secret_key: str = "dev-secret-key-ganti-di-produksi-minimal-32-karakter"
    access_token_expire_minutes: int = 480

    db_host: str = "localhost"
    db_port: int = 3306
    db_user: str = "root"
    db_password: str = ""
    db_name: str = "sentimen_kai"
    database_url: str | None = None

    admin_username: str = "admin"
    admin_password: str = "ganti-saya"

    frontend_origin: str = "http://localhost:5173"

    model_path: str = "models/sentiment_v1.joblib"
    model_card_path: str = "models/model_card.json"

    api_host: str = "127.0.0.1"
    api_port: int = 8000

    @field_validator("database_url", mode="before")
    @classmethod
    def empty_url_to_none(cls, value):
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @property
    def sqlalchemy_url(self) -> str:
        """URL koneksi; DATABASE_URL menimpa konfigurasi DB_*."""
        if self.database_url:
            return self.database_url
        url = URL.create(
            drivername="mysql+pymysql",
            username=self.db_user,
            password=self.db_password,
            host=self.db_host,
            port=self.db_port,
            database=self.db_name,
            query={"charset": "utf8mb4"},
        )
        return url.render_as_string(hide_password=False)

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    @property
    def is_test(self) -> bool:
        return self.app_env.lower() == "test"

    @property
    def model_file(self) -> Path:
        return self._resolve(self.model_path)

    @property
    def model_card_file(self) -> Path:
        return self._resolve(self.model_card_path)

    @staticmethod
    def _resolve(value: str) -> Path:
        path = Path(value)
        return path if path.is_absolute() else PROJECT_ROOT / path


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
