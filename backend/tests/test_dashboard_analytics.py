from app.services.geo_service import runtime_provider_state
from tests.conftest import create_sample_widget, register_and_get_token


def test_dashboard_summary_analytics_and_filtering(client):
    token, _ = register_and_get_token(client, "analytics@example.com")
    w1 = create_sample_widget(client, token, name="Hero Form")
    w2 = create_sample_widget(client, token, name="Footer Form", widget_type="contact_form")

    runtime_provider_state.geo_provider_a_mode = "mock"
    client.post(
        "/api/v1/public/submissions",
        headers={"X-Forwarded-For": "8.8.8.8"},
        json={"widget_id": w1["public_id"], "data": {"email": "alice@us.com"}},
    )

    runtime_provider_state.geo_provider_a_mode = "down"
    runtime_provider_state.geo_provider_b_mode = "mock"
    client.post(
        "/api/v1/public/submissions",
        headers={"X-Forwarded-For": "1.1.1.1"},
        json={
            "widget_id": w2["public_id"],
            "data": {"name": "Bob", "email": "bob@de.com", "message": "Hello"},
        },
    )

    # Honeypot spam attempt
    client.post(
        "/api/v1/public/submissions",
        json={"widget_id": w1["public_id"], "data": {"email": "bot@x.com"}, "honeypot": "spam"},
    )

    summary = client.get(
        "/api/v1/dashboard/summary", headers={"Authorization": f"Bearer {token}"}
    ).json()
    assert summary["total_widgets"] == 2
    assert summary["total_submissions"] == 2
    assert summary["spam_blocked_total"] == 1
    assert summary["geo_enriched_count"] == 2
    assert summary["geo_enrichment_rate"] == 100.0

    analytics = client.get(
        "/api/v1/dashboard/analytics?days=7", headers={"Authorization": f"Bearer {token}"}
    ).json()
    assert len(analytics["submissions_over_time"]) == 7
    assert len(analytics["per_widget_stats"]) == 2
    countries = {item["country"] for item in analytics["geo_breakdown"]}
    assert countries == {"United States", "Germany"}

    # Search filter
    filtered = client.get(
        "/api/v1/submissions?search=alice", headers={"Authorization": f"Bearer {token}"}
    ).json()
    assert filtered["total"] == 1
    assert filtered["items"][0]["payload"]["email"] == "alice@us.com"
