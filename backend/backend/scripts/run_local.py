"""Local-only dev launcher (this machine has no Postgres service/Docker).

Starts an embedded Postgres via `pgserver`, writes DATABASE_URL to
backend/.env if not already set, applies Alembic migrations, optionally seeds
fictional dev fixtures (SEED_DEV_FIXTURES=true), then serves the API.

Production deployments should use a real Postgres + `alembic upgrade head`
+ `uvicorn app.main:app`. Do not use this script in production.
"""
import os
import subprocess
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))
os.chdir(BACKEND_DIR)

PGDATA = BACKEND_DIR / ".pgdata-local"
PORT = 5433


def ensure_env(database_url: str) -> None:
    env_path = BACKEND_DIR / ".env"
    existing = env_path.read_text(encoding="utf-8") if env_path.exists() else ""
    if "DATABASE_URL=" in existing:
        # Update DATABASE_URL to the actual embedded-postgres URL (port is random on Windows)
        lines = existing.splitlines()
        lines = [f"DATABASE_URL={database_url}" if l.startswith("DATABASE_URL=") else l for l in lines]
        env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"Updated {env_path} DATABASE_URL={database_url}")
        return
    lines = [
        "APP_NAME=UNFOUND",
        "APP_ENV=development",
        "DEBUG=true",
        "API_V1_PREFIX=/api/v1",
        "SECRET_KEY=dev-only-change-me-use-openssl-rand-hex-32",
        "ACCESS_TOKEN_EXPIRE_MINUTES=1440",
        f"DATABASE_URL={database_url}",
        "DATABASE_ECHO=false",
        "CORS_ORIGINS=http://localhost:5173,http://localhost:4173",
        "LOG_LEVEL=INFO",
        "RATE_LIMIT_REQUESTS=120",
        "RATE_LIMIT_WINDOW_SECONDS=60",
        "",
    ]
    env_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {env_path} (DATABASE_URL={database_url})")


def main() -> None:
    import pgserver

    server = pgserver.get_server(PGDATA, cleanup_mode=None)
    uri = server.get_uri()
    print(f"Embedded Postgres URI: {uri}")
    from urllib.parse import urlparse
    parsed = urlparse(uri)
    port = parsed.port or PORT
    database_url = f"postgresql+asyncpg://postgres@127.0.0.1:{port}/postgres"
    ensure_env(database_url)
    os.environ["DATABASE_URL"] = database_url

    # Migrations (alembic env reads DATABASE_URL from settings/.env)
    env = {**os.environ, "DATABASE_URL": database_url, "PYTHONPATH": str(BACKEND_DIR)}
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND_DIR, env=env, capture_output=True, text=True,
    )
    print(result.stdout[-2000:])
    print(result.stderr[-2000:], file=sys.stderr)
    if result.returncode != 0:
        raise SystemExit(f"alembic upgrade head failed ({result.returncode})")

    # Optional fictional dev fixtures (opt-in). The real archive is populated by
    # the intelligence research pipeline, so seeding is off unless requested.
    if os.environ.get("SEED_DEV_FIXTURES", "").lower() in {"1", "true", "yes"}:
        seed = subprocess.run(
            [sys.executable, "-m", "scripts.seed_dev"],
            cwd=BACKEND_DIR, env=env, capture_output=True, text=True,
        )
        print(seed.stdout[-2000:])
        print(seed.stderr[-2000:], file=sys.stderr)
        if seed.returncode != 0:
            print("Seed failed (continuing; DB may already be seeded)")
    else:
        print("Skipping fictional dev fixtures. Set SEED_DEV_FIXTURES=true to insert them.")

    import uvicorn
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=False)


if __name__ == "__main__":
    main()
