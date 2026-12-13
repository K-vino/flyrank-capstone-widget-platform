import os
import tempfile

# Configure isolated test database before importing app modules (never touch dev DATABASE_URL)
_tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp_db.close()
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", f"sqlite:///{_tmp_db.name}")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-with-at-least-32-characters")
os.environ.setdefault("ENABLE_TEST_CONTROLS", "true")
os.environ.setdefault("GEO_PROVIDER_A_MODE", "mock")
os.environ.setdefault("GEO_PROVIDER_B_MODE", "mock")
os.environ.setdefault("EMAIL_MODE", "console")
os.environ.setdefault("RATE_LIMIT_WINDOW_SECONDS", "10")
os.environ.setdefault("RATE_LIMIT_IP_MAX", "20")
os.environ.setdefault("RATE_LIMIT_WIDGET_MAX", "10")

from fastapi.testclient import TestClient
import pytest

from app.config import get_settings
from app.database import Base, SessionLocal, engine
from app.main import app
from app.middleware.rate_limiter import rate_limiter
from app.services.geo_service import runtime_provider_state


@pytest.fixture(autouse=True)
def reset_state():
    get_settings.cache_clear()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    rate_limiter.reset()
    runtime_provider_state.reset_from_settings()
    yield


@pytest.fixture()
def db_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def client():
    with TestClient(app) as test_client:
        yield test_client


def register_and_get_token(client: TestClient, email: str, password: str = "StrongPass123!", full_name: str = "Test User") -> tuple[str, dict]:
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "full_name": full_name, "company_name": "Acme"},
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    return body["access_token"], body["user"]


def create_sample_widget(client: TestClient, token: str, name: str = "Signup Widget", **overrides) -> dict:
    payload = {
        "name": name,
        "widget_type": "signup_form",
        "title": "Subscribe Now",
        "description": "Weekly updates",
        "button_text": "Join",
        "notification_email": "alerts@acme.test",
    }
    payload.update(overrides)
    resp = client.post(
        "/api/v1/widgets",
        json=payload,
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()
