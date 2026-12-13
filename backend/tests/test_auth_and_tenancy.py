from tests.conftest import create_sample_widget, register_and_get_token


def test_auth_lifecycle_and_unauthenticated_rejections(client):
    assert client.get("/api/v1/widgets").status_code == 401
    assert client.get("/api/v1/submissions").status_code == 401
    assert client.get("/api/v1/dashboard/summary").status_code == 401
    assert client.get("/api/v1/jobs").status_code == 401

    token, user = register_and_get_token(client, "owner1@example.com")
    me_resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == user["email"]

    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "owner1@example.com", "password": "StrongPass123!"},
    )
    assert login_resp.status_code == 200
    assert "access_token" in login_resp.json()

    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "owner1@example.com", "password": "WrongPassword"},
    )
    assert bad_login.status_code == 401


def test_widget_crud_and_multi_tenant_isolation(client):
    token_a, _ = register_and_get_token(client, "tenant_a@example.com", full_name="Tenant A")
    token_b, _ = register_and_get_token(client, "tenant_b@example.com", full_name="Tenant B")

    widget_a = create_sample_widget(client, token_a, name="Tenant A Form")
    widget_id = widget_a["id"]
    public_id = widget_a["public_id"]

    # Visitor submits a lead to Tenant A's widget
    sub_resp = client.post(
        "/api/v1/public/submissions",
        json={"widget_id": public_id, "data": {"name": "Lead One", "email": "lead1@visitor.com"}},
    )
    assert sub_resp.status_code == 201
    submission_id = sub_resp.json()["submission_id"]

    # Tenant B cannot see or mutate Tenant A's widget
    assert client.get("/api/v1/widgets", headers={"Authorization": f"Bearer {token_b}"}).json() == []
    assert client.get(f"/api/v1/widgets/{widget_id}", headers={"Authorization": f"Bearer {token_b}"}).status_code == 404
    assert client.patch(
        f"/api/v1/widgets/{widget_id}",
        json={"title": "Hijacked"},
        headers={"Authorization": f"Bearer {token_b}"},
    ).status_code == 404
    assert client.delete(f"/api/v1/widgets/{widget_id}", headers={"Authorization": f"Bearer {token_b}"}).status_code == 404

    # Tenant B cannot see or delete Tenant A's submissions or jobs
    subs_b = client.get("/api/v1/submissions", headers={"Authorization": f"Bearer {token_b}"}).json()
    assert subs_b["total"] == 0
    assert client.get(f"/api/v1/submissions/{submission_id}", headers={"Authorization": f"Bearer {token_b}"}).status_code == 404
    assert client.delete(f"/api/v1/submissions/{submission_id}", headers={"Authorization": f"Bearer {token_b}"}).status_code == 404
    assert client.get("/api/v1/jobs", headers={"Authorization": f"Bearer {token_b}"}).json() == []

    # Tenant A can update and delete their own widget
    patch_resp = client.patch(
        f"/api/v1/widgets/{widget_id}",
        json={"title": "Updated Title"},
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["title"] == "Updated Title"
    assert patch_resp.json()["config_version"] == 2

    del_resp = client.delete(f"/api/v1/widgets/{widget_id}", headers={"Authorization": f"Bearer {token_a}"})
    assert del_resp.status_code == 204
