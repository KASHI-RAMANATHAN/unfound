# UNFOUND Architecture

## Style

**Modular monolith** — single FastAPI process, domain modules under `app/modules/`, shared core under `app/core/`.

```
backend/
  app/
    main.py              # Application factory, CORS, rate limit, lifespan
    core/                # config, database, enums, errors, logging
    api/v1/              # HTTP routers
    modules/             # Domain: brands, products, events, users, auth,
                         # collections, submissions, sources, search,
                         # ingestion, admin, security, analytics, evidence
    workers/             # Idempotent background tasks (no Redis/Celery)
  migrations/            # Alembic
  scripts/seed_dev.py    # DEV-ONLY fictional fixtures
  tests/
  docs/
```

## Data flow

1. **Public catalogue** — published brands/products/events only  
2. **Search** — deterministic query parse → hard filters → ranking → diversify  
3. **Auth** — bcrypt + JWT; roles from DB  
4. **Saves/collections** — ownership checks server-side  
5. **Submissions** → moderation queue (never auto-publish)  
6. **Ingestion** — permission-gated via Source registry  
7. **Workers** — expire events, health/freshness markers  

## Ranking

`score = 0.35·intent + 0.25·taste + 0.20·budget + 0.10·evidence + 0.10·freshness`

Hard filters first. Max results per brand configurable. `personalised=true` only when preferences supplied.

## Database

PostgreSQL with SQLAlchemy 2 async + asyncpg. Extensions: `pg_trgm`, `unaccent`. FTS columns present for future enrichment; current search combines structured filters + trigram/name matching + ranking.
