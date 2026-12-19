"""Pytest bootstrap: run the suite against a dedicated test database.

The integration tests truncate every table before each run, so they must never
point at the developer database that the API server uses. This module derives a
``*_test`` database from ``DATABASE_URL`` (environment or ``.env``), creates it
when missing, and exports it *before* ``app.core.config`` is imported.
"""
from __future__ import annotations

import asyncio
import os
import re
from pathlib import Path

_BACKEND_ROOT = Path(__file__).resolve().parents[1]
_TEST_SUFFIX = "_test"


def _read_env_file() -> None:
    env_file = _BACKEND_ROOT / ".env"
    if not env_file.exists():
        return
    for raw_line in env_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


def _test_url(base_url: str) -> str:
    match = re.match(r"^(?P<prefix>[a-z0-9+]+://)(?P<credential>[^/]*)/(?P<database>[^?]+)(?P<query>\?.*)?$", base_url)
    if not match:
        raise RuntimeError(f"Cannot derive a test database from DATABASE_URL={base_url!r}")
    database = match.group("database")
    if not database.endswith(_TEST_SUFFIX):
        database = f"{database}{_TEST_SUFFIX}"
    return f"{match.group('prefix')}{match.group('credential')}/{database}{match.group('query') or ''}"


async def _ensure_database(test_url: str) -> None:
    import asyncpg  # local import: conftest runs before app deps are needed

    dsn = test_url.replace("postgresql+asyncpg://", "postgresql://", 1)
    match = re.match(r"^(?P<base>postgresql://[^/]*)/(?P<database>[^?]+)", dsn)
    if not match:
        return
    database = match.group("database")
    admin_dsn = f"{match.group('base')}/postgres"
    connection = await asyncpg.connect(admin_dsn)
    try:
        exists = await connection.fetchval("select 1 from pg_database where datname = $1", database)
        if not exists:
            await connection.execute(f'CREATE DATABASE "{database}"')
    finally:
        await connection.close()


def pytest_configure(config) -> None:
    """Pin DATABASE_URL to the test database before the app is imported."""
    _read_env_file()
    base_url = os.environ.get("UNFOUND_TEST_DATABASE_URL") or os.environ.get("DATABASE_URL")
    if not base_url:
        return
    test_url = _test_url(base_url)
    os.environ["DATABASE_URL"] = test_url
    asyncio.run(_ensure_database(test_url))
