# UNFOUND

**Find things worth finding.**

UNFOUND is an India-first independent discovery platform for labels, objects, places, events and art worth a second look. It is an editorial archive, not a marketplace: records link out to the official brand or organiser website, and nothing is auto-published from research scores or public submissions.

The project combines a public catalogue and editorial frontend with an admin-only research pipeline, image review, and a separate Sale Radar service for evidence-based discount verification.

## Repository layout

| Path | Purpose |
| --- | --- |
| `backend/backend` | FastAPI modular monolith: catalogue, search, collections, saves, submissions, auth, admin, intelligence bridge, image engine, Sale Radar integration |
| `frontend` | React + TypeScript public site and admin consoles (Research Console, Photo Check, Sale Radar) |
| `unfound-intelligence-engine` | Standalone research engine: source discovery, crawling, extraction, evidence, review and publish previews |
| `unfound-sale-radar` | Standalone Sale Radar engine: official-store offer verification and evidence |
| `unfound-generative-typography-engine` | Separate typography/visual experiment package |
| `backend/backend/docs` | Architecture, API contract, security, image engine and Sale Radar notes |

## Tech stack

- **Backend:** Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 async, Alembic, PostgreSQL, asyncpg
- **Auth and security:** JWT access tokens, bcrypt password hashing, role-based admin access, in-memory rate limiting, URL/SSRF validation
- **Frontend:** React 18, TypeScript, Vite 7, lucide-react, hand-written CSS
- **Research services:** Python packages with their own SQLite stores; the backend imports them through explicit service adapters
- **Tests:** pytest (backend, isolated `*_test` database), TypeScript typecheck and Vite production build

## Local setup

### Prerequisites

- Python 3.12+
- Node.js 22+ and npm
- PostgreSQL 14+ with the `pg_trgm` and `unaccent` extensions
- No paid APIs or cloud services are required for local development

### 1. Backend

```bash
cd backend/backend
python -m venv .venv

# Windows
.venv\Scripts\activate
# macOS/Linux
# source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env        # Windows: copy .env.example .env
```

Edit `.env` for your local database and set a real `SECRET_KEY`:

```dotenv
DATABASE_URL=postgresql+asyncpg://unfound:unfound_dev@localhost:5432/unfound
SECRET_KEY=replace-with-a-random-value
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

Create the database and extensions, then run migrations:

```bash
psql -d unfound -c "CREATE EXTENSION IF NOT EXISTS pg_trgm; CREATE EXTENSION IF NOT EXISTS unaccent;"
alembic upgrade head
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

The API is at `http://127.0.0.1:8000`. In development, health is at `/api/v1/health` and API docs are at `/docs`.

On Windows, `python scripts/run_local.py` can start an embedded PostgreSQL instance, apply migrations and serve the API. It is development-only; do not use it in production. Fictional demo fixtures are opt-in with `SEED_DEV_FIXTURES=true`.

### 2. Frontend

```bash
cd frontend
npm install
cp .env.example .env        # Windows: copy .env.example .env
npm run dev
```

The site is at `http://127.0.0.1:5173`. `VITE_API_BASE_URL` should point at the backend API prefix, for example `http://localhost:8000/api/v1`.

### 3. Admin access

The research and photo-review consoles are restricted to admin or moderator accounts. Register a normal account, then promote it from the backend directory:

```bash
python -m scripts.promote_admin you@example.com
# or: python -m scripts.promote_admin you@example.com --role moderator
```

Sign in at `/auth`; admin accounts are routed to `/admin/research`. Photo Check lives at `/admin/photo-check`.

### 4. Optional research services

- **Intelligence Engine:** set `INTELLIGENCE_ENGINE_PATH` and `INTELLIGENCE_DATABASE_URL` in the backend `.env`. The engine keeps its own research store; publishing into the public catalogue remains an explicit admin action.
- **Sale Radar:** start the standalone service with `python scripts/run_sale_radar.py` (defaults to `http://127.0.0.1:8010`), then set `SALE_RADAR_MODE=live` and `SALE_RADAR_BASE_URL` in the backend `.env`.

## Tests and builds

```bash
cd backend/backend
.venv/Scripts/python -m pytest        # Windows
# .venv/bin/python -m pytest          # macOS/Linux

cd frontend
npm run typecheck
npm run build
```

The backend test suite uses a dedicated `*_test` database derived from `DATABASE_URL`; it must never point at the development database.

## Data and media

Local `.env` files, PostgreSQL data directories, SQLite research stores, generated exports, downloaded static media and build output are intentionally ignored by Git. A fresh checkout starts with code and migrations only; verified catalogue data is populated through the research and review workflow, and runtime media is served from the backend `static` directory.

Do not commit credentials, tokens, private user data or unverified catalogue records.
