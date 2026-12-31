"""Application configuration loaded from environment variables and .env."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Typed application settings backed by environment variables."""

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    APP_NAME: str = "Unmasking Fake Careers AI API"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    # Database (SQLite locally, PostgreSQL via .env in staging/production)
    DATABASE_URL: str = f"sqlite:///{(BASE_DIR / 'unmasking_fake_careers.db').as_posix()}"

    # JWT Authentication
    JWT_SECRET_KEY: str = "local-dev-jwt-secret-key-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # HMAC-SHA-256 secret for privacy-conscious contact/URL deduplication
    HMAC_SECRET_KEY: str = "local-dev-hmac-secret-key-change-in-production"

    # Optional Telegram Bot Token for verified scam alert broadcasts
    TELEGRAM_BOT_TOKEN: str = ""

    # Comma-separated CORS origins
    CORS_ORIGINS: str = (
        "https://unmasking-fake-careers-ai.vercel.app,"
        "http://localhost:3000,http://localhost:5173,"
        "http://127.0.0.1:3000,http://127.0.0.1:5173"
    )

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse comma-separated CORS origins into a clean list."""
        origins = [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]
        return origins or ["*"]

    @property
    def is_sqlite(self) -> bool:
        """Return True when the configured database backend is SQLite."""
        return self.DATABASE_URL.lower().startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()


settings = get_settings()
