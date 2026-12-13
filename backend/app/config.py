import os
import secrets


class Settings:
    database_url = os.getenv(
        "DATABASE_URL",
        "postgresql+psycopg://flyrank@localhost:5432/flyrank",
    )
    jwt_secret = os.getenv("JWT_SECRET", secrets.token_urlsafe(32))
    jwt_expire_minutes = int(os.getenv("JWT_EXPIRE_MINUTES", "60"))
    public_base_url = os.getenv("PUBLIC_BASE_URL", "http://localhost:8000").rstrip("/")
    smtp_host = os.getenv("SMTP_HOST", "").strip()
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_username = os.getenv("SMTP_USERNAME", "")
    smtp_password = os.getenv("SMTP_PASSWORD", "")
    smtp_from = os.getenv("SMTP_FROM", "").strip()
    smtp_starttls = os.getenv("SMTP_STARTTLS", "true").lower() == "true"
    cors_origins = [
        origin.strip()
        for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
        if origin.strip()
    ]
    webhook_allowed_hosts = {
        host.strip().lower()
        for host in os.getenv("WEBHOOK_ALLOWED_HOSTS", "").split(",")
        if host.strip()
    }


settings = Settings()
