"""Phase 0 remediation tests: source toggle contract, product submissions, production guard."""
from __future__ import annotations

from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import Settings, get_settings
from app.core.database import Base, get_db
from app.core.enums import AuditAction, UserRole
from app.main import create_app
import app.modules.models  # noqa: F401
from app.modules.analytics.models import AuditLog
from app.modules.auth.security import hash_password
from app.modules.submissions.models import Submission
from app.modules.users.models import User

settings = get_settings()


async def _client():
    engine = create_async_engine(settings.database_url, pool_pre_ping=True)
    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False, autoflush=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        names = ", ".join(f'"{t.name}"' for t in reversed(Base.metadata.sorted_tables))
        if names:
            await conn.execute(text(f"TRUNCATE {names} RESTART IDENTITY CASCADE"))
    app = create_app()

    async def _override():
        async with factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db] = _override
    client = AsyncClient(transport=ASGITransport(app=app), base_url="http://test")
    return client, engine, app, factory


@pytest.mark.asyncio
async def test_admin_intelligence_source_toggle_contract_and_audit(monkeypatch):
    client, engine, app, factory = await _client()
    calls: list[tuple[str, bool]] = []

    async def fake_set_source_enabled(source_id: str, enabled: bool):
        calls.append((source_id, enabled))
        if source_id == "missing-source":
            return None
        return {
            "id": source_id,
            "name": "Test Source",
            "url": "https://source.example",
            "source_type": "curated_seed",
            "crawl_status": "disabled" if not enabled else "pending",
            "permission_notes": "Public source",
            "enabled": enabled,
        }

    monkeypatch.setattr("app.modules.intelligence.service.set_source_enabled", fake_set_source_enabled)
    try:
        assert (await client.post("/api/v1/admin/intelligence/sources/abc/active", json={"enabled": False})).status_code == 401

        normal = (
            await client.post(
                "/api/v1/auth/register",
                json={"email": "normal@example.com", "password": "securepass1", "display_name": "Normal"},
            )
        ).json()
        normal_headers = {"Authorization": f"Bearer {normal['access_token']}"}
        assert (await client.post("/api/v1/admin/intelligence/sources/abc/active", json={"enabled": False}, headers=normal_headers)).status_code == 403

        async with factory() as session:
            session.add(
                User(
                    email="phase0-admin@example.com",
                    display_name="Phase0 Admin",
                    hashed_password=hash_password("securepass1"),
                    role=UserRole.ADMIN.value,
                )
            )
            await session.commit()
        token = (
            await client.post(
                "/api/v1/auth/login",
                json={"email": "phase0-admin@example.com", "password": "securepass1"},
            )
        ).json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Old payload shape no longer accepted.
        assert (await client.post("/api/v1/admin/intelligence/sources/abc/active", json={"is_active": False}, headers=headers)).status_code == 422
        missing = await client.post("/api/v1/admin/intelligence/sources/missing-source/active", json={"enabled": True}, headers=headers)
        assert missing.status_code == 404
        assert calls[-1] == ("missing-source", True)

        valid_id = str(uuid4())
        disabled = await client.post(f"/api/v1/admin/intelligence/sources/{valid_id}/active", json={"enabled": False}, headers=headers)
        assert disabled.status_code == 200, disabled.text
        body = disabled.json()
        assert body["id"] == valid_id and body["enabled"] is False and body["name"] == "Test Source"
        assert calls[-1] == (valid_id, False)

        enabled = await client.post(f"/api/v1/admin/intelligence/sources/{valid_id}/active", json={"enabled": True}, headers=headers)
        assert enabled.status_code == 200 and enabled.json()["enabled"] is True

        async with factory() as session:
            rows = (
                await session.execute(
                    select(AuditLog).where(AuditLog.entity_type == "intelligence_source").order_by(AuditLog.created_at.asc())
                )
            ).scalars().all()
        assert [str(r.entity_id) for r in rows] == [valid_id, valid_id]
        assert [r.action for r in rows] == [AuditAction.DISABLE.value, AuditAction.ENABLE.value]
        assert rows[0].actor_id is not None
    finally:
        await client.aclose()
        app.dependency_overrides.clear()
        await engine.dispose()


@pytest.mark.asyncio
async def test_submission_accepts_product_kind_and_requires_title():
    client, engine, app, factory = await _client()
    try:
        ok = await client.post(
            "/api/v1/submissions",
            json={"kind": "product", "title": "Good Tee", "payload": {"name": "Good Tee"}, "source_url": "https://brand.example/products/good-tee"},
        )
        assert ok.status_code == 200, ok.text
        assert ok.json()["kind"] == "product" and ok.json()["status"] == "received"

        no_title = await client.post("/api/v1/submissions", json={"kind": "product", "payload": {}})
        assert no_title.status_code == 403

        invalid_kind = await client.post("/api/v1/submissions", json={"kind": "widget", "title": "Nope"})
        assert invalid_kind.status_code == 422

        correction = await client.post("/api/v1/submissions", json={"kind": "correction", "payload": {"note": "fix"}})
        assert correction.status_code == 200

        async with factory() as session:
            row = (await session.execute(select(Submission).where(Submission.kind == "product"))).scalar_one()
            assert row.title == "Good Tee"
    finally:
        await client.aclose()
        app.dependency_overrides.clear()
        await engine.dispose()


def test_production_settings_fail_closed_on_dev_defaults():
    bad = Settings(
        _env_file=None,
        app_env="production",
        debug=True,
        secret_key="dev-only-change-me-use-openssl-rand-hex-32",
        CORS_ORIGINS="http://localhost:5173",
    )
    with pytest.raises(RuntimeError) as exc:
        bad.validate_production()
    message = str(exc.value)
    assert "SECRET_KEY" in message and "DEBUG" in message and "CORS_ORIGINS" in message

    for origin in ("*", "http://localhost:3000", "https://127.0.0.1", "http://unfound.example", "https://app.localhost"):
        bad_origin = Settings(
            _env_file=None,
            app_env="production",
            debug=False,
            secret_key="s" * 48,
            CORS_ORIGINS=origin,
        )
        with pytest.raises(RuntimeError):
            bad_origin.validate_production()

    empty_origins = Settings(
        _env_file=None,
        app_env="production",
        debug=False,
        secret_key="s" * 48,
        CORS_ORIGINS=" , ",
    )
    with pytest.raises(RuntimeError):
        empty_origins.validate_production()

    good = Settings(
        _env_file=None,
        app_env="production",
        debug=False,
        secret_key="s" * 48,
        CORS_ORIGINS="https://unfound.example,https://www.unfound.example",
    )
    good.validate_production()


@pytest.mark.asyncio
async def test_production_app_fails_closed_and_hides_docs(monkeypatch):
    import app.main as main_module

    bad = Settings(
        _env_file=None,
        app_env="production",
        debug=True,
        secret_key="dev-only-change-me-use-openssl-rand-hex-32",
        CORS_ORIGINS="http://localhost:5173",
    )
    monkeypatch.setattr(main_module, "get_settings", lambda: bad)
    with pytest.raises(RuntimeError):
        main_module.create_app()

    good = Settings(
        _env_file=None,
        app_env="production",
        debug=False,
        secret_key="p" * 48,
        CORS_ORIGINS="https://unfound.example",
    )
    monkeypatch.setattr(main_module, "get_settings", lambda: good)
    prod_app = main_module.create_app()
    async with AsyncClient(transport=ASGITransport(app=prod_app), base_url="http://test") as client:
        root = await client.get("/")
        assert root.status_code == 200 and "docs" not in root.json()
        assert (await client.get("/docs")).status_code == 404
        assert (await client.get("/redoc")).status_code == 404
        assert (await client.get("/openapi.json")).status_code == 404

    dev = Settings(_env_file=None, app_env="development", debug=True)
    monkeypatch.setattr(main_module, "get_settings", lambda: dev)
    dev_app = main_module.create_app()
    async with AsyncClient(transport=ASGITransport(app=dev_app), base_url="http://test") as client:
        root = await client.get("/")
        assert root.status_code == 200 and root.json()["docs"] == "/docs"
