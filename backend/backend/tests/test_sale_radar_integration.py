"""Sale Radar integration: verified catalogue export and offer endpoints."""
from datetime import datetime, timezone
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.core.database import Base, get_db
from app.core.enums import PublicationStatus
from app.main import create_app
from app.modules.brands.models import Brand
from app.modules.products.models import Product
from app.modules.sale_radar.service import SaleRadarService
import app.modules.sale_radar.service as sale_radar_service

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
async def test_verified_catalog_reuses_backend_ids_and_hides_drafts(monkeypatch):
    monkeypatch.setattr(
        "app.api.v1.intelligence.get_settings",
        lambda: settings.model_copy(update={"intelligence_service_token": "test-service-token"}),
    )
    client, engine, app, factory = await _client()
    try:
        # Fail closed when no token or a wrong token is presented.
        assert (await client.get("/api/v1/verified-catalog")).status_code == 401
        assert (
            await client.get("/api/v1/verified-catalog", headers={"Authorization": "Bearer wrong"})
        ).status_code == 401
        brand_id = uuid4()
        draft_id = uuid4()
        product_id = uuid4()
        async with factory() as session:
            now = datetime.now(timezone.utc)
            session.add(
                Brand(
                    id=brand_id,
                    name="Neelam Loom",
                    slug="neelam-loom",
                    official_url="https://neelamloom.in",
                    city="Jaipur",
                    region="Rajasthan",
                    country="IN",
                    categories=["Apparel"],
                    image_url="/static/official-images/neelam-loom/brand.jpg",
                    publication_status=PublicationStatus.PUBLISHED.value,
                    published_at=now,
                )
            )
            session.add(
                Brand(
                    id=draft_id,
                    name="Draft Loom",
                    slug="draft-loom",
                    country="IN",
                    publication_status=PublicationStatus.DRAFT.value,
                )
            )
            session.add(
                Product(
                    id=product_id,
                    brand_id=brand_id,
                    name="Indigo Chanderi Overshirt",
                    slug="indigo-chanderi-overshirt",
                    category="Apparel",
                    official_url="https://neelamloom.in/products/indigo-chanderi-overshirt",
                    image_url="/static/official-images/neelam-loom/overshirt.jpg",
                    price_minor=480000,
                    currency="INR",
                    publication_status=PublicationStatus.PUBLISHED.value,
                    published_at=now,
                )
            )
            session.add(
                Product(
                    brand_id=draft_id,
                    name="Draft Tee",
                    slug="draft-tee",
                    official_url="https://example.in/products/draft-tee",
                    currency="INR",
                    publication_status=PublicationStatus.PUBLISHED.value,
                )
            )
            await session.commit()

        response = await client.get(
            "/api/v1/verified-catalog", headers={"Authorization": "Bearer test-service-token"}
        )
        assert response.status_code == 200
        body = response.json()
        assert [b["brand_id"] for b in body["brands"]] == [str(brand_id)]
        assert body["brands"][0]["slug"] == "neelam-loom"
        assert body["brands"][0]["official_website"] == "https://neelamloom.in"
        assert "latitude" not in body["brands"][0]
        assert [p["product_id"] for p in body["products"]] == [str(product_id)]
        assert body["products"][0]["brand_id"] == str(brand_id)
        assert body["products"][0]["official_product_url"].startswith("https://neelamloom.in/products/")
        assert body["products"][0]["title"] == "Indigo Chanderi Overshirt"
        assert body["counts"] == {"brands": 1, "products": 1}
    finally:
        await client.aclose()
        app.dependency_overrides.clear()
        await engine.dispose()


@pytest.mark.asyncio
async def test_sale_radar_offers_and_summary_in_mock_mode():
    client, engine, app, _ = await _client()
    previous = sale_radar_service._service
    sale_radar_service._service = SaleRadarService(
        settings.model_copy(update={"sale_radar_mode": "mock", "sale_radar_enabled": True})
    )
    try:
        offers = await client.get("/api/v1/sale-radar/offers", params={"limit": 2})
        assert offers.status_code == 200
        body = offers.json()
        assert body["mode"] == "mock"
        assert body["mock"] is True
        assert body["count"] == 8
        assert len(body["offers"]) == 2
        offer = body["offers"][0]
        assert offer["brand_id"] and offer["product_id"]
        assert offer["official_product_url"].startswith("http")
        assert "discount_percentage" in offer

        detail = await client.get(f"/api/v1/sale-radar/offers/{offer['offer_id']}")
        assert detail.status_code == 200
        assert detail.json()["offer_id"] == offer["offer_id"]

        summary = await client.get("/api/v1/sale-radar/summary")
        assert summary.status_code == 200
        assert summary.json()["active_verified_count"] >= 1

        health = await client.get("/api/v1/sale-radar/health")
        assert health.status_code == 200
        assert health.json()["mode"] == "mock"
    finally:
        sale_radar_service._service = previous
        await client.aclose()
        app.dependency_overrides.clear()
        await engine.dispose()
