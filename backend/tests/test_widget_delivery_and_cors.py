from tests.conftest import create_sample_widget, register_and_get_token


def test_snippet_versioned_bundle_and_config_cache_headers(client):
    token, _ = register_and_get_token(client, "delivery@example.com")
    widget = create_sample_widget(client, token, name="Cached Widget")
    public_id = widget["public_id"]

    # Embed snippet contains versioned JS bundle and widget public_id
    snippet_resp = client.get(
        f"/api/v1/widgets/{widget['id']}/snippet",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert snippet_resp.status_code == 200
    snippet = snippet_resp.json()["embed_snippet"]
    assert "<script " in snippet
    assert "widget.v1.js" in snippet
    assert public_id in snippet

    # Versioned JS bundle has immutable long cache + ETag + 304 support
    js_resp = client.get("/assets/widget.v1.js")
    assert js_resp.status_code == 200
    assert "max-age=31536000" in js_resp.headers["cache-control"]
    assert "immutable" in js_resp.headers["cache-control"]
    etag = js_resp.headers["etag"]

    js_304 = client.get("/assets/widget.v1.js", headers={"If-None-Match": etag})
    assert js_304.status_code == 304
    assert client.get("/assets/widget.v999.js").status_code == 404

    # Public config endpoint serves compact payload + short-lived cache + ETag
    cfg_resp = client.get(f"/api/v1/public/widgets/{public_id}/config")
    assert cfg_resp.status_code == 200
    assert "max-age=60" in cfg_resp.headers["cache-control"]
    cfg_etag = cfg_resp.headers["etag"]
    assert cfg_resp.json()["public_id"] == public_id

    cfg_304 = client.get(
        f"/api/v1/public/widgets/{public_id}/config",
        headers={"If-None-Match": cfg_etag},
    )
    assert cfg_304.status_code == 304


def test_cors_preflight_and_second_origin_submission(client):
    token, _ = register_and_get_token(client, "cors@example.com")
    widget = create_sample_widget(client, token)

    preflight = client.options(
        "/api/v1/public/submissions",
        headers={
            "Origin": "http://localhost:5500",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type,idempotency-key",
        },
    )
    assert preflight.status_code == 200
    assert preflight.headers.get("access-control-allow-origin") == "*"

    submit = client.post(
        "/api/v1/public/submissions",
        headers={"Origin": "http://localhost:5500"},
        json={
            "widget_id": widget["public_id"],
            "data": {"name": "Cross Origin", "email": "cross@site.org"},
            "page_url": "http://localhost:5500/",
        },
    )
    assert submit.status_code == 201
    assert submit.headers.get("access-control-allow-origin") == "*"
