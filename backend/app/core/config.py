"""Application configuration powered by Pydantic Settings."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    """Centralized configuration loaded from environment variables or .env."""

    APP_NAME: str = "PolicyLens"
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api"

    # Security & JWT
    SECRET_KEY: str = "dev-only-insecure-secret-change-in-production-min-32-chars"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    # CORS
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"
    CORS_ORIGIN_REGEX: str = r"https://.*\.vercel\.app"

    # Database (PostgreSQL in production / Docker; configurable via DATABASE_URL)
    DATABASE_URL: str = "postgresql+psycopg://policylens:policylens_password@localhost:5432/policylens"

    # Google Gemini
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"

    # Vector Store & Multilingual Embeddings
    EMBEDDING_MODEL: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    CHROMA_PERSIST_DIR: str = str(BASE_DIR / "data" / "chroma_db")
    CHROMA_COLLECTION_NAME: str = "policylens_schemes"

    # Uploads
    UPLOAD_DIR: str = str(BASE_DIR / "data" / "uploads")
    MAX_UPLOAD_SIZE_MB: int = 10

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    @property
    def normalized_database_url(self) -> str:
        """Ensure Render/Railway postgres:// URLs use SQLAlchemy's psycopg driver."""
        url = self.DATABASE_URL.strip()
        if url.startswith("postgres://"):
            return "postgresql+psycopg://" + url[len("postgres://") :]
        if url.startswith("postgresql://") and "+psycopg" not in url.split("://", 1)[0]:
            return "postgresql+psycopg://" + url[len("postgresql://") :]
        return url

    @property
    def cors_origins_list(self) -> List[str]:
        """Parse comma-separated CORS origins into a clean list."""
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def normalized_gemini_key(self) -> str:
        """Return sanitized Gemini API key with accidental wrapping quotes/spaces removed."""
        return (self.GEMINI_API_KEY or "").strip().strip('"').strip("'")

    @property
    def gemini_configured(self) -> bool:
        """Return True if a real Gemini API key appears to be configured."""
        key = self.normalized_gemini_key
        return bool(key) and key != "your-google-gemini-api-key-here"


@lru_cache
def get_settings() -> Settings:
    """Cached Settings instance."""
    return Settings()
