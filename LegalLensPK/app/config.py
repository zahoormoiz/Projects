"""Application configuration classes for LegalLens PK."""
from __future__ import annotations

import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _resolve_database_url(default_sqlite_name: str = "legallens_pk.db") -> str:
    url = os.environ.get("DATABASE_URL", "").strip()
    if not url:
        db_path = BASE_DIR / "instance" / default_sqlite_name
        db_path.parent.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{db_path.as_posix()}"
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql+psycopg2://", 1)
    return url


class BaseConfig:
    """Shared base configuration."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-legallens-pk-change-in-production")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
    }

    # Session & Cookie security
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "False").lower() == "true"
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_DURATION = timedelta(days=7)
    PERMANENT_SESSION_LIFETIME = timedelta(hours=12)

    # WTF / CSRF
    WTF_CSRF_ENABLED = os.environ.get("WTF_CSRF_ENABLED", "True").lower() == "true"
    WTF_CSRF_TIME_LIMIT = 3600

    # Uploads & Storage
    MAX_CONTENT_LENGTH_MB = int(os.environ.get("MAX_CONTENT_LENGTH_MB", "16"))
    MAX_CONTENT_LENGTH = MAX_CONTENT_LENGTH_MB * 1024 * 1024
    UPLOAD_FOLDER = str((BASE_DIR / os.environ.get("UPLOAD_FOLDER", "data/uploads")).resolve())
    INDEX_FOLDER = str((BASE_DIR / os.environ.get("INDEX_FOLDER", "data/indexes")).resolve())
    RAW_DATA_FOLDER = str((BASE_DIR / "data/raw").resolve())
    PROCESSED_DATA_FOLDER = str((BASE_DIR / "data/processed").resolve())
    ALLOWED_EXTENSIONS = {"pdf"}

    # Gemini API Configuration
    GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
    GEMINI_TIMEOUT_SECONDS = int(os.environ.get("GEMINI_TIMEOUT_SECONDS", "30"))
    GEMINI_MAX_RETRIES = int(os.environ.get("GEMINI_MAX_RETRIES", "2"))

    # AI Retrieval & Reranking Configuration
    EMBEDDING_MODEL_NAME = os.environ.get(
        "EMBEDDING_MODEL_NAME",
        "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
    )
    CROSS_ENCODER_MODEL_NAME = os.environ.get(
        "CROSS_ENCODER_MODEL_NAME",
        "cross-encoder/ms-marco-MiniLM-L-6-v2",
    )
    ENABLE_LOCAL_TRANSFORMERS = (
        os.environ.get("ENABLE_LOCAL_TRANSFORMERS", "True").lower() == "true"
    )
    BM25_TOP_K = int(os.environ.get("BM25_TOP_K", "20"))
    DENSE_TOP_K = int(os.environ.get("DENSE_TOP_K", "20"))
    RERANK_TOP_K = int(os.environ.get("RERANK_TOP_K", "6"))
    MIN_EVIDENCE_SCORE = float(os.environ.get("MIN_EVIDENCE_SCORE", "0.15"))

    # Pagination
    ITEMS_PER_PAGE = 12


class DevelopmentConfig(BaseConfig):
    """Local development configuration (SQLite by default)."""

    DEBUG = True
    SQLALCHEMY_DATABASE_URI = _resolve_database_url("legallens_pk.db")


class TestingConfig(BaseConfig):
    """Pytest testing configuration."""

    TESTING = True
    WTF_CSRF_ENABLED = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    ENABLE_LOCAL_TRANSFORMERS = False
    GEMINI_API_KEY = ""
    SERVER_NAME = "localhost"


class ProductionConfig(BaseConfig):
    """Production configuration (PostgreSQL recommended)."""

    DEBUG = False
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "True").lower() == "true"
    SQLALCHEMY_DATABASE_URI = _resolve_database_url("legallens_pk_prod.db")


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}
