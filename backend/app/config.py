from functools import lru_cache
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "FlyRank Widget Platform"
    APP_ENV: str = "development"
    DEBUG: bool = False
    PUBLIC_BASE_URL: str = "http://localhost:8000"
    FRONTEND_URL: str = "http://localhost:3000"
    CUSTOMER_SITE_URL: str = "http://localhost:5500"
    WIDGET_BUNDLE_VERSION: str = "v1"

    JWT_SECRET_KEY: str = "dev-only-insecure-secret-change-me-32bytes"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 1440

    DATABASE_URL: str = "postgresql+psycopg://flyrank:flyrank_local_password@localhost:5432/flyrank_widgets"

    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:5500"
    MAX_SUBMISSION_BYTES: int = 16384

    RATE_LIMIT_WINDOW_SECONDS: int = 10
    RATE_LIMIT_IP_MAX: int = 20
    RATE_LIMIT_WIDGET_MAX: int = 10

    # Geo enrichment settings: live | mock | down
    GEO_PROVIDER_A_MODE: str = "live"
    GEO_PROVIDER_B_MODE: str = "live"
    GEO_PROVIDER_A_URL: str = "http://ip-api.com/json"
    GEO_PROVIDER_B_URL: str = "https://ipapi.co"
    GEO_TIMEOUT_SECONDS: float = 2.0

    # Side-effect notifications: console | smtp | fail
    EMAIL_MODE: str = "console"
    SMTP_HOST: str = "mailpit"
    SMTP_PORT: int = 1025
    SMTP_FROM: str = "noreply@flyrank.local"
    WEBHOOK_TIMEOUT_SECONDS: float = 3.0

    WORKER_POLL_INTERVAL_SECONDS: float = 1.0
    JOB_MAX_ATTEMPTS: int = 3

    ENABLE_TEST_CONTROLS: bool = True

    @field_validator("GEO_PROVIDER_A_MODE", "GEO_PROVIDER_B_MODE")
    @classmethod
    def validate_geo_mode(cls, value: str) -> str:
        normalized = value.lower().strip()
        if normalized not in {"live", "mock", "down"}:
            raise ValueError("Geo mode must be one of: live, mock, down")
        return normalized

    @field_validator("EMAIL_MODE")
    @classmethod
    def validate_email_mode(cls, value: str) -> str:
        normalized = value.lower().strip()
        if normalized not in {"console", "smtp", "fail"}:
            raise ValueError("EMAIL_MODE must be one of: console, smtp, fail")
        return normalized

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
