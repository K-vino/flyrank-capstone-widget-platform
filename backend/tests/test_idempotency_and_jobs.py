from app.models import BackgroundJob, Submission
from app.services.geo_service import runtime_provider_state
from app.services.job_service import process_due_jobs
from tests.conftest import create_sample_widget, register_and_get_token


def test_idempotency_key_prevents_duplicate_submissions_and_jobs(client, db_session):
    token, _ = register_and_get_token(client, "idem@example.com")
    widget = create_sample_widget(client, token)
    pid = widget["public_id"]

    payload = {"widget_id": pid, "data": {"name": "Same User", "email": "same@user.com"}}
    headers = {"Idempotency-Key": "req-abc-123"}

    r1 = client.post("/api/v1/public/submissions", json=payload, headers=headers)
    r2 = client.post("/api/v1/public/submissions", json=payload, headers=headers)

    assert r1.status_code == 201
    assert r2.status_code == 201
    assert r1.json()["submission_id"] == r2.json()["submission_id"]
    assert db_session.query(Submission).count() == 1
    assert db_session.query(BackgroundJob).count() == 1

    # Reusing same Idempotency-Key with different payload -> 409 Conflict
    r3 = client.post(
        "/api/v1/public/submissions",
        json={"widget_id": pid, "data": {"name": "Other", "email": "other@user.com"}},
        headers=headers,
    )
    assert r3.status_code == 409


def test_background_job_manual_retry_after_recovery(client, db_session):
    token, _ = register_and_get_token(client, "retry@example.com")
    widget = create_sample_widget(client, token)

    runtime_provider_state.email_mode = "fail"
    sub_resp = client.post(
        "/api/v1/public/submissions",
        json={"widget_id": widget["public_id"], "data": {"email": "lead@retry.test"}},
    )
    assert sub_resp.status_code == 201

    process_due_jobs(db_session, limit=10)
    jobs = client.get("/api/v1/jobs", headers={"Authorization": f"Bearer {token}"}).json()
    assert len(jobs) == 1
    assert jobs[0]["status"] == "retrying"

    # Recover email transport and trigger manual retry via API
    runtime_provider_state.email_mode = "console"
    retry_resp = client.post(
        f"/api/v1/jobs/{jobs[0]['id']}/retry",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert retry_resp.status_code == 200
    assert retry_resp.json()["status"] == "succeeded"
