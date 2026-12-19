"""Integration tests for the intelligence-engine bridge and publish mapping."""
from datetime import datetime, timezone
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.core.database import Base, get_db
from app.core.enums import PublicationStatus, UserRole
from app.core.errors import ConflictError
from app.main import create_app
import app.modules.models  # noqa
from app.modules.auth.security import hash_password
from app.modules.brands.models import Brand
from app.modules.evidence.models import Evidence
from app.modules.events.models import Event
from app.modules.intelligence import publish as publish_service
from app.modules.products.models import Product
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


def _approved_dossier() -> dict:
    return {
        "brand": {
            "id": "engine-brand-1",
            "name": "Test Label",
            "slug": "test-label",
            "official_website": "https://test-label.example",
            "canonical_domain": "test-label.example",
            "description": "An extracted description from the official site.",
            "brand_story": "An extracted story.",
            "category": "Streetwear",
            "subcategory": "Denim",
            "location": "Mumbai, India",
            "social_links": {},
            "contact_email": None,
            "discovery_source": "direct_url",
            "discovery_source_url": "https://test-label.example",
            "discovered_at": datetime.now(timezone.utc).isoformat(),
            "last_researched_at": datetime.now(timezone.utc).isoformat(),
            "research_status": "success",
            "editorial_status": "APPROVED",
            "latest_overall_score": 81.5,
            "visual_signals": {},
        },
        "products": [
            {"id": "p1", "brand_id": "engine-brand-1", "name": "Good Tee", "description": "Cotton tee.", "category": None, "price": 1200.0, "currency": "INR", "product_url": "https://test-label.example/products/good-tee", "image_urls": [], "source_url": "https://test-label.example", "last_checked_at": datetime.now(timezone.utc).isoformat()},
            {"id": "p2", "brand_id": "engine-brand-1", "name": "Good Tee", "description": None, "category": None, "price": 1200.0, "currency": "INR", "product_url": "https://test-label.example/collections/all/products/good-tee?utm_source=x", "image_urls": [], "source_url": "https://test-label.example", "last_checked_at": datetime.now(timezone.utc).isoformat()},
            {"id": "p3", "brand_id": "engine-brand-1", "name": "₹ 1,200.00", "description": None, "category": None, "price": 1200.0, "currency": "INR", "product_url": "https://test-label.example/products/price-artifact", "image_urls": [], "source_url": "https://test-label.example", "last_checked_at": datetime.now(timezone.utc).isoformat()},
            {"id": "p4", "brand_id": "engine-brand-1", "name": "Collection Page", "description": None, "category": None, "price": None, "currency": None, "product_url": "https://test-label.example/collections/all", "image_urls": [], "source_url": "https://test-label.example", "last_checked_at": datetime.now(timezone.utc).isoformat()},
            {"id": "p5", "brand_id": "engine-brand-1", "name": "Brickford Bag 31363.0", "description": None, "category": None, "price": 31363.0, "currency": "INR", "product_url": "https://test-label.example/products/brickford-bag", "image_urls": [], "source_url": "https://test-label.example", "last_checked_at": datetime.now(timezone.utc).isoformat()},
        ],
        "images": [
            {"id": "img1", "brand_id": "engine-brand-1", "product_id": None, "image_url": "https://test-label.example/hero.jpg", "source_page_url": "https://test-label.example", "alt_text": "Hero", "width": 1200, "height": 800, "image_format": "jpg", "discovered_at": datetime.now(timezone.utc).isoformat(), "discovery_status": "accessible", "reuse_permission": "permitted", "is_cleared_asset": True, "licence_note": "Brand press kit", "attribution": None},
            {"id": "img2", "brand_id": "engine-brand-1", "product_id": "p1", "image_url": "https://test-label.example/tee.jpg", "source_page_url": "https://test-label.example/products/good-tee", "alt_text": "Tee", "width": 800, "height": 800, "image_format": "jpg", "discovered_at": datetime.now(timezone.utc).isoformat(), "discovery_status": "accessible", "reuse_permission": "unknown", "is_cleared_asset": False, "licence_note": None, "attribution": None},
        ],
        "evidence": [
            {"id": "e1", "entity_type": "brand", "entity_id": "engine-brand-1", "field_name": "description", "extracted_value": "An extracted description from the official site.", "source_url": "https://test-label.example", "extraction_method": "json_ld", "extracted_at": datetime.now(timezone.utc).isoformat(), "confidence": 0.9, "verification_status": "extracted"},
            {"id": "e2", "entity_type": "product", "entity_id": "p1", "field_name": "price", "extracted_value": "1200.00", "source_url": "https://test-label.example/products/good-tee", "extraction_method": "json_ld", "extracted_at": datetime.now(timezone.utc).isoformat(), "confidence": 0.9, "verification_status": "extracted"},
            {"id": "e3", "entity_type": "product", "entity_id": "missing-product", "field_name": "price", "extracted_value": "5", "source_url": "https://test-label.example", "extraction_method": "json_ld", "extracted_at": datetime.now(timezone.utc).isoformat(), "confidence": 0.5, "verification_status": "extracted"},
        ],
        "latest_evaluation": {"id": "ev1", "brand_id": "engine-brand-1", "overall_score": 81.5, "evaluation_method": "deterministic"},
        "reviews": [],
        "validation": {"is_valid": True, "warnings": [], "errors": [], "missing_fields": [], "completeness_score": 0.9},
    }


@pytest.mark.asyncio
async def test_catalogue_exposes_media_fields_and_deep_links():
    client, engine, app, factory = await _client()
    try:
        async with factory() as session:
            brand = Brand(id=uuid4(), name="Deep Co", slug="deep-co", city="Mumbai", country="IN", categories=["streetwear"], tags=["denim"], description="Long description.", short_description="Short description.", official_url="https://deep.example", image_url="https://deep.example/hero.jpg", image_permission_status="allowed", publication_status=PublicationStatus.PUBLISHED.value, published_at=datetime.now(timezone.utc))
            session.add(brand)
            await session.flush()
            product = Product(brand_id=brand.id, name="Deep Tee", slug="deep-tee", category="streetwear", description="Tee description.", tags=["cotton"], price_minor=150000, currency="INR", official_url="https://deep.example/products/tee", image_url="https://deep.example/tee.jpg", image_permission_status="allowed", publication_status=PublicationStatus.PUBLISHED.value, published_at=datetime.now(timezone.utc))
            event = Event(title="Deep Event", slug="deep-event", description="Event description.", organiser="Studio", category="exhibition", venue="Hall", address="12 Road", city="Mumbai", country="IN", timezone="Asia/Kolkata", starts_at=datetime.now(timezone.utc), ticket_url="https://tickets.example/deep", source_url="https://deep.example/events", source_attribution="Deep Co", image_url="https://deep.example/event.jpg", image_permission_status="attribution_required", publication_status=PublicationStatus.PUBLISHED.value, published_at=datetime.now(timezone.utc))
            session.add_all([product, event])
            await session.commit()
            brand_id, product_id, event_id = str(brand.id), str(product.id), str(event.id)

        listing = await client.get("/api/v1/brands")
        row = listing.json()["items"][0]
        assert row["description"] == "Long description." and row["tags"] == ["denim"] and row["image_url"].endswith("hero.jpg")
        by_slug = await client.get("/api/v1/brands/deep-co")
        assert by_slug.status_code == 200 and by_slug.json()["official_url"] == "https://deep.example"
        by_id = await client.get(f"/api/v1/brands/id/{brand_id}")
        assert by_id.status_code == 200 and by_id.json()["id"] == brand_id

        product_row = (await client.get(f"/api/v1/products/{product_id}")).json()
        assert product_row["description"] == "Tee description." and product_row["official_url"].endswith("/products/tee") and product_row["tags"] == ["cotton"]

        event_row = (await client.get("/api/v1/events/deep-event")).json()
        assert event_row["description"] == "Event description." and event_row["ticket_url"].endswith("/deep") and event_row["venue"] == "Hall"
        event_by_id = await client.get(f"/api/v1/events/id/{event_id}")
        assert event_by_id.status_code == 200 and event_by_id.json()["source_url"] == "https://deep.example/events"

        search = (await client.get("/api/v1/search", params={"q": "deep"})).json()
        assert search["items"] and all("image_url" in item and "tags" in item for item in search["items"])
    finally:
        await client.aclose(); app.dependency_overrides.clear(); await engine.dispose()


@pytest.mark.asyncio
async def test_intelligence_admin_requires_admin_and_reports_engine_stats():
    client, engine, app, factory = await _client()
    try:
        assert (await client.get("/api/v1/admin/intelligence/stats")).status_code == 401
        user = (await client.post("/api/v1/auth/register", json={"email": "plain@example.com", "password": "securepass1", "display_name": "Plain"})).json()
        assert (await client.get("/api/v1/admin/intelligence/stats", headers={"Authorization": f"Bearer {user['access_token']}"})).status_code == 403

        async with factory() as session:
            session.add(User(email="intel-admin@example.com", display_name="Intel Admin", hashed_password=hash_password("securepass1"), role=UserRole.ADMIN.value))
            await session.commit()
        token = (await client.post("/api/v1/auth/login", json={"email": "intel-admin@example.com", "password": "securepass1"})).json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        stats = await client.get("/api/v1/admin/intelligence/stats", headers=headers)
        assert stats.status_code == 200, stats.text
        assert "total_brands" in stats.json()
        sources = await client.get("/api/v1/admin/intelligence/sources", headers=headers)
        assert sources.status_code == 200 and isinstance(sources.json(), list)
        candidates = await client.get("/api/v1/admin/intelligence/candidates", headers=headers)
        assert candidates.status_code == 200 and isinstance(candidates.json(), list)
        runs = await client.get("/api/v1/admin/intelligence/runs", headers=headers)
        assert runs.status_code == 200 and isinstance(runs.json(), list)
    finally:
        await client.aclose(); app.dependency_overrides.clear(); await engine.dispose()


@pytest.mark.asyncio
async def test_publish_dossier_maps_products_images_and_evidence_idempotently():
    client, engine, app, factory = await _client()
    try:
        async with factory() as session:
            first = await publish_service.publish_dossier(session, _approved_dossier(), published_by="editor@example.com")
            await session.commit()
            assert first["products_published"] == 3
            assert {item["reason"] for item in first["products_skipped"]} == {"not_a_product_page", "duplicate_url"}
            assert first["evidence_added"] == 2 and first["evidence_skipped"] == 1

            brand = (await session.execute(select(Brand).where(Brand.domain == "test-label.example"))).scalar_one()
            assert brand.publication_status == PublicationStatus.PUBLISHED.value
            assert brand.description == "An extracted description from the official site."
            assert brand.tags == ["Denim", "Mumbai, India"]
            assert brand.image_url == "https://test-label.example/hero.jpg"
            assert brand.image_permission_status == "allowed"
            assert float(brand.editorial_score) == 81.5
            assert float(brand.evidence_quality) == 0.9

            products = (await session.execute(select(Product).where(Product.brand_id == brand.id).order_by(Product.name))).scalars().all()
            assert [p.name for p in products] == ["Brickford Bag", "Good Tee", "Price Artifact"]
            tee = next(p for p in products if p.name == "Good Tee")
            assert tee.price_minor == 120000
            assert tee.official_url == "https://test-label.example/products/good-tee"
            # Unknown-permission image must not be attached as displayable.
            assert tee.image_url is None and tee.image_permission_status == "unknown"

            evidence = (await session.execute(select(func.count()).select_from(Evidence))).scalar_one()
            assert evidence == 2

            second = await publish_service.publish_dossier(session, _approved_dossier(), published_by="editor@example.com")
            await session.commit()
            brand_count = (await session.execute(select(func.count()).select_from(Brand))).scalar_one()
            product_count = (await session.execute(select(func.count()).select_from(Product))).scalar_one()
            evidence_count = (await session.execute(select(func.count()).select_from(Evidence))).scalar_one()
            assert brand_count == 1 and product_count == 3 and evidence_count == 2
            assert second["products_published"] == 3 and second["evidence_added"] == 0

            rejected = _approved_dossier()
            rejected = dict(rejected)
            rejected["brand"] = {**rejected["brand"], "editorial_status": "REJECTED"}
            with pytest.raises(ConflictError):
                await publish_service.publish_dossier(session, rejected, published_by="editor@example.com")
    finally:
        await client.aclose(); app.dependency_overrides.clear(); await engine.dispose()
