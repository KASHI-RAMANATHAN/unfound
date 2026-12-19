"""Remediation tests for the QA audit (Phases 1, 2 and 4 backend work)."""
from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import Settings, get_settings
from app.core.database import Base, get_db
from app.core.enums import PublicationStatus, SubmissionStatus, UserRole
from app.core.errors import AppError
from app.main import create_app
import app.modules.models  # noqa: F401
from app.modules.analytics.models import AuditLog
from app.modules.auth.security import hash_password
from app.modules.brands.models import Brand
from app.modules.events.models import Event
from app.modules.evidence.models import Evidence
from app.modules.images.models import ImageAsset
from app.modules.intelligence import publish as publish_service
from app.modules.products.models import Product
from app.modules.security.urls import is_safe_external_url, validate_external_url
from app.modules.submissions.models import Submission
from app.modules.users.models import User
import app.modules.security.rate_limit as rate_limit_module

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


async def _admin_headers(client, factory):
    async with factory() as session:
        session.add(
            User(
                email="remediation-admin@example.com",
                display_name="Remediation Admin",
                hashed_password=hash_password("securepass1"),
                role=UserRole.ADMIN.value,
            )
        )
        await session.commit()
    token = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": "remediation-admin@example.com", "password": "securepass1"},
        )
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_logout_invalidates_previous_tokens():
    client, engine, app, factory = await _client()
    try:
        reg = await client.post(
            "/api/v1/auth/register",
            json={"email": "logout@example.com", "password": "securepass1", "display_name": "Logout"},
        )
        old_token = reg.json()["access_token"]
        headers = {"Authorization": f"Bearer {old_token}"}
        assert (await client.get("/api/v1/auth/me", headers=headers)).status_code == 200

        out = await client.post("/api/v1/auth/logout", headers=headers)
        assert out.status_code == 200
        # Logged-out token no longer authorises requests.
        assert (await client.get("/api/v1/auth/me", headers=headers)).status_code == 401
        assert (await client.get("/api/v1/saves", headers=headers)).status_code == 401

        login = await client.post(
            "/api/v1/auth/login",
            json={"email": "logout@example.com", "password": "securepass1"},
        )
        new_token = login.json()["access_token"]
        assert new_token != old_token
        assert (await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {new_token}"})).status_code == 200
        assert (await client.get("/api/v1/auth/me", headers=headers)).status_code == 401

        async with factory() as session:
            rows = (
                await session.execute(select(AuditLog).where(AuditLog.action == "logout"))
            ).scalars().all()
            assert len(rows) == 1
    finally:
        await client.aclose()
        app.dependency_overrides.clear()
        await engine.dispose()


@pytest.mark.asyncio
async def test_status_enums_and_transitions_are_enforced():
    client, engine, app, factory = await _client()
    try:
        headers = await _admin_headers(client, factory)
        async with factory() as session:
            brand = Brand(name="Lifecycle", slug="lifecycle", country="IN", publication_status="draft")
            event = Event(title="Lifecycle Event", slug="lifecycle-event", country="IN", timezone="Asia/Kolkata", publication_status="draft")
            session.add(brand)
            await session.flush()
            product = Product(brand_id=brand.id, name="Lifecycle Tee", slug="lifecycle-tee", currency="INR", publication_status="draft")
            session.add_all([event, product])
            await session.commit()
            brand_id, event_id, product_id = brand.id, event.id, product.id

        async with factory() as session:
            session.add(Submission(kind="product", status=SubmissionStatus.RECEIVED.value, title="Submitted"))
            await session.commit()
            sub_id = (await session.execute(select(Submission.id))).scalar_one()

        # Invalid enum value -> 422.
        resp = await client.post(f"/api/v1/admin/brands/{brand_id}/status", headers=headers, json={"status": "bogus"})
        assert resp.status_code == 422
        assert (await client.post(f"/api/v1/admin/brands/{brand_id}/status", headers=headers, json={"status": "published"})).status_code == 200
        # published -> draft is not a permitted transition.
        assert (await client.post(f"/api/v1/admin/brands/{brand_id}/status", headers=headers, json={"status": "draft"})).status_code == 422
        archived = await client.post(f"/api/v1/admin/brands/{brand_id}/status", headers=headers, json={"status": "archived"})
        assert archived.status_code == 200 and archived.json()["publication_status"] == "archived"

        assert (await client.post(f"/api/v1/admin/products/{product_id}/status", headers=headers, json={"status": "published"})).status_code == 200
        assert (await client.post(f"/api/v1/admin/events/{event_id}/status", headers=headers, json={"status": "published"})).status_code == 200

        assert (await client.post(f"/api/v1/admin/submissions/{sub_id}/review", headers=headers, json={"status": "nope"})).status_code == 422
        assert (await client.post(f"/api/v1/admin/submissions/{sub_id}/review", headers=headers, json={"status": "accepted"})).status_code == 200
        # accepted -> received is not permitted.
        assert (await client.post(f"/api/v1/admin/submissions/{sub_id}/review", headers=headers, json={"status": "received"})).status_code == 422

        async with factory() as session:
            p = (await session.execute(select(Product).where(Product.id == product_id))).scalar_one()
            b = (await session.execute(select(Brand).where(Brand.id == brand_id))).scalar_one()
            assert p.published_at is not None and p.publication_status == "published"
            assert b.archived_at is not None and b.publication_status == "archived"
    finally:
        await client.aclose()
        app.dependency_overrides.clear()
        await engine.dispose()


@pytest.mark.asyncio
async def test_catalogue_cleanup_plan_apply_rollback(tmp_path):
    from scripts import clean_catalogue

    client, engine, app, factory = await _client()
    try:
        now = datetime.now(timezone.utc)
        async with factory() as session:
            brand = Brand(name="Cleanup Brand", slug="cleanup-brand", country="IN", categories=["Clothing"], publication_status="published", published_at=now)
            session.add(brand)
            await session.flush()
            session.add_all(
                [
                    Product(brand_id=brand.id, name="Sold out", slug="junk-sold-out", category="SHIRT", price_minor=-100, currency="INR", publication_status="published", published_at=now),
                    Product(brand_id=brand.id, name="Blue Kurta", slug="blue-kurta", category="Clothing", price_minor=150000, currency="INR", official_url="https://cleanup.example/products/blue?utm_source=a", publication_status="published", published_at=now, image_url="/static/a.jpg", image_permission_status="source_display"),
                    Product(brand_id=brand.id, name="Blue Kurta Copy", slug="blue-kurta-copy", category="Clothing", price_minor=150000, currency="INR", official_url="https://cleanup.example/products/blue", publication_status="published", published_at=now),
                ]
            )
            await session.commit()

        async with factory() as session:
            before = await clean_catalogue.summary(session)
            self_plan, report = await clean_catalogue.build_plan(session)
            assert report["counts"]["junk_title"] == 1
            assert report["counts"]["invalid_price"] == 1
            assert report["counts"]["duplicate_url"] >= 1
            assert report["counts"]["category_mapping"] >= 1
            # Dry run does not change data.
            assert (await clean_catalogue.summary(session))["products_published"] == before["products_published"] == 3
            backup = tmp_path / "backup.json"
            await clean_catalogue.apply_plan(session, self_plan, backup, 2)
            after = await clean_catalogue.summary(session)
            assert after["products_published"] == 1
            assert after["products_needs_recheck"] == 1
            assert after["products_archived"] == 1
            assert after["products_without_brand"] == 0
            junk = (await session.execute(select(Product).where(Product.slug == "junk-sold-out"))).scalar_one()
            assert junk.price_minor is None
            assert junk.category == "Fashion & Apparel"
            brand_row = (await session.execute(select(Brand).where(Brand.slug == "cleanup-brand"))).scalar_one()
            assert brand_row.categories == ["Fashion & Apparel"]

            restored = await clean_catalogue.rollback(session, backup, 2)
            assert restored["restored"] == len(self_plan)
            assert (await clean_catalogue.summary(session))["products_published"] == 3
            junk = (await session.execute(select(Product).where(Product.slug == "junk-sold-out"))).scalar_one()
            assert junk.price_minor == -100 and junk.category == "SHIRT"
    finally:
        await client.aclose()
        app.dependency_overrides.clear()
        await engine.dispose()


def test_junk_title_rules_cover_scraped_promo_text():
    from app.modules.products.quality import junk_title_reason

    for name in (
        "Blazer Jacket - Chipko Didi On Ikat (Green) Regular price Rs. 2,400 now Rs. 2,099 Sale",
        "Boiler Suit - Ikat Blue feat. Democracy Cat Regular price Rs. 3,000",
        "15% OFF",
        "20% OFF Out of Stock",
        "10 x 12 Cm",
        "22 x 8 cm",
        "1020",
    ):
        assert junk_title_reason(name), name
    for name in ("Blue Kurta", "Attar", "Filter Coffee Wide-Leg Pleated Pant", "AAINA"):
        assert junk_title_reason(name) is None, name


def test_shared_external_url_validator():
    assert is_safe_external_url("https://brand.example/products/x")
    assert is_safe_external_url("http://brand.example")
    for bad in ("javascript:alert(1)", "ftp://brand.example", "data:text/html,x", "//evil.example", "https://user:pass@brand.example", "not a url", "", "http://"):
        assert not is_safe_external_url(bad), bad
    assert validate_external_url(None) is None
    with pytest.raises(AppError) as exc:
        validate_external_url("javascript:alert(1)", field="official_url")
    assert exc.value.status_code == 422 and exc.value.code == "invalid_url"


@pytest.mark.asyncio
async def test_urls_validated_on_write_and_render(monkeypatch):
    client, engine, app, factory = await _client()
    try:
        assert (await client.post("/api/v1/submissions", json={"kind": "brand", "title": "X", "source_url": "ftp://bad.example"})).status_code == 422
        assert (await client.post("/api/v1/submissions", json={"kind": "brand", "title": "X", "source_url": "javascript:alert(1)"})).status_code == 422
        ok = await client.post("/api/v1/submissions", json={"kind": "brand", "title": "X", "source_url": "https://brand.example"})
        assert ok.status_code == 200

        async with factory() as session:
            brand = Brand(
                name="Unsafe Link",
                slug="unsafe-link",
                country="IN",
                official_url="javascript:alert(1)",
                image_url="javascript:alert(2)",
                publication_status="published",
            )
            session.add(brand)
            await session.commit()
        row = (await client.get("/api/v1/brands/unsafe-link")).json()
        assert row["official_url"] is None and row["image_url"] is None

        dossier = {
            "brand": {"name": "Bad URL", "official_website": "javascript:alert(1)", "editorial_status": "APPROVED"},
            "products": [],
            "images": [],
            "evidence": [],
            "validation": {},
        }
        async with factory() as session:
            with pytest.raises(AppError):
                await publish_service.publish_dossier(session, dossier)
    finally:
        await client.aclose()
        app.dependency_overrides.clear()
        await engine.dispose()


@pytest.mark.asyncio
async def test_security_headers_and_rate_limit_cors_retry(monkeypatch):
    import app.main as main_module

    prod = Settings(
        _env_file=None,
        app_env="production",
        debug=False,
        secret_key="p" * 48,
        CORS_ORIGINS="https://unfound.example",
    )
    monkeypatch.setattr(main_module, "get_settings", lambda: prod)
    monkeypatch.setattr("app.modules.security.headers.get_settings", lambda: prod)
    monkeypatch.setattr("app.modules.security.rate_limit.get_settings", lambda: prod)
    prod_app = main_module.create_app()
    async with AsyncClient(transport=ASGITransport(app=prod_app), base_url="http://test") as client:
        resp = await client.get("/")
        assert resp.headers["x-content-type-options"] == "nosniff"
        assert resp.headers["x-frame-options"] == "DENY"
        assert resp.headers["referrer-policy"] == "strict-origin-when-cross-origin"
        csp = resp.headers["content-security-policy"]
        assert "default-src 'none'" in csp and "frame-ancestors 'none'" in csp and "unsafe-eval" not in csp
        assert "strict-transport-security" in resp.headers

    # Low-threshold limiter: the 429 response keeps CORS headers and retry info.
    rate_limit_module.reset_limiter()
    shared_limiter = rate_limit_module.InMemoryRateLimiter(2, 60)
    monkeypatch.setattr(rate_limit_module, "get_limiter", lambda: shared_limiter)
    dev = Settings(
        _env_file=None,
        app_env="development",
        debug=True,
        CORS_ORIGINS="http://localhost:5173",
        rate_limit_requests=2,
        rate_limit_window_seconds=60,
    )
    monkeypatch.setattr(main_module, "get_settings", lambda: dev)
    monkeypatch.setattr("app.modules.security.headers.get_settings", lambda: dev)
    monkeypatch.setattr("app.modules.security.rate_limit.get_settings", lambda: dev)
    dev_app = main_module.create_app()
    async with AsyncClient(transport=ASGITransport(app=dev_app), base_url="http://test") as client:
        headers = {"Origin": "http://localhost:5173"}
        assert (await client.get("/", headers=headers)).status_code == 200
        assert (await client.get("/", headers=headers)).status_code == 200
        limited = await client.get("/", headers=headers)
        assert limited.status_code == 429
        assert limited.headers.get("access-control-allow-origin") == "http://localhost:5173"
        assert int(limited.headers["retry-after"]) >= 1
        assert limited.json()["error"]["details"]["retry_after_seconds"] >= 1
        assert limited.headers["x-ratelimit-remaining"] == "0"
    rate_limit_module.reset_limiter()


@pytest.mark.asyncio
async def test_verified_catalog_fails_closed_when_token_missing(monkeypatch):
    client, engine, app, factory = await _client()
    monkeypatch.setattr(
        "app.api.v1.intelligence.get_settings",
        lambda: settings.model_copy(update={"intelligence_service_token": ""}),
    )
    try:
        response = await client.get("/api/v1/verified-catalog")
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "service_token_not_configured"
    finally:
        await client.aclose()
        app.dependency_overrides.clear()
        await engine.dispose()


@pytest.mark.asyncio
async def test_product_filters_sort_pagination_and_category_counts():
    client, engine, app, factory = await _client()
    try:
        now = datetime.now(timezone.utc)
        async with factory() as session:
            brand = Brand(
                name="Shelf Label",
                slug="raw-mango",
                country="IN",
                categories=["Fashion & Apparel"],
                publication_status="published",
                published_at=now,
            )
            session.add(brand)
            await session.flush()
            session.add_all(
                [
                    Product(brand_id=brand.id, name="Cheap Kurta", slug="cheap-kurta", category="Fashion & Apparel", price_minor=100000, currency="INR", official_url="https://b.example/products/1", publication_status="published", published_at=now, tags=["kurta"]),
                    Product(brand_id=brand.id, name="Expensive Kurta", slug="expensive-kurta", category="Fashion & Apparel", price_minor=900000, currency="INR", official_url="https://b.example/products/2", publication_status="published", published_at=now, tags=["kurta"]),
                    Product(brand_id=brand.id, name="No Price Kurta", slug="no-price-kurta", category="Fashion & Apparel", price_minor=None, currency="INR", official_url="https://b.example/products/3", publication_status="published", published_at=now, tags=["kurta"]),
                    Product(brand_id=brand.id, name="Dollar Kurta", slug="dollar-kurta", category="Fashion & Apparel", price_minor=5000, currency="USD", official_url="https://b.example/products/4", publication_status="published", published_at=now, tags=["kurta"]),
                ]
            )
            await session.commit()

        cheapest = (await client.get("/api/v1/products", params={"sort": "price_asc", "page_size": 2})).json()
        assert cheapest["total"] == 4 and cheapest["pages"] == 2
        assert [i["name"] for i in cheapest["items"]] == ["Cheap Kurta", "Expensive Kurta"]

        last_page = (await client.get("/api/v1/products", params={"sort": "price_asc", "page": 2, "page_size": 2})).json()
        assert last_page["items"][-1]["name"] == "No Price Kurta"  # null price always last
        assert last_page["total"] == 4

        # INR budget filter excludes unknown prices and USD rows.
        budget = (await client.get("/api/v1/products", params={"price_max_minor": 200000})).json()
        assert [i["name"] for i in budget["items"]] == ["Cheap Kurta"]
        assert budget["total"] == 1
        usd_budget = (await client.get("/api/v1/products", params={"price_max_minor": 200000, "currency": "USD"})).json()
        assert [i["name"] for i in usd_budget["items"]] == ["Dollar Kurta"]
        bad_currency = await client.get("/api/v1/products", params={"price_max_minor": 200000, "currency": "RUPEE"})
        assert bad_currency.status_code == 422

        counts = (await client.get("/api/v1/category-counts")).json()
        clothing = next(c for c in counts["categories"] if c["slug"] == "clothing")
        assert clothing["brands"] == 1 and clothing["products"] == 4
    finally:
        await client.aclose()
        app.dependency_overrides.clear()
        await engine.dispose()


@pytest.mark.asyncio
async def test_search_dedupes_by_official_url_and_paginates_full_results():
    client, engine, app, factory = await _client()
    try:
        now = datetime.now(timezone.utc)
        async with factory() as session:
            brand = Brand(name="Search Label", slug="search-label", country="IN", publication_status="published", published_at=now)
            session.add(brand)
            await session.flush()
            session.add_all(
                [
                    Product(brand_id=brand.id, name="Kurta One", slug="kurta-one", category="Fashion & Apparel", price_minor=150000, currency="INR", official_url="https://s.example/products/kurta-one", publication_status="published", published_at=now),
                    Product(brand_id=brand.id, name="Kurta One Copy", slug="kurta-one-copy", category="Fashion & Apparel", price_minor=150000, currency="INR", official_url="https://s.example/products/kurta-one?utm_source=x", publication_status="published", published_at=now),
                    Product(brand_id=brand.id, name="Kurta USD", slug="kurta-usd", category="Fashion & Apparel", price_minor=150000, currency="USD", official_url="https://s.example/products/kurta-usd", publication_status="published", published_at=now),
                    Product(brand_id=brand.id, name="Kurta Two", slug="kurta-two", category="Fashion & Apparel", price_minor=250000, currency="INR", official_url="https://s.example/products/kurta-two", publication_status="published", published_at=now),
                ]
            )
            await session.commit()

        page1 = (await client.get("/api/v1/search", params={"q": "kurta", "page_size": 1, "page": 1})).json()
        page2 = (await client.get("/api/v1/search", params={"q": "kurta", "page_size": 1, "page": 2})).json()
        assert page1["total"] == 3 and page1["pages"] == 3  # duplicate URL removed
        ids = [page1["items"][0]["id"], page2["items"][0]["id"]]
        assert len(set(ids)) == 2
        assert page1["items"][0]["entity_type"] == "product"

        budget = (await client.get("/api/v1/search", params={"q": "kurta under ₹2000", "page_size": 10})).json()
        products = [i for i in budget["items"] if i["entity_type"] == "product"]
        assert all(i["currency"] == "INR" and (i["price_minor"] or 0) <= 200000 for i in products)
        assert all(i["title"] != "Kurta USD" for i in products)
    finally:
        await client.aclose()
        app.dependency_overrides.clear()
        await engine.dispose()


@pytest.mark.asyncio
async def test_photo_check_keep_decision_and_server_pagination():
    client, engine, app, factory = await _client()
    try:
        headers = await _admin_headers(client, factory)
        now = datetime.now(timezone.utc)
        async with factory() as session:
            brand = Brand(name="Photo Brand", slug="photo-brand", country="IN", publication_status="published", published_at=now, image_url="/static/x.jpg", image_permission_status="source_display")
            session.add(brand)
            await session.flush()
            session.add_all(
                [
                    Product(brand_id=brand.id, name=f"Photo Product {i}", slug=f"photo-product-{i}", currency="INR", official_url=f"https://p.example/products/{i}", publication_status="published", published_at=now)
                    for i in range(3)
                ]
            )
            await session.flush()
            session.add(
                ImageAsset(entity_type="brand", entity_id=brand.id, brand_id=brand.id, status="current", image_url="/static/x.jpg", permission_status="source_display")
            )
            product_id = (await session.execute(select(Product.id).where(Product.slug == "photo-product-0"))).scalar_one()
            session.add(
                ImageAsset(entity_type="product", entity_id=product_id, brand_id=brand.id, product_id=product_id, status="candidate", image_url="https://p.example/cand.jpg", permission_status="source_display")
            )
            await session.commit()

        assert (await client.get("/api/v1/admin/images/photo-check")).status_code == 401
        page = (await client.get("/api/v1/admin/images/photo-check", headers=headers, params={"page_size": 2, "page": 1})).json()
        assert page["total"] == 4 and page["pages"] == 2 and len(page["items"]) == 2
        assert page["counts"]["total"] == 4 and page["counts"]["missing"] == 3 and page["counts"]["pending"] == 1
        pending = (await client.get("/api/v1/admin/images/photo-check", headers=headers, params={"status": "pending"})).json()
        assert pending["total"] == 1 and pending["items"][0]["entity_type"] == "product"
        missing = (await client.get("/api/v1/admin/images/photo-check", headers=headers, params={"view": "missing", "page_size": 10})).json()
        assert missing["total"] == 3
        assert (await client.get("/api/v1/admin/images/photo-check", headers=headers, params={"status": "bogus"})).status_code == 422

        kept = await client.post(
            f"/api/v1/admin/images/entities/brand/{brand.id}/keep",
            headers=headers,
            json={"notes": "Existing image is still correct"},
        )
        assert kept.status_code == 200, kept.text
        assert kept.json()["kept"] is True and kept.json()["decision"] == "keep"
        async with factory() as session:
            brand_row = (await session.execute(select(Brand).where(Brand.id == brand.id))).scalar_one()
            asset = (
                await session.execute(select(ImageAsset).where(ImageAsset.entity_type == "brand", ImageAsset.status == "current"))
            ).scalar_one()
            audits = (
                await session.execute(select(AuditLog).where(AuditLog.action == "keep"))
            ).scalars().all()
            assert brand_row.image_url == "/static/x.jpg"
            assert asset.reviewed_by == "remediation-admin@example.com" and asset.reviewed_at is not None
            assert asset.provenance["keep_decision"] == "kept"
            assert len(audits) == 1
    finally:
        await client.aclose()
        app.dependency_overrides.clear()
        await engine.dispose()


@pytest.mark.asyncio
async def test_sale_radar_scan_scope_confirmation_and_editor_proxies(monkeypatch):
    calls = []

    class FakeService:
        async def scan(self, body):
            calls.append(("scan", body))
            return {"mode": "mock", "mock": True, "scan": {"status": "completed", "products_checked": len(body.get("product_ids") or [])}}

        async def verify_offer(self, offer_id, *, force_live=False):
            calls.append(("verify", offer_id, force_live))
            return {"offer_id": offer_id, "product_id": "x", "verification_status": "active"}

        async def evidence(self, filename):
            calls.append(("evidence", filename))
            return {"content_type": "text/html; charset=utf-8", "content": "<html>evidence</html>"}

        async def inspect_url(self, url):
            calls.append(("inspect", url))
            return {"url": url, "reachable": True, "verification_status": "active", "extracted": {}}

    monkeypatch.setattr("app.api.v1.sale_radar.get_sale_radar_service", lambda: FakeService())
    client, engine, app, factory = await _client()
    try:
        headers = await _admin_headers(client, factory)
        now = datetime.now(timezone.utc)
        async with factory() as session:
            brand = Brand(name="Radar Brand", slug="radar-brand", country="IN", publication_status="published", published_at=now)
            session.add(brand)
            await session.flush()
            session.add_all(
                [
                    Product(brand_id=brand.id, name=f"Radar Item {i}", slug=f"radar-item-{i}", currency="INR", official_url=f"https://r.example/products/{i}", publication_status="published", published_at=now)
                    for i in range(3)
                ]
            )
            await session.commit()

        assert (await client.post("/api/v1/sale-radar/scans/plan", json={})).status_code == 401
        plan = await client.post("/api/v1/sale-radar/scans/plan", headers=headers, json={"limit": 2})
        assert plan.status_code == 200
        scope = plan.json()
        assert scope["matched_products"] == 3 and scope["will_check"] == 2 and scope["total_catalogue_products"] == 3
        assert calls == []  # planning makes no scan call

        no_confirm = await client.post("/api/v1/sale-radar/scans/run", headers=headers, json={"limit": 2})
        assert no_confirm.status_code == 422 and no_confirm.json()["error"]["code"] == "confirmation_required"
        assert calls == []

        wrong_count = await client.post(
            "/api/v1/sale-radar/scans/run",
            headers=headers,
            json={"limit": 2, "confirm": True, "expected_products": 3},
        )
        assert wrong_count.status_code == 422 and wrong_count.json()["error"]["code"] == "scan_scope_changed"

        # More than the confirmation threshold needs explicit acknowledgement.
        monkeypatch.setattr(get_settings(), "sale_radar_scan_confirm_threshold", 1)
        large = await client.post(
            "/api/v1/sale-radar/scans/run",
            headers=headers,
            json={"limit": 2, "confirm": True, "expected_products": 2},
        )
        assert large.status_code == 422 and large.json()["error"]["code"] == "large_scan_confirmation_required"
        ok = await client.post(
            "/api/v1/sale-radar/scans/run",
            headers=headers,
            json={"limit": 2, "confirm": True, "expected_products": 2, "acknowledge_large_scan": True},
        )
        assert ok.status_code == 200
        assert calls and calls[0][0] == "scan" and len(calls[0][1]["product_ids"]) == 2

        # Single-offer verification and evidence are editor-only.
        assert (await client.post("/api/v1/sale-radar/offers/o1/verify")).status_code == 401
        verified = await client.post("/api/v1/sale-radar/offers/o1/verify", headers=headers, json={"force_live": False})
        assert verified.status_code == 200 and verified.json()["offer_id"] == "o1"
        assert (await client.get("/api/v1/sale-radar/evidence/snap.html")).status_code == 401
        evidence = await client.get("/api/v1/sale-radar/evidence/snap.html", headers=headers)
        assert evidence.status_code == 200 and "evidence" in evidence.text
        assert (await client.get("/api/v1/sale-radar/evidence/..%2fsecrets")).status_code in (404, 422)

        # Snapshot presets are gated to mock mode; unsafe schemes are rejected.
        monkeypatch.setattr("app.api.v1.sale_radar.get_settings", lambda: settings.model_copy(update={"sale_radar_mode": "live"}))
        snap = await client.post("/api/v1/sale-radar/inspect-url", headers=headers, json={"url": "snapshot://neelam.html"})
        assert snap.status_code == 422 and snap.json()["error"]["code"] == "demo_preset_disabled"
        bad = await client.post("/api/v1/sale-radar/inspect-url", headers=headers, json={"url": "javascript:alert(1)"})
        assert bad.status_code == 422
    finally:
        await client.aclose()
        app.dependency_overrides.clear()
        await engine.dispose()
