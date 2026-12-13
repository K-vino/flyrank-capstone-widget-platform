# FlyRank Widget Platform

A local-first lead capture platform with a responsive React dashboard, FastAPI API, PostgreSQL, SQLAlchemy, Alembic, and a JavaScript/iframe widget embed.

## Run locally

Requirements: Docker Engine and Docker Compose. The complete app runs locally; no hosted services or paid APIs are required.

```sh
cp .env.example .env
```

Edit `.env` and set unique local values for `POSTGRES_PASSWORD` and `JWT_SECRET`. Then start the app:

```sh
docker compose up --build
```

Open the dashboard at <http://localhost:5173>, register an account, and create a widget. The API docs are available at <http://localhost:8000/docs>. Database data stays in the local `postgres_data` Docker volume. To reset all local application data, run `docker compose down -v`.

The API is also available on the host at `http://localhost:8000`. Set `PUBLIC_BASE_URL` to the public URL of your local API when using an alternate host/port, and set `CORS_ORIGINS` to the dashboard origin(s).

## What is included

- Password-hashed registration and login with expiring JWT access tokens.
- Tenant-scoped widget CRUD, lead lists, and dashboard analytics.
- Copyable JavaScript snippets that mount responsive, sandbox-origin forms in iframes.
- Public lead submission validation, per-IP rate limiting, honeypot filtering, and idempotency keys.
- IP geolocation via ipapi.co with ipwho.is fallback. Private/local IPs are not sent to either provider; geographic fields remain empty if both providers fail.
- Optional SMTP email notifications and webhook delivery. Both use bounded retries and short timeouts; webhooks also disable redirects and require an explicit host allowlist (`WEBHOOK_ALLOWED_HOSTS`, comma-separated). Delivery remains disabled unless an administrator configures SMTP or the allowlist. Do not allowlist untrusted hosts.
- Alembic schema migration and automated backend tests.

## Development

Backend tests can be run locally in a Python environment:

```sh
python -m venv .venv
. .venv/bin/activate
pip install -r backend/requirements.txt
cd backend
pytest
```

The frontend is scaffolded with Vite and can be run with `cd frontend && npm install && npm run dev`. Set `VITE_API_BASE_URL` if the API is not at `http://localhost:8000`.

## Capstone references

- [capstone.yaml](capstone.yaml) describes the project and requirements.
- [EVIDENCE.md](EVIDENCE.md) maps implemented requirements to project paths and local checks.
- [BUILDLOG.md](BUILDLOG.md) records implementation and verification notes.

The referenced FlyRank Capstone PDF was not present in the repository or task attachments available to this implementation. The project follows the written requirements; provide the PDF if any additional rubric-specific requirements need to be applied.
