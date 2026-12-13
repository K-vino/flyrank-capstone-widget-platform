# Requirement evidence

| Requirement | Implementation evidence | Local verification |
|---|---|---|
| Local PostgreSQL and Docker Compose | `docker-compose.yml`, `backend/Dockerfile`, `.env.example` | `docker compose up --build` |
| SQLAlchemy and Alembic | `backend/app/models.py`, `backend/alembic/versions/0001_initial.py` | Migration runs when the API container starts |
| Registration, login, JWT | `backend/app/main.py`, `backend/app/security.py` | `backend/tests/test_platform.py::test_auth_validation_and_missing_token` |
| Tenant-scoped widget CRUD | `backend/app/main.py` | `backend/tests/test_platform.py::test_widget_tenant_isolation_crud_and_snippet` |
| Embed script and external form | `backend/app/main.py` (`/api/embed/{id}.js`, `/embed/{id}`) | Create a widget and open its copied script from a website |
| Lead collection, analytics, idempotency | `backend/app/main.py`, `backend/app/models.py` | `backend/tests/test_platform.py::test_public_lead_is_idempotent_and_honeypot_is_discarded` |
| Input validation, rate limiting, honeypot | `backend/app/schemas.py`, `backend/app/main.py` | Automated API tests; public lead endpoint limit is 10/minute/IP |
| Geo providers and fallback | `backend/app/enrichment.py` | `backend/tests/test_platform.py::test_geo_skips_local_addresses_and_falls_back_to_second_provider` |
| Background email/webhook retries and safe failure | `backend/app/jobs.py`, `backend/app/models.py` | SMTP is opt-in; webhooks require explicit allowlist; both use 3-second timeouts and at most 3 attempts |
| Responsive dashboard | `frontend/src/App.jsx`, `frontend/src/App.css` | `cd frontend && npm run build` |
| Automated backend tests | `backend/tests/` | `cd backend && pytest` |

The requested PDF rubric was not available among the repository files or task attachments, so PDF-specific requirements cannot be independently verified here.
