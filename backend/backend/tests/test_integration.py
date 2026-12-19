"""Integration tests covering auth, catalogue, search, collections, admin, SSRF."""
from datetime import datetime, timedelta, timezone
from uuid import uuid4
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from app.core.config import get_settings
from app.core.database import Base, get_db
from app.core.enums import PublicationStatus, UserRole
from app.main import create_app
import app.modules.models  # noqa
from app.modules.auth.security import hash_password
from app.modules.brands.models import Brand
from app.modules.events.models import Event
from app.modules.products.models import Product
from app.modules.security.ssrf import is_safe_redirect_target, validate_url_for_fetch
from app.modules.users.models import User
from app.modules.search.query_parser import parse_query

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
async def test_health_and_root():
    client, engine, app, _ = await _client()
    try:
        r = await client.get("/")
        assert r.status_code == 200 and r.json()["name"] == "UNFOUND"
        h = await client.get("/api/v1/health")
        assert h.status_code == 200 and h.json()["database"] in ("ok", "unavailable")
    finally:
        await client.aclose(); app.dependency_overrides.clear(); await engine.dispose()

@pytest.mark.asyncio
async def test_auth_register_login_preferences():
    client, engine, app, _ = await _client()
    try:
        r = await client.post("/api/v1/auth/register", json={"email": "a@example.com", "password": "securepass1", "display_name": "A"})
        assert r.status_code == 200
        assert r.json()["email_verified"] is False
        token = r.json()["access_token"]
        me = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert me.status_code == 200
        prefs = await client.put("/api/v1/auth/preferences", json={"preferred_cities": ["Bengaluru"], "budget_max_minor": 200000}, headers={"Authorization": f"Bearer {token}"})
        assert prefs.status_code == 200 and prefs.json()["budget_max_minor"] == 200000
        bad = await client.post("/api/v1/auth/login", json={"email": "a@example.com", "password": "wrongpassxx"})
        assert bad.status_code == 401
    finally:
        await client.aclose(); app.dependency_overrides.clear(); await engine.dispose()

@pytest.mark.asyncio
async def test_catalogue_search_and_published_only():
    client, engine, app, factory = await _client()
    try:
        async with factory() as session:
            brand = Brand(id=uuid4(), name="Street Co", slug="street-co", city="Mumbai", country="IN", categories=["streetwear"], publication_status=PublicationStatus.PUBLISHED.value, published_at=datetime.now(timezone.utc), evidence_quality=0.7)
            draft = Brand(id=uuid4(), name="Draft Co", slug="draft-co", city="Mumbai", country="IN", publication_status=PublicationStatus.DRAFT.value)
            session.add_all([brand, draft])
            await session.flush()
            session.add(Product(brand_id=brand.id, name="Tee", slug="tee", category="streetwear", price_minor=99900, currency="INR", publication_status=PublicationStatus.PUBLISHED.value, published_at=datetime.now(timezone.utc)))
            session.add(Product(brand_id=brand.id, name="Hoodie", slug="hoodie", category="streetwear", price_minor=450000, currency="INR", publication_status=PublicationStatus.PUBLISHED.value, published_at=datetime.now(timezone.utc)))
            await session.commit()
        brands = await client.get("/api/v1/brands")
        assert brands.status_code == 200 and brands.json()["total"] == 1
        assert (await client.get("/api/v1/brands/draft-co")).status_code == 404
        search = await client.get("/api/v1/search", params={"q": "streetwear under ₹2000"})
        assert search.status_code == 200
        data = search.json()
        assert data["parsed"]["budget_max_minor"] == 200000
        for item in data["items"]:
            if item["entity_type"] == "product":
                assert item["price_minor"] is None or item["price_minor"] <= 200000
    finally:
        await client.aclose(); app.dependency_overrides.clear(); await engine.dispose()

@pytest.mark.asyncio
async def test_private_collections_and_saves():
    client, engine, app, _ = await _client()
    try:
        a = (await client.post("/api/v1/auth/register", json={"email": "own@example.com", "password": "securepass1", "display_name": "Own"})).json()
        b = (await client.post("/api/v1/auth/register", json={"email": "oth@example.com", "password": "securepass1", "display_name": "Oth"})).json()
        ha, hb = {"Authorization": f"Bearer {a['access_token']}"}, {"Authorization": f"Bearer {b['access_token']}"}
        assert (await client.post("/api/v1/saves", json={"entity_type": "brand", "entity_id": str(uuid4())})).status_code == 401
        col = await client.post("/api/v1/collections", json={"title": "Secret", "slug": "secret", "visibility": "private"}, headers=ha)
        assert col.status_code == 200
        cid = col.json()["id"]
        assert (await client.get(f"/api/v1/collections/{cid}", headers=hb)).status_code == 403
        assert (await client.get(f"/api/v1/collections/{cid}")).status_code == 403
        pub = await client.patch(f"/api/v1/collections/{cid}", json={"visibility": "public"}, headers=ha)
        assert pub.status_code == 200 and pub.json()["share_slug"]
        assert (await client.get(f"/api/v1/collections/share/{pub.json()['share_slug']}")).status_code == 200
    finally:
        await client.aclose(); app.dependency_overrides.clear(); await engine.dispose()

@pytest.mark.asyncio
async def test_submissions_and_admin():
    client, engine, app, factory = await _client()
    try:
        async with factory() as session:
            session.add(User(email="admin@example.com", display_name="Admin", hashed_password=hash_password("securepass1"), role=UserRole.ADMIN.value))
            await session.commit()
        token = (await client.post("/api/v1/auth/login", json={"email": "admin@example.com", "password": "securepass1"})).json()["access_token"]
        sub = await client.post("/api/v1/submissions", json={"kind": "brand", "title": "New Brand", "payload": {"name": "New Brand"}})
        assert sub.status_code == 200 and sub.json()["status"] == "received"
        queue = await client.get("/api/v1/admin/submissions", headers={"Authorization": f"Bearer {token}"})
        assert queue.status_code == 200 and len(queue.json()) >= 1
        user = (await client.post("/api/v1/auth/register", json={"email": "u@example.com", "password": "securepass1", "display_name": "U"})).json()
        assert (await client.get("/api/v1/admin/submissions", headers={"Authorization": f"Bearer {user['access_token']}"})).status_code == 403
    finally:
        await client.aclose(); app.dependency_overrides.clear(); await engine.dispose()

@pytest.mark.asyncio
async def test_event_expiry_worker():
    from app.workers.tasks import expire_events
    client, engine, app, factory = await _client()
    try:
        past = datetime.now(timezone.utc) - timedelta(days=2)
        async with factory() as session:
            session.add(Event(title="Old", slug="old-event", city="Goa", country="IN", starts_at=past - timedelta(days=1), ends_at=past, timezone="Asia/Kolkata", publication_status=PublicationStatus.PUBLISHED.value, published_at=past - timedelta(days=5)))
            await session.commit()
            n = await expire_events(session)
            await session.commit()
            assert n >= 1
    finally:
        await client.aclose(); app.dependency_overrides.clear(); await engine.dispose()

def test_query_parser():
    pq = parse_query("Indian streetwear under ₹2,000")
    assert "streetwear" in pq.categories and pq.budget_max_minor == 200000
    pq2 = parse_query("Flea markets in Chennai this weekend")
    assert pq2.city == "Chennai" and pq2.date_from is not None
    # Synonym + plural expansion for shopping intents people actually type.
    pant = parse_query("pant")
    assert pant.token_groups and {"trousers", "cargo"} <= set(pant.token_groups[0])
    slippers = parse_query("slippers")
    assert {"kolhapuri", "chappal", "slipper"} <= set(slippers.token_groups[0])
    perfume = parse_query("perfume")
    assert {"attar", "oud", "parfum"} <= set(perfume.token_groups[0])
    # These stay free-text groups, not category filters (catalogue
    # categories are brand-level and often mislabel the product).
    assert perfume.categories == [] and pant.categories == []

def test_ssrf():
    with pytest.raises(Exception):
        validate_url_for_fetch("http://127.0.0.1/")
    with pytest.raises(Exception):
        validate_url_for_fetch("http://169.254.169.254/latest/meta-data/")
    with pytest.raises(Exception):
        validate_url_for_fetch("ftp://example.com")
    assert is_safe_redirect_target("/home") is True
    assert is_safe_redirect_target("https://evil.com") is False
