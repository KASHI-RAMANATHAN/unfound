# UNFOUND Backend

**Find things worth finding.** — India-first independent discovery platform for brands, products, designers, culture and local events.

Version **0.5.0** · Modular monolith · FastAPI · PostgreSQL · SQLAlchemy 2.x · Alembic

## What this is

- Brand / product / event **discovery** (not a marketplace; no checkout)
- Editorial curation, personal collections, local events
- Users visit official brand and organiser websites

## Requirements

- Python 3.12+
- PostgreSQL 14+ with `pg_trgm` and `unaccent` extensions
- No mandatory paid APIs or cloud services

## Local setup

```bash
# 1. Database
sudo -u postgres createuser unfound -P   # password: unfound_dev
sudo -u postgres createdb -O unfound unfound
sudo -u postgres psql -d unfound -c "CREATE EXTENSION IF NOT EXISTS pg_trgm; CREATE EXTENSION IF NOT EXISTS unaccent;"

# 2. App
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit SECRET_KEY in .env for anything beyond local dev

# 3. Migrate
export PYTHONPATH=$(pwd)
alembic upgrade head

# 4. Optional DEV seed (fictional data only)
python scripts/seed_dev.py

# 5. Run
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- API docs: http://localhost:8000/docs  
- Health: http://localhost:8000/api/v1/health  
- OpenAPI JSON: http://localhost:8000/openapi.json  

## Production

`APP_ENV=production` fails closed at startup unless the deployment is configured
safely. Set at least:

```bash
APP_ENV=production
DEBUG=false
SECRET_KEY=$(openssl rand -hex 32)   # 32+ random characters, never the dev placeholder
CORS_ORIGINS=https://your-frontend.example   # explicit HTTPS origins only; localhost and * are rejected
```

Run migrations before starting one or more workers behind a TLS-terminating
reverse proxy; do not use `scripts/run_local.py` (local embedded Postgres) or
`--reload` in production:

```bash
export PYTHONPATH=$(pwd)
alembic upgrade head
uvicorn app.main:app --host 127.0.0.1 --port 8000 --proxy-headers --forwarded-allow-ips=127.0.0.1
```

In production `/docs`, `/redoc` and `/openapi.json` are disabled and the root
endpoint does not advertise docs.

## Tests

```bash
export PYTHONPATH=$(pwd)
pytest
```

## Workers

```bash
python -m app.workers.tasks
```

Idempotent tasks: event expiry, brand freshness touch, source health.

## Documentation

| File | Content |
|------|---------|
| `docs/API_CONTRACT.md` | Full endpoint contract |
| `docs/SALE_RADAR.md` | Sale Radar integration, modes and startup |
| `docs/IMAGE_ENGINE.md` | Image Engine integration, endpoints, provenance and approval |
| `docs/ARCHITECTURE.md` | System design |
| `docs/SECURITY.md` | Security model |
| `.env.example` | Configuration template |

## Design principles

- Budget ₹0 — open source + free local stack
- No unauthorised scraping; Source registry gates ingestion
- Never invent prices, availability or events
- Never auto-publish from scores or user submissions
- Private collections never leak
- Browsing works without registration

## Licence / attribution

Respect source permissions, robots.txt, rate limits and image licences for any real content you add.
