from app.models import Submission, Widget
from tests.conftest import create_sample_widget, register_and_get_token


def test_validation_and_oversized_payload_return_clean_4xx(client):
    token, _ = register_and_get_token(client, "val@example.com")
    widget = create_sample_widget(client, token)
    pid = widget["public_id"]

    # Malformed JSON -> 422 JSON error, never 500
    bad_json = client.post(
        "/api/v1/public/submissions",
        content="{broken json",
        headers={"Content-Type": "application/json", "Origin": "http://localhost:5500"},
    )
    assert bad_json.status_code == 422
    assert "detail" in bad_json.json()

    # Invalid email format -> 422
    bad_email = client.post(
        "/api/v1/public/submissions",
        json={"widget_id": pid, "data": {"email": "not-an-email"}},
    )
    assert bad_email.status_code == 422

    # Missing required email -> 422
    missing_req = client.post(
        "/api/v1/public/submissions",
        json={"widget_id": pid, "data": {"name": "No Email"}},
    )
    assert missing_req.status_code == 422

    # Oversized payload (> 16 KB) -> 413 with CORS headers
    huge_text = "A" * 20000
    oversized = client.post(
        "/api/v1/public/submissions",
        headers={"Origin": "http://localhost:5500"},
        json={"widget_id": pid, "data": {"email": "ok@test.com", "notes": huge_text}},
    )
    assert oversized.status_code == 413
    assert oversized.json()["code"] == "payload_too_large"
    assert oversized.headers.get("access-control-allow-origin") == "*"


def test_rate_limiting_returns_429_and_service_keeps_serving(client):
    token, _ = register_and_get_token(client, "ratelimit@example.com")
    w1 = create_sample_widget(client, token, name="Flooded Widget")
    w2 = create_sample_widget(client, token, name="Healthy Widget")

    statuses = []
    for idx in range(13):
        resp = client.post(
            "/api/v1/public/submissions",
            json={"widget_id": w1["public_id"], "data": {"email": f"u{idx}@test.com"}},
        )
        statuses.append(resp.status_code)

    # First 10 succeed (RATE_LIMIT_WIDGET_MAX=10), subsequent burst hits 429
    assert statuses[:10] == [201] * 10
    assert 429 in statuses[10:]

    # A normal request to another widget or health endpoint right after still succeeds
    other_resp = client.post(
        "/api/v1/public/submissions",
        json={"widget_id": w2["public_id"], "data": {"email": "legit@test.com"}},
    )
    assert other_resp.status_code == 201
    assert client.get("/health").status_code == 200


def test_honeypot_blocks_bot_silently_without_storing(client, db_session):
    token, _ = register_and_get_token(client, "hp@example.com")
    widget = create_sample_widget(client, token)

    bot_resp = client.post(
        "/api/v1/public/submissions",
        json={
            "widget_id": widget["public_id"],
            "data": {"email": "bot@spam.net", "_hp_website": "http://spam-seo-links.biz"},
            "honeypot": "http://spam-seo-links.biz",
        },
    )
    assert bot_resp.status_code == 202
    assert bot_resp.json()["submission_id"] is None

    # Confirm zero submissions stored, spam_blocked_count incremented
    assert db_session.query(Submission).count() == 0
    w_row = db_session.query(Widget).filter(Widget.public_id == widget["public_id"]).first()
    assert w_row.spam_blocked_count == 1
