# FlyRank Embeddable Widget & Lead-Capture Platform

A multi-tenant, locally runnable lead-capture and embeddable widget platform built with **Python FastAPI**, **React + Tailwind CSS**, **PostgreSQL**, **SQLAlchemy**, **Alembic**, **JWT**, and **Pytest** — orchestrated entirely via **Docker Compose** with zero cloud or paid dependencies.

---

## Architecture Overview

```text
+-----------------------------------+        +-----------------------------------+
|  Owner Dashboard (React/Tailwind) |        |  External Customer Site (:5500)   |
|  http://localhost:3000            |        |  Plain HTML + <script> Embed      |
+-----------------+-----------------+        +-----------------+-----------------+
                  |                                            |
                  | JWT Bearer Auth                            | 1. GET /assets/widget.v1.js (immutable cache)
                  | CRUD / Analytics / Jobs                    | 2. GET /api/v1/public/widgets/:id/config (max-age=60)
                  v                                            | 3. OPTIONS + POST /api/v1/public/submissions (CORS)
+--------------------------------------------------------------v----------------------------------+
|                              FastAPI Backend (http://localhost:8000)                            |
|                                                                                                 |
|  [CORSMiddleware] -> [PayloadLimitMiddleware (413)] -> [Routers]                                |
|                                                          |                                      |
|   Authenticated Path:                                    |  Public Ingestion Path:              |
|   - AuthService (bcrypt + JWT)                           |  - SlidingWindowRateLimiter (429)    |
|   - WidgetService (tenant-isolated CRUD + snippet)       |  - Honeypot Check (silent 202 drop)  |
|   - AnalyticsService (summary, time-series, geo)         |  - Idempotency-Key Check (409/replay)|
|                                                          |  - Pydantic + Schema Validation (422)|
|                                                          |  - GeoService: ip-api -> ipapi.co    |
|                                                          |    -> graceful degrade (store anyway)|
|                                                          v                                      |
|                                               PostgreSQL 16 (:5432)                             |
|                                  (users, widgets, submissions, idempotency_keys,                |
|                                   background_jobs)                                              |
+------------------------------------------------------------------+------------------------------+
                                                                   |
                                                                   v
                                          +----------------------------------------+
                                          | Background Worker (app.worker)         |
                                          | - Polls background_jobs (SKIP LOCKED)  |
                                          | - Email (console/Mailpit) & Webhooks   |
                                          | - Exponential backoff + FAILURE_ALERT  |
                                          +----------------------------------------+
```

---

## Features Implemented

1. **User Registration & Login**: `bcrypt` password hashing + `HS256` JWT Bearer authentication (`POST /api/v1/auth/register`, `POST /api/v1/auth/login`, `GET /api/v1/auth/me`).
2. **Widget Management (Multi-Tenant CRUD)**: Create, edit, toggle active status, and delete `signup_form`, `contact_form`, or `cta_popover` widgets. All queries filter by `owner_id` so Tenant A can never view or modify Tenant B's widgets, leads, or jobs.
3. **One-Line JavaScript Embed Snippets**: Generates `<script src="http://localhost:8000/assets/widget.v1.js?id=<public_id>" defer></script>` (and supports `/widget.js?id=<public_id>`).
4. **Fast, Cached Widget Delivery**:
   - Versioned Shadow DOM bundle `/assets/widget.v1.js` with `Cache-Control: public, max-age=31536000, immutable` and `ETag` (`304 Not Modified`).
   - Compact public config `/api/v1/public/widgets/{public_id}/config` with `Cache-Control: public, max-age=60, stale-while-revalidate=30` and `ETag`.
5. **Cross-Origin External Site Embedding**: Plain HTML test page at `http://localhost:5500` embeds live widgets via Shadow DOM with zero style leakage.
6. **CORS, Validation & Payload Guard**:
   - Explicit `CORSMiddleware` handling `OPTIONS` preflight and cross-origin `POST`s.
   - `PayloadLimitMiddleware` enforces `MAX_SUBMISSION_BYTES` (`16384` bytes -> `413 Payload Too Large`).
   - Strict Pydantic + per-widget schema validation (`422` JSON errors, never `500`).
7. **Rate Limiting**: Thread-safe sliding-window rate limiter per IP and per widget returning `429 Too Many Requests` + `Retry-After` under burst traffic while continuing to serve legitimate traffic.
8. **Honeypot Spam Protection**: Hidden `_hp_website` field silently drops bot submissions (`202 Accepted`, zero DB row stored, increments `spam_blocked_count`).
9. **Geo Enrichment with Fallback Chain**: `ip-api.com` (Provider A) -> `ipapi.co` (Provider B) -> graceful degradation (`geo_status="unavailable"`). Supports `live`, `mock`, and `down` modes for deterministic verification.
10. **Idempotency**: Optional `Idempotency-Key` header prevents duplicate submissions and duplicate background jobs on client retries (`409 Conflict` on payload mismatch).
11. **Background Jobs with Retries & Safe Failure Handling**: PostgreSQL-backed `background_jobs` queue processed by `flyrank-worker` using `FOR UPDATE SKIP LOCKED`, exponential backoff (`2^attempts`), and `FAILURE_ALERT` logs. Email/webhook failures never fail lead ingestion.
12. **Owner Dashboard & Analytics**: Responsive React + Tailwind CSS dashboard (`http://localhost:3000`) with KPI cards, 14-day submissions chart, per-widget stats, geo breakdown, searchable/filterable leads table with CSV export, and job retry/provider simulation controls.

---

## Quick Start (Local Docker Compose)

### 1. Configure Environment
```bash
cp .env.example .env
```
*(PowerShell: `Copy-Item .env.example .env`)*

### 2. Start All Services (One Command)
```bash
docker compose up -d --build
```
This starts:
- **PostgreSQL 16** on `localhost:5432`
- **FastAPI Backend** on `http://localhost:8000` (automatically runs `alembic upgrade head` on boot)
- **Background Job Worker** (`python -m app.worker`)
- **React + Tailwind Owner Dashboard** on `http://localhost:3000`
- **External Second-Origin Customer Site** on `http://localhost:5500`
- **Mailpit** local SMTP catcher on `http://localhost:8025` (SMTP `:1025`)

### 3. Seed Demo Data
```bash
docker compose exec -T backend python -m app.seed
```
Demo account credentials:
- **Email**: `demo@flyrank.local`
- **Password**: `FlyRankDemo123!`

### 4. Run Automated Tests
```bash
docker compose exec -T backend pytest -v
```

---

## Key API Endpoints

| Path | Method | Auth | Purpose |
| --- | --- | --- | --- |
| `/health` | `GET` | Public | Health + DB connectivity check |
| `/api/v1/auth/register` | `POST` | Public | Register tenant account, return JWT |
| `/api/v1/auth/login` | `POST` | Public | Login, return JWT |
| `/api/v1/auth/me` | `GET` | JWT | Current user profile |
| `/api/v1/widgets` | `GET`, `POST` | JWT | List / create tenant widgets |
| `/api/v1/widgets/{id}` | `GET`, `PATCH`, `DELETE` | JWT | Read / update / delete tenant widget |
| `/api/v1/widgets/{id}/snippet` | `GET` | JWT | Generate one-line `<script>` snippet |
| `/assets/widget.v1.js` | `GET` | Public | Immutable cached widget JS bundle |
| `/api/v1/public/widgets/{public_id}/config` | `GET` | Public | Cached widget config (`ETag` + `max-age=60`) |
| `/api/v1/public/submissions` | `POST`, `OPTIONS` | Public | Hardened cross-origin lead submission |
| `/api/v1/dashboard/summary` | `GET` | JWT | Tenant KPI summary |
| `/api/v1/dashboard/analytics` | `GET` | JWT | Time-series, per-widget, geo & job stats |
| `/api/v1/submissions` | `GET` | JWT | Paginated, filterable leads list |
| `/api/v1/jobs` | `GET` | JWT | Tenant background job queue |
| `/api/v1/jobs/{id}/retry` | `POST` | JWT | Manually retry a failed background job |
| `/api/v1/system/providers` | `GET`, `POST` | JWT | Toggle geo/email modes when `ENABLE_TEST_CONTROLS=true` |

---

## Limitations & Scope Notes

- **Single-node in-memory rate limiter**: `SlidingWindowRateLimiter` stores sliding-window timestamps in process memory for low latency without requiring Redis. Scaling horizontally across multiple backend replicas would require moving rate-limit state to PostgreSQL or a shared store.
- **Public submission rate limit vs. trusted proxies**: `extract_client_ip` reads `X-Forwarded-For` to make local testing of geo enrichment (`8.8.8.8`, `1.1.1.1`) straightforward; in internet-facing deployments behind a reverse proxy, `X-Forwarded-For` should only be trusted from known proxy IPs.
- **Local runtime verification**: Project files were authored cleanly and completely, while Docker/Python/Node execution must be run on a workstation with Docker Desktop (or Python 3.12 + Node 20) installed. See [EVIDENCE.md](file:///c:/Users/vk557/Downloads/flyrank-capstone-widget-platform/EVIDENCE.md) for the exact verification suite.
