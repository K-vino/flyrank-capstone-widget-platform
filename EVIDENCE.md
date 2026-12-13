# Verification Evidence (`EVIDENCE.md`)

> **Environment note:** This repository was built in a workspace where `docker`, `python`, and `node` runtimes were not installed, so live command outputs have **not** been fabricated below. Once you start the stack on a machine with Docker (`docker compose up -d --build` and `docker compose exec -T backend python -m app.seed`), run each verification command below and paste the real terminal output under each item.

---

## Widget Management

- [ ] **Authenticated CRUD endpoints for widgets; requests without valid auth are rejected.**
  - Automated test: `backend/tests/test_auth_and_tenancy.py::test_auth_lifecycle_and_unauthenticated_rejections`
  - Command:
    ```bash
    docker compose exec -T backend pytest tests/test_auth_and_tenancy.py -v
    ```

- [ ] **Multi-tenant isolation proven: tenant A cannot read or modify tenant B's widgets or submissions.**
  - Automated test: `backend/tests/test_auth_and_tenancy.py::test_widget_crud_and_multi_tenant_isolation`
  - Command:
    ```bash
    docker compose exec -T backend pytest tests/test_auth_and_tenancy.py::test_widget_crud_and_multi_tenant_isolation -v
    ```

- [ ] **Embed snippet generated per widget.**
  - Automated test: `backend/tests/test_widget_delivery_and_cors.py::test_snippet_versioned_bundle_and_config_cache_headers`
  - Curl check (replace `$TOKEN` and `$WIDGET_ID`):
    ```bash
    curl -s http://localhost:8000/api/v1/widgets/$WIDGET_ID/snippet -H "Authorization: Bearer $TOKEN"
    ```

---

## Widget Delivery

- [ ] **Public config endpoint serves a small payload with correct HTTP cache headers.**
  - Command:
    ```bash
    curl -i http://localhost:8000/api/v1/public/widgets/wgt_demo_signup/config
    ```
  - Expected headers: `Cache-Control: public, max-age=60, stale-while-revalidate=30`, `ETag: "wgt-wgt_demo_signup-v1"`.

- [ ] **Widget JavaScript is served as a versioned bundle (new version = new URL or cache-bust).**
  - Command:
    ```bash
    curl -i http://localhost:8000/assets/widget.v1.js | head -n 15
    ```
  - Expected headers: `Cache-Control: public, max-age=31536000, immutable`, `ETag`.

- [ ] **The widget renders on a page served from a different origin than your API.**
  - Open `http://localhost:5500` (customer site origin) while API runs on `http://localhost:8000` and confirm `wgt_demo_signup`, `wgt_demo_contact`, and `wgt_demo_popover` render and submit cross-origin.

---

## Public Submission API

- [ ] **Cross-origin submissions work: CORS headers correct, preflight (`OPTIONS`) handled.**
  - Automated test: `backend/tests/test_widget_delivery_and_cors.py::test_cors_preflight_and_second_origin_submission`
  - Curl preflight + POST:
    ```bash
    curl -i -X OPTIONS http://localhost:8000/api/v1/public/submissions \
      -H "Origin: http://localhost:5500" \
      -H "Access-Control-Request-Method: POST" \
      -H "Access-Control-Request-Headers: content-type,idempotency-key"
    ```

- [ ] **All incoming input validated; malformed and oversized payloads rejected with appropriate 4xx codes and JSON errors.**
  - Automated test: `backend/tests/test_submissions_validation_and_abuse.py::test_validation_and_oversized_payload_return_clean_4xx`
  - Curl malformed check:
    ```bash
    curl -i -X POST http://localhost:8000/api/v1/public/submissions \
      -H "Content-Type: application/json" -d "{bad json"
    ```

- [ ] **Valid submissions stored safely, linked to the right widget and tenant.**
  - Automated test: `backend/tests/test_dashboard_analytics.py::test_dashboard_summary_analytics_and_filtering`

---

## Abuse Protection

- [ ] **Rate limiting per IP and/or per widget returns `429` under a burst — and the API keeps serving legitimate traffic.**
  - Automated test: `backend/tests/test_submissions_validation_and_abuse.py::test_rate_limiting_returns_429_and_service_keeps_serving`
  - Burst check:
    ```bash
    for i in $(seq 1 13); do
      curl -s -o /dev/null -w "%{http_code}\n" -X POST http://localhost:8000/api/v1/public/submissions \
        -H "Content-Type: application/json" \
        -d "{\"widget_id\":\"wgt_demo_signup\",\"data\":{\"email\":\"burst$i@test.com\"}}"
    done
    ```

- [ ] **At least one spam-prevention technique (honeypot field, token, or heuristic) demonstrably blocks a spam submission.**
  - Automated test: `backend/tests/test_submissions_validation_and_abuse.py::test_honeypot_blocks_bot_silently_without_storing`
  - Curl check:
    ```bash
    curl -i -X POST http://localhost:8000/api/v1/public/submissions \
      -H "Content-Type: application/json" \
      -d '{"widget_id":"wgt_demo_signup","data":{"email":"bot@spam.net","_hp_website":"http://spam.biz"},"honeypot":"http://spam.biz"}'
    ```

---

## Enrichment & Safe Side Effects

- [ ] **IP->geo enrichment uses a provider fallback chain: provider A down -> provider B answers -> submission enriched.**
  - Automated test: `backend/tests/test_geo_fallback_and_side_effects.py::test_geo_enrichment_fallback_chain_and_graceful_degradation`

- [ ] **All providers down -> submission still succeeds (without geo). Degrade, never fail.**
  - Covered by `test_geo_enrichment_fallback_chain_and_graceful_degradation` (and togglable live via `POST /api/v1/system/providers`).

- [ ] **A failing confirmation email / webhook does not prevent the submission from being stored.**
  - Automated test: `backend/tests/test_geo_fallback_and_side_effects.py::test_side_effect_failure_does_not_break_submission_and_retries_alert`
  - Automated idempotency & job retry test: `backend/tests/test_idempotency_and_jobs.py`

---

## Documentation

- [ ] **README with architecture diagram, setup instructions, and API documentation; the required files from Section 11 present.**
  - Files present in repository: `README.md`, `DESIGN.md`, `capstone.yaml`, `EVIDENCE.md`, `BUILDLOG.md`, `.env.example`, `.gitignore`, `LICENSE`.
