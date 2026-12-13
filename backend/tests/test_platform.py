from app.enrichment import enrich_ip
from app.security import hash_password, verify_password
from conftest import register


def auth(token):
    return {"Authorization": "".join(("B", "earer ", token))}


def test_registration_login_and_password_hash():
    encoded = hash_password("a sufficiently long password")
    assert encoded != "a sufficiently long password"
    assert verify_password("a sufficiently long password", encoded)
    assert not verify_password("incorrect password", encoded)


def test_widget_tenant_isolation_crud_and_snippet(client):
    owner_token = register(client)
    other_token = register(client, "other@example.test")
    created = client.post(
        "/api/widgets",
        headers=auth(owner_token),
        json={"name": "Contact form"},
    )
    assert created.status_code == 201
    widget = created.json()

    assert client.get("/api/widgets", headers=auth(other_token)).json() == []
    assert client.patch(
        f"/api/widgets/{widget['id']}",
        headers=auth(other_token),
        json={"name": "stolen"},
    ).status_code == 404

    updated = client.patch(
        f"/api/widgets/{widget['id']}",
        headers=auth(owner_token),
        json={"headline": "Say hello"},
    )
    assert updated.status_code == 200
    assert updated.json()["headline"] == "Say hello"
    assert client.patch(
        f"/api/widgets/{widget['id']}",
        headers=auth(owner_token),
        json={"headline": None},
    ).status_code == 422
    snippet = client.get(
        f"/api/widgets/{widget['id']}/snippet",
        headers=auth(owner_token),
    )
    assert snippet.status_code == 200
    assert "/api/embed/" in snippet.json()["snippet"]
    assert client.delete(
        f"/api/widgets/{widget['id']}", headers=auth(owner_token)
    ).status_code == 204


def test_public_lead_is_idempotent_and_honeypot_is_discarded(client):
    owner_token = register(client)
    widget = client.post(
        "/api/widgets", headers=auth(owner_token), json={"name": "Landing page"}
    ).json()
    endpoint = f"/api/public/widgets/{widget['id']}/leads"
    headers = {"Idempotency-Key": "submission-1"}
    lead = {"name": "Alex Morgan", "email": "alex@example.test", "message": "Hello"}

    first = client.post(endpoint, json=lead, headers=headers)
    second = client.post(endpoint, json=lead, headers=headers)
    assert first.status_code == 201
    assert second.json()["id"] == first.json()["id"]
    assert client.get(
        f"/api/widgets/{widget['id']}/leads", headers=auth(owner_token)
    ).json()[0]["email"] == "alex@example.test"
    assert client.get("/api/analytics", headers=auth(owner_token)).json()["total_leads"] == 1

    spam = client.post(endpoint, json={**lead, "website": "spam.example"})
    assert spam.json()["status"] == "discarded"
    assert len(client.get(
        f"/api/widgets/{widget['id']}/leads", headers=auth(owner_token)
    ).json()) == 1


def test_auth_validation_and_missing_token(client):
    assert client.get("/api/widgets").status_code == 401
    invalid = client.post(
        "/api/auth/register",
        json={"email": "not-an-email", "password": "correct horse battery"},
    )
    assert invalid.status_code == 422
    token = register(client)
    duplicate = client.post(
        "/api/auth/register",
        json={"email": "owner@example.test", "password": "correct horse battery"},
    )
    assert duplicate.status_code == 409
    valid_login = client.post(
        "/api/auth/login",
        json={"email": "owner@example.test", "password": "correct horse battery"},
    )
    assert valid_login.status_code == 200
    assert client.post(
        "/api/auth/login",
        json={"email": "owner@example.test", "password": "wrong password long"},
    ).status_code == 401
    assert client.get("/api/widgets", headers=auth(token)).status_code == 200


def test_geo_skips_local_addresses_and_falls_back_to_second_provider(monkeypatch):
    calls = []

    def fake_get(url, **kwargs):
        calls.append(url)
        if len(calls) == 1:
            import httpx

            raise httpx.ConnectError("first provider unavailable", request=httpx.Request("GET", url))
        return type(
            "Response",
            (),
            {
                "raise_for_status": lambda self: None,
                "json": lambda self: {"country": "Exampleland", "city": "Example City"},
            },
        )()

    monkeypatch.setattr("app.enrichment.httpx.get", fake_get)
    assert enrich_ip("127.0.0.1") == (None, None)
    assert calls == []
    assert enrich_ip("8.8.8.8") == ("Exampleland", "Example City")
    assert "ipapi.co" in calls[0]
    assert "ipwho.is" in calls[1]


def test_webhook_delivery_is_blocked_without_explicit_host_allowlist(client, monkeypatch):
    from app.jobs import settings

    monkeypatch.setattr(settings, "webhook_allowed_hosts", set())
    monkeypatch.setattr(
        "app.jobs.httpx.post",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("network call must not run")),
    )
    token = register(client)
    widget = client.post(
        "/api/widgets",
        headers=auth(token),
        json={"name": "Webhook form", "webhook_url": "https://hooks.example.test/lead"},
    ).json()
    response = client.post(
        f"/api/public/widgets/{widget['id']}/leads",
        json={"name": "Sam", "email": "sam@example.test"},
    )
    assert response.status_code == 201
    lead = client.get(
        f"/api/widgets/{widget['id']}/leads", headers=auth(token)
    ).json()[0]
    assert lead["delivery_status"] == "failed"


def test_webhook_requires_https(client):
    token = register(client)
    response = client.post(
        "/api/widgets",
        headers=auth(token),
        json={"name": "Insecure hook", "webhook_url": "http://hooks.example.test/lead"},
    )
    assert response.status_code == 422


def test_email_delivery_uses_configured_smtp(client, monkeypatch):
    from app.jobs import settings

    monkeypatch.setattr(settings, "smtp_host", "mail.example.test")
    monkeypatch.setattr(settings, "smtp_from", "leads@example.test")
    delivered = []

    class FakeSMTP:
        def __init__(self, host, port, timeout):
            assert host == "mail.example.test"
            assert timeout == 3.0

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def starttls(self):
            pass

        def login(self, username, password):
            pass

        def send_message(self, message):
            delivered.append(message)

    monkeypatch.setattr("app.jobs.smtplib.SMTP", FakeSMTP)
    token = register(client)
    widget = client.post(
        "/api/widgets", headers=auth(token), json={"name": "Email form"}
    ).json()
    response = client.post(
        f"/api/public/widgets/{widget['id']}/leads",
        json={"name": "Jamie", "email": "jamie@example.test"},
    )
    assert response.status_code == 201
    assert delivered[0]["To"] == "owner@example.test"


def test_smtp_failure_is_retried_and_does_not_drop_the_lead(client, monkeypatch):
    import smtplib

    from app.jobs import settings

    monkeypatch.setattr(settings, "smtp_host", "mail.example.test")
    monkeypatch.setattr(settings, "smtp_from", "leads@example.test")
    monkeypatch.setattr("app.jobs.time.sleep", lambda _: None)
    attempts = []

    class FailedSMTP:
        def __init__(self, *args, **kwargs):
            attempts.append(1)
            raise smtplib.SMTPException("temporary mail server failure")

    monkeypatch.setattr("app.jobs.smtplib.SMTP", FailedSMTP)
    token = register(client)
    widget = client.post(
        "/api/widgets", headers=auth(token), json={"name": "Retry email"}
    ).json()
    response = client.post(
        f"/api/public/widgets/{widget['id']}/leads",
        json={"name": "Riley", "email": "riley@example.test"},
    )
    assert response.status_code == 201
    lead = client.get(
        f"/api/widgets/{widget['id']}/leads", headers=auth(token)
    ).json()[0]
    assert len(attempts) == 3
    assert lead["delivery_status"] == "failed"


def test_failed_webhook_remains_failed_after_email_succeeds(client, monkeypatch):
    import httpx

    from app.jobs import settings

    monkeypatch.setattr(settings, "webhook_allowed_hosts", {"hooks.example.test"})
    monkeypatch.setattr(settings, "smtp_host", "mail.example.test")
    monkeypatch.setattr(settings, "smtp_from", "leads@example.test")
    monkeypatch.setattr("app.jobs.time.sleep", lambda _: None)
    attempts = []

    def failed_webhook(url, **kwargs):
        attempts.append(url)
        return httpx.Response(503, request=httpx.Request("POST", url))

    class FakeSMTP:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def starttls(self):
            pass

        def send_message(self, message):
            pass

    monkeypatch.setattr("app.jobs.httpx.post", failed_webhook)
    monkeypatch.setattr("app.jobs.smtplib.SMTP", FakeSMTP)
    token = register(client)
    widget = client.post(
        "/api/widgets",
        headers=auth(token),
        json={
            "name": "Dual delivery",
            "webhook_url": "https://hooks.example.test/lead",
        },
    ).json()
    response = client.post(
        f"/api/public/widgets/{widget['id']}/leads",
        json={"name": "Taylor", "email": "taylor@example.test"},
    )
    assert response.status_code == 201
    lead = client.get(
        f"/api/widgets/{widget['id']}/leads", headers=auth(token)
    ).json()[0]
    assert len(attempts) == 3
    assert lead["delivery_status"] == "failed"
