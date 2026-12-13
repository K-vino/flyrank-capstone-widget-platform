# Build Log (`BUILDLOG.md`)

An honest log of how the FlyRank Embeddable Widget & Lead-Capture Platform was designed, built, and where AI assistance helped or required manual engineering adjustments.

## Phase 1 — Design & Repository Setup
- **What was built**: `DESIGN.md`, `.gitignore`, `.env.example`, `LICENSE`.
- **Design decisions**: Separated the API into three distinct request flows (authenticated owner CRUD/dashboard, public cached widget delivery, and hardened cross-origin submission ingestion) so CORS, caching, rate limiting, and tenant checks stay isolated and easy to reason about.
- **Explicit non-goal**: No hosted drag-and-drop website builder or external cloud infrastructure (AWS/GCP/Azure).

## Phase 2 — Persistence, Auth & Hardened Submission Path
- **What was built**: SQLAlchemy 2.0 models (`User`, `Widget`, `Submission`, `IdempotencyKey`, `BackgroundJob`), Alembic initial migration, JWT Bearer auth using `bcrypt`, `PayloadLimitMiddleware`, `SlidingWindowRateLimiter`, `GeoService` (`ip-api.com` -> `ipapi.co` fallback chain), honeypot check, and PostgreSQL-backed `BackgroundJob` queue with exponential backoff retries.
- **Where AI assistance needed correction/care**:
  - *Middleware ordering in FastAPI/Starlette*: Initially easy to place `PayloadLimitMiddleware` outside `CORSMiddleware`, which would strip `Access-Control-Allow-Origin` from `413 Payload Too Large` responses. Verified Starlette middleware registration order (`PayloadLimitMiddleware` added first, `CORSMiddleware` added second so CORS wraps all error responses).
  - *Rate limiter vs. Probe 3*: Made rate limits configurable per-IP and per-widget (`RATE_LIMIT_WIDGET_MAX=10`, `RATE_LIMIT_IP_MAX=20` per 10s window) so flooding a single widget triggers `429` while other endpoints/widgets continue operating cleanly.
  - *SQLAlchemy portability*: Used `Uuid` and `JSON().with_variant(JSONB(), "postgresql")` so production/Docker runs on PostgreSQL 16 while Pytest can also run cleanly against SQLite if needed.

## Phase 3 — Embeddable JS Bundle, Customer Test Site, React Dashboard & Verification Suite
- **What was built**:
  - `backend/app/static/widget.v1.js`: Shadow DOM embeddable widget supporting `signup_form`, `contact_form`, and `cta_popover`, hidden `_hp_website` honeypot, and automatic `Idempotency-Key` generation per form attempt.
  - `customer-site/index.html`: Second-origin plain HTML page on `:5500`.
  - `frontend/`: React + Tailwind CSS dashboard (`OverviewTab`, `WidgetsTab`, `LeadsTab`, `JobsHealthTab`, `AuthView`).
  - `backend/tests/`: 6 Pytest test modules covering auth/tenancy, caching/CORS, validation/413/429/honeypot, geo fallback, failing side effects, idempotency, and analytics.
- **Honest environment note**: Because Docker, Python, and Node.js were not installed in the build environment where these files were generated, live execution of `docker compose up` and `pytest` could not be performed during authoring and remains pending execution in a local Docker/Python environment.
