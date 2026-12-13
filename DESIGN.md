# FlyRank Embeddable Widget & Lead-Capture Platform — Design Document

## 1. Problem Statement
Customers want to embed lead-capture widgets (signup forms, contact forms, CTA popovers) on any third-party website with a single `<script>` tag. Because these widgets execute inside untrusted browsers on external origins, the backend must handle three distinct traffic classes safely:
1. **Authenticated tenant management** — customers define, customize, and delete widgets and inspect only their own leads.
2. **Fast, cached public delivery** — external pages fetch a versioned widget bundle and compact widget configuration with HTTP caching headers.
3. **Hardened public ingestion** — visitor form submissions arrive cross-origin (`CORS` + `OPTIONS` preflight) and must be boundary-validated, rate-limited, spam-filtered, idempotent, geo-enriched with graceful fallback, persisted in PostgreSQL, and processed asynchronously for non-critical side effects (email/webhooks) that never break lead capture.

## 2. Data Model (PostgreSQL + SQLAlchemy + Alembic)
- **`users`**: `id` (UUID PK), `email` (unique, indexed), `password_hash`, `full_name`, `company_name`, `created_at`.
- **`widgets`**: `id` (UUID PK), `public_id` (short slug, unique, indexed), `owner_id` (UUID FK -> `users.id`, indexed), `name`, `widget_type` (`signup_form` | `contact_form` | `cta_popover`), `title`, `description`, `button_text`, `fields_schema` (JSONB), `display_options` (JSONB), `allowed_origins` (JSONB), `webhook_url`, `notification_email`, `is_active`, `config_version`, `spam_blocked_count`, `created_at`, `updated_at`.
- **`submissions`**: `id` (UUID PK), `widget_id` (UUID FK -> `widgets.id`, indexed), `owner_id` (UUID FK -> `users.id`, indexed for fast tenant queries), `payload` (JSONB), `visitor_ip`, `user_agent`, `page_url`, `geo_country`, `geo_country_code`, `geo_region`, `geo_city`, `geo_provider`, `geo_status`, `idempotency_key`, `created_at` (indexed `(owner_id, created_at)` and `(widget_id, created_at)`).
- **`idempotency_keys`**: `id` (UUID PK), `widget_id` (UUID FK -> `widgets.id`), `key` (string), `request_hash` (SHA-256), `status_code` (int), `response_body` (JSONB), `created_at`; unique index on `(widget_id, key)`.
- **`background_jobs`**: `id` (UUID PK), `tenant_id` (UUID FK -> `users.id`, indexed), `widget_id` (UUID FK -> `widgets.id`), `submission_id` (UUID FK -> `submissions.id`), `job_type` (`send_confirmation_email` | `deliver_webhook`), `job_key` (unique string for retry idempotency), `payload` (JSONB), `status` (`pending` | `processing` | `retrying` | `succeeded` | `failed_permanent`), `attempts`, `max_attempts`, `next_run_at` (indexed), `last_error`, `created_at`, `updated_at`.

## 3. API Surface
### Authenticated Owner API (`/api/v1/...`, `Authorization: Bearer <JWT>`)
- `POST /api/v1/auth/register`, `POST /api/v1/auth/login`, `GET /api/v1/auth/me`
- `GET /api/v1/widgets`, `POST /api/v1/widgets`, `GET /api/v1/widgets/{id}`, `PATCH /api/v1/widgets/{id}`, `DELETE /api/v1/widgets/{id}`, `GET /api/v1/widgets/{id}/snippet`
- `GET /api/v1/submissions`, `GET /api/v1/submissions/{id}`, `DELETE /api/v1/submissions/{id}`
- `GET /api/v1/dashboard/summary`, `GET /api/v1/dashboard/analytics`
- `GET /api/v1/jobs`, `POST /api/v1/jobs/{id}/retry`

### Public Delivery & Ingestion API (CORS enabled, cached where public)
- `GET /assets/widget.{version}.js` — versioned widget script (`Cache-Control: public, max-age=31536000, immutable`, `ETag`)
- `GET /widget.js?id={public_id}` — convenience loader endpoint (`Cache-Control: public, max-age=300`)
- `GET /api/v1/public/widgets/{public_id}/config` — widget configuration (`Cache-Control: public, max-age=60, stale-while-revalidate=30`, `ETag`, `304` support)
- `POST /api/v1/public/submissions` (+ `OPTIONS`) — validated, rate-limited, honeypot-filtered, idempotent lead ingestion with geo fallback and background job dispatch.

## 4. Layered Architecture Sketch
```
HTTP Layer (FastAPI Routers, CORS, Payload Size Guard, Rate Limiter, Pydantic Schemas)
    ↓
Service Layer (AuthService, WidgetService, SubmissionService, GeoService[A->B], JobDispatcher, AnalyticsService)
    ↓
Data / Persistence Layer (SQLAlchemy Models, Tenant-Scoped Queries, PostgreSQL + Alembic)
    ↓
Async Worker Process (PostgreSQL SKIP LOCKED Job Polling, Exponential Backoff Retries, Failure Alerts)
```

## 5. Explicit Non-Goal
This capstone explicitly **does not** implement a hosted drag-and-drop visual page builder, custom domain CNAME provisioning, or external cloud CDN/queue infrastructure (AWS S3/CloudFront/SQS). All assets, data, and background jobs run locally via Docker Compose and PostgreSQL.
