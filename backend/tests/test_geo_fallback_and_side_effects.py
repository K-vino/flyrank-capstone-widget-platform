import logging

from app.models import BackgroundJob, Submission
from app.services.geo_service import runtime_provider_state
from app.services.job_service import process_due_jobs
from tests.conftest import create_sample_widget, register_and_get_token


def test_geo_enrichment_fallback_chain_and_graceful_degradation(client, db_session):
    token, _ = register_and_get_token(client, "geo@example.com")
    widget = create_sample_widget(client, token)
    pid = widget["public_id"]

    # 1. Provider A answers
    runtime_provider_state.geo_provider_a_mode = "mock"
    runtime_provider_state.geo_provider_b_mode = "mock"
    r1 = client.post(
        "/api/v1/public/submissions",
        headers={"X-Forwarded-For": "8.8.8.8"},
        json={"widget_id": pid, "data": {"email": "a@test.com"}},
    )
    assert r1.status_code == 201
    assert r1.json()["geo_enriched"] is True
    assert r1.json()["geo_provider"] == "ip-api"

    # 2. Provider A down -> falls back to Provider B
    runtime_provider_state.geo_provider_a_mode = "down"
    runtime_provider_state.geo_provider_b_mode = "mock"
    r2 = client.post(
        "/api/v1/public/submissions",
        headers={"X-Forwarded-For": "1.1.1.1"},
        json={"widget_id": pid, "data": {"email": "b@test.com"}},
    )
    assert r2.status_code == 201
    assert r2.json()["geo_enriched"] is True
    assert r2.json()["geo_provider"] == "ipapi.co"

    # 3. Both providers down -> degrades gracefully, submission still stored
    runtime_provider_state.geo_provider_a_mode = "down"
    runtime_provider_state.geo_provider_b_mode = "down"
    r3 = client.post(
        "/api/v1/public/submissions",
        headers={"X-Forwarded-For": "9.9.9.9"},
        json={"widget_id": pid, "data": {"email": "c@test.com"}},
    )
    assert r3.status_code == 201
    assert r3.json()["geo_enriched"] is False
    assert r3.json()["geo_provider"] == "none"

    assert db_session.query(Submission).count() == 3


def test_side_effect_failure_does_not_break_submission_and_retries_alert(client, db_session, caplog):
    token, _ = register_and_get_token(client, "sideeffect@example.com")
    # Configure failing email mode AND an unreachable local webhook URL
    runtime_provider_state.email_mode = "fail"
    widget = create_sample_widget(
        client,
        token,
        webhook_url="http://127.0.0.1:1/unreachable-webhook",
        notification_email="owner@acme.test",
    )

    resp = client.post(
        "/api/v1/public/submissions",
        json={"widget_id": widget["public_id"], "data": {"email": "lead@customer.io"}},
    )
    assert resp.status_code == 201
    assert db_session.query(Submission).count() == 1

    jobs = db_session.query(BackgroundJob).all()
    assert len(jobs) == 2

    # Exhaust retries and confirm FAILURE_ALERT is emitted while submission remains intact
    with caplog.at_level(logging.ERROR):
        for _ in range(3):
            for job in db_session.query(BackgroundJob).all():
                job.next_run_at = job.created_at
            db_session.commit()
            process_due_jobs(db_session, limit=10)

    refreshed = db_session.query(BackgroundJob).all()
    assert all(j.status == "failed_permanent" for j in refreshed)
    assert "FAILURE_ALERT" in caplog.text
    assert db_session.query(Submission).count() == 1
