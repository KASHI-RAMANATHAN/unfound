"""Image Engine integration: retrieval, matching, alternatives, provenance and Sale Radar images."""
from datetime import datetime, timezone
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.core.database import Base, get_db
from app.core.enums import PublicationStatus, UserRole
from app.main import create_app
from app.modules.auth.security import hash_password
from app.modules.brands.models import Brand
from app.modules.collections.models import Collection, CollectionItem
from app.modules.evidence.models import Evidence
from app.modules.images import engine as image_engine
from app.modules.images.models import ImageAsset
from app.modules.images.service import attach_images_to_offers, backfill_existing
from app.modules.products.models import Product
from app.modules.sale_radar.service import SaleRadarService
from app.modules.users.models import User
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


async def _admin_headers(client, factory) -> dict:
    async with factory() as session:
        session.add(
            User(
                email="image-admin@example.com",
                display_name="Image Admin",
                hashed_password=hash_password("securepass1"),
                role=UserRole.ADMIN.value,
            )
        )
        await session.commit()
    token = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": "image-admin@example.com", "password": "securepass1"},
        )
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _engine_brand():
    return {
        "id": "eb1",
        "name": "Test Label",
        "canonical_domain": "testlabel.example",
        "official_website": "https://testlabel.example/",
        "editorial_status": "APPROVED",
    }


def _engine_images():
    return [
        {
            "id": "ei1",
            "brand_id": "eb1",
            "product_id": "ep1",
            "image_url": "https://cdn.testlabel.example/good-tee-1.jpg",
            "source_page_url": "https://testlabel.example/products/good-tee",
            "alt_text": "Good Tee front",
            "width": 1200,
            "height": 1600,
            "image_format": "jpeg",
            "discovered_at": "2026-12-12T10:00:00+00:00",
            "discovery_status": "accessible",
            "reuse_permission": "unknown",
            "is_cleared_asset": False,
            "licence_note": "Reuse permission unknown; requires editor verification.",
            "attribution": "Test Label",
        },
        {
            "id": "ei2",
            "brand_id": "eb1",
            "product_id": None,
            "image_url": "https://testlabel.example/hero.jpg",
            "source_page_url": "https://testlabel.example/",
            "alt_text": "Test Label summer",
            "width": 1600,
            "height": 900,
            "image_format": "jpeg",
            "discovered_at": "2026-12-12T10:00:00+00:00",
            "discovery_status": "accessible",
            "reuse_permission": "permitted",
            "is_cleared_asset": True,
            "licence_note": "Explicit open licence signal detected.",
            "attribution": "Test Label",
        },
        {
            "id": "ei3",
            "brand_id": "eb1",
            "product_id": "ep1",
            "image_url": "https://cdn.testlabel.example/good-tee-2.jpg",
            "source_page_url": "https://testlabel.example/products/good-tee",
            "alt_text": "Good Tee detail",
            "width": 900,
            "height": 900,
            "image_format": "jpeg",
            "discovered_at": "2026-12-12T10:00:00+00:00",
            "discovery_status": "accessible",
            "reuse_permission": "permitted",
            "is_cleared_asset": True,
            "licence_note": "Explicit open licence signal detected.",
            "attribution": "Test Label",
        },
        {
            "id": "ei4",
            "brand_id": "eb1",
            "product_id": None,
            "image_url": "https://unrelated.example/stock-photo.jpg",
            "source_page_url": "https://unrelated.example/blog/post",
            "alt_text": "Random unrelated image",
            "width": 1600,
            "height": 1600,
            "image_format": "jpeg",
            "discovered_at": "2026-12-12T10:00:00+00:00",
            "discovery_status": "accessible",
            "reuse_permission": "permitted",
            "is_cleared_asset": True,
            "licence_note": "",
            "attribution": None,
        },
        {
            "id": "ei5",
            "brand_id": "eb1",
            "product_id": None,
            "image_url": "https://testlabel.example/logo.png",
            "source_page_url": "https://testlabel.example/",
            "alt_text": "logo",
            "width": 1200,
            "height": 1200,
            "image_format": "png",
            "discovered_at": "2026-12-12T10:00:00+00:00",
            "discovery_status": "accessible",
            "reuse_permission": "permitted",
            "is_cleared_asset": True,
            "licence_note": "",
            "attribution": None,
        },
    ]


@pytest.mark.asyncio
async def test_product_image_retrieval_and_backfill_keeps_images():
    client, engine, app, factory = await _client()
    try:
        brand_id, product_id, missing_id = uuid4(), uuid4(), uuid4()
        now = datetime.now(timezone.utc)
        async with factory() as session:
            session.add(
                Brand(
                    id=brand_id,
                    name="Image Label",
                    slug="image-label",
                    domain="imagelabel.example",
                    official_url="https://imagelabel.example/",
                    country="IN",
                    image_url="/static/official-images/image-label/brand.jpg",
                    image_permission_status="source_display",
                    publication_status=PublicationStatus.PUBLISHED.value,
                    published_at=now,
                )
            )
            session.add(
                Product(
                    id=product_id,
                    brand_id=brand_id,
                    name="Good Tee",
                    slug="good-tee",
                    official_url="https://imagelabel.example/products/good-tee",
                    image_url="/static/official-images/image-label/good-tee.jpg",
                    image_permission_status="source_display",
                    currency="INR",
                    publication_status=PublicationStatus.PUBLISHED.value,
                    published_at=now,
                )
            )
            session.add(
                Product(
                    id=missing_id,
                    brand_id=brand_id,
                    name="Missing Image Tee",
                    slug="missing-image-tee",
                    official_url="https://imagelabel.example/products/missing",
                    image_url=None,
                    currency="INR",
                    publication_status=PublicationStatus.PUBLISHED.value,
                    published_at=now,
                )
            )
            await session.flush()
            session.add(
                Evidence(
                    entity_type="product",
                    entity_id=product_id,
                    source_url="https://imagelabel.example/products/good-tee",
                    evidence_type="image_rights",
                    observed_field="image_url",
                    observed_value="https://imagelabel.example/cdn/good-tee.jpg",
                    permission_status="unknown",
                    review_status="pending",
                    notes="official source image; local copy /static/official-images/image-label/good-tee.jpg",
                )
            )
            await session.commit()

        resp = await client.get(f"/api/v1/images/products/{product_id}")
        assert resp.status_code == 200
        body = resp.json()
        assert body["current"]["image_url"] == "/static/official-images/image-label/good-tee.jpg"
        assert body["current"]["source_url"] == "https://imagelabel.example/cdn/good-tee.jpg"
        assert body["current"]["source_page_url"] == "https://imagelabel.example/products/good-tee"
        assert body["current"]["displayable"] is True
        assert body["current"]["provenance"]["evidence_id"]
        assert body["missing"] is False

        missing = await client.get(f"/api/v1/images/products/{missing_id}")
        assert missing.status_code == 200
        assert missing.json()["current"] is None
        assert missing.json()["missing"] is True
        assert "candidates" not in missing.json()
        assert "candidate_count" not in missing.json()
        assert "No substitute image" in missing.json()["notice"]

        admin = await _admin_headers(client, factory)
        backfill = await client.post("/api/v1/admin/images/backfill", headers=admin)
        assert backfill.status_code == 200
        assert backfill.json()["created"] == 2  # brand + product with images
        backfill_again = await client.post("/api/v1/admin/images/backfill", headers=admin)
        assert backfill_again.status_code == 200
        assert backfill_again.json()["created"] == 0

        after = await client.get(f"/api/v1/images/products/{product_id}")
        assert after.status_code == 200
        current = after.json()["current"]
        assert current["id"] is not None
        assert current["status"] == "current"
        assert current["image_url"] == "/static/official-images/image-label/good-tee.jpg"
        assert current["provenance"]["source"] == "existing_catalogue"

        async with factory() as session:
            prod = (await session.execute(select(Product).where(Product.id == product_id))).scalar_one()
            assert prod.image_url == "/static/official-images/image-label/good-tee.jpg"
            assert prod.image_permission_status == "source_display"
            assets = (await session.execute(select(func.count()).select_from(ImageAsset))).scalar_one()
            assert assets == 2
    finally:
        await client.aclose()
        app.dependency_overrides.clear()
        await engine.dispose()


@pytest.mark.asyncio
async def test_alternatives_approval_and_provenance(monkeypatch):
    client, engine, app, factory = await _client()
    try:
        brand_id, product_id = uuid4(), uuid4()
        now = datetime.now(timezone.utc)
        async with factory() as session:
            session.add(
                Brand(
                    id=brand_id,
                    name="Test Label",
                    slug="test-label",
                    domain="testlabel.example",
                    official_url="https://testlabel.example/",
                    country="IN",
                    image_url="/static/official-images/test-label/brand.jpg",
                    image_permission_status="source_display",
                    publication_status=PublicationStatus.PUBLISHED.value,
                    published_at=now,
                )
            )
            session.add(
                Product(
                    id=product_id,
                    brand_id=brand_id,
                    name="Good Tee",
                    slug="good-tee",
                    official_url="https://testlabel.example/products/good-tee",
                    image_url="/static/official-images/test-label/good-tee-old.jpg",
                    image_permission_status="source_display",
                    currency="INR",
                    publication_status=PublicationStatus.PUBLISHED.value,
                    published_at=now,
                )
            )
            await session.commit()
        async with factory() as session:
            assert (await backfill_existing(session))["created"] == 2
            await session.commit()

        monkeypatch.setattr(image_engine, "list_engine_brands", lambda limit=1000: _async([_engine_brand()]))
        monkeypatch.setattr(
            image_engine,
            "get_engine_brand_products",
            lambda brand_id: _async(
                [
                    {
                        "id": "ep1",
                        "brand_id": "eb1",
                        "name": "Good Tee",
                        "product_url": "http://testlabel.example/products/good-tee/",
                    }
                ]
            ),
        )
        monkeypatch.setattr(image_engine, "get_engine_brand_images", lambda brand_id: _async(_engine_images()))
        monkeypatch.setattr(image_engine, "refresh_engine_brand", lambda brand_id: _async({"brand_id": brand_id}))

        admin = await _admin_headers(client, factory)
        user = await client.post(
            "/api/v1/auth/register",
            json={"email": "normal@example.com", "password": "securepass1", "display_name": "Normal"},
        )
        user_headers = {"Authorization": f"Bearer {user.json()['access_token']}"}
        forbidden = await client.post(
            f"/api/v1/admin/images/entities/product/{product_id}/alternatives", headers=user_headers
        )
        assert forbidden.status_code == 403

        req = await client.post(
            f"/api/v1/admin/images/entities/product/{product_id}/alternatives",
            headers=admin,
            json={"limit": 5},
        )
        assert req.status_code == 200
        body = req.json()
        assert body["engine"]["brand_matched"] is True
        assert body["engine"]["engine_brand_id"] == "eb1"
        assert body["created"] == 2
        assert body["count"] == 2
        cand_urls = {c["image_url"] for c in body["candidates"]}
        assert cand_urls == {
            "https://cdn.testlabel.example/good-tee-1.jpg",
            "https://cdn.testlabel.example/good-tee-2.jpg",
        }
        # Unrelated brand hero and logo are not proposed for a product.
        assert "https://testlabel.example/hero.jpg" not in cand_urls
        assert "https://testlabel.example/logo.png" not in cand_urls
        # Matching uses canonical product URL, including http/https and trailing slash.
        for cand in body["candidates"]:
            assert cand["product_id"] == str(product_id)
            assert cand["brand_id"] == str(brand_id)
            assert cand["entity_type"] == "product"
            assert cand["status"] == "candidate"
            assert cand["engine_image_id"] in ("ei1", "ei3")
            assert cand["provenance"]["source"] == "intelligence_engine"
            assert cand["provenance"]["match"]["method"] == "product_url"
            assert cand["source_page_url"] == "https://testlabel.example/products/good-tee"
        assert body["current"]["image_url"] == "/static/official-images/test-label/good-tee-old.jpg"

        # Existing image is kept until explicit approval.
        public_before = await client.get(f"/api/v1/images/products/{product_id}")
        assert public_before.json()["current"]["image_url"] == "/static/official-images/test-label/good-tee-old.jpg"
        # Pending candidates are never public; only admins see them.
        assert "candidates" not in public_before.json()
        assert "candidate_count" not in public_before.json()
        admin_before = await client.get(f"/api/v1/admin/images/entities/product/{product_id}", headers=admin)
        assert admin_before.status_code == 200
        assert admin_before.json()["candidate_count"] == 2

        candidates = body["candidates"]
        rejected_id = next(c["id"] for c in candidates if c["engine_image_id"] == "ei1")
        approved_id = next(c["id"] for c in candidates if c["engine_image_id"] == "ei3")

        reject = await client.post(
            f"/api/v1/admin/images/candidates/{rejected_id}/reject",
            headers=admin,
            json={"notes": "Lower resolution duplicate"},
        )
        assert reject.status_code == 200
        assert reject.json()["asset"]["status"] == "rejected"
        async with factory() as session:
            prod = (await session.execute(select(Product).where(Product.id == product_id))).scalar_one()
            assert prod.image_url == "/static/official-images/test-label/good-tee-old.jpg"

        approve = await client.post(
            f"/api/v1/admin/images/candidates/{approved_id}/approve",
            headers=admin,
            json={"notes": "Official product photo verified"},
        )
        assert approve.status_code == 200
        approved = approve.json()
        assert approved["updated"] is True
        assert approved["asset"]["status"] == "current"
        # The chosen candidate (ei3) was explicitly permitted by the engine, so approval maps to allowed.
        assert approved["asset"]["permission_status"] == "allowed"
        assert approved["asset"]["engine_image_id"] == "ei3"
        assert approved["asset"]["provenance"]["replaces_image_url"] == (
            "/static/official-images/test-label/good-tee-old.jpg"
        )
        assert approved["entity"]["image_url"] == "https://cdn.testlabel.example/good-tee-2.jpg"

        async with factory() as session:
            prod = (await session.execute(select(Product).where(Product.id == product_id))).scalar_one()
            assert prod.image_url == "https://cdn.testlabel.example/good-tee-2.jpg"
            assert prod.image_permission_status == "allowed"
            old_asset = (
                await session.execute(
                    select(ImageAsset).where(
                        ImageAsset.entity_id == product_id,
                        ImageAsset.status == "superseded",
                    )
                )
            ).scalars().all()
            assert len(old_asset) == 1
            assert old_asset[0].image_url == "/static/official-images/test-label/good-tee-old.jpg"
            assert old_asset[0].provenance["superseded_by"] == approved_id
            evidence = (
                await session.execute(
                    select(Evidence).where(
                        Evidence.entity_id == product_id,
                        Evidence.evidence_type == "image_rights",
                        Evidence.review_status == "verified",
                    )
                )
            ).scalars().all()
            assert len(evidence) == 1
            assert evidence[0].payload["image_asset_id"] == approved_id
            assert evidence[0].observed_value == "https://cdn.testlabel.example/good-tee-2.jpg"

        public_after = await client.get(f"/api/v1/images/products/{product_id}")
        assert public_after.status_code == 200
        assert public_after.json()["current"]["image_url"] == "https://cdn.testlabel.example/good-tee-2.jpg"
        assert public_after.json()["current"]["status"] == "current"
        assert "candidates" not in public_after.json()
        assert "candidate_count" not in public_after.json()

        history = await client.get(f"/api/v1/admin/images/entities/product/{product_id}", headers=admin)
        assert history.status_code == 200
        assert history.json()["superseded_count"] == 1
        assert history.json()["rejected_count"] == 1

        # Requesting alternatives again is idempotent for already rejected URLs.
        again = await client.post(
            f"/api/v1/admin/images/entities/product/{product_id}/alternatives",
            headers=admin,
            json={"refresh": True, "limit": 5},
        )
        assert again.status_code == 200
        assert again.json()["engine"]["refreshed"] is True
        assert again.json()["created"] == 0
        assert again.json()["count"] == 0
    finally:
        await client.aclose()
        app.dependency_overrides.clear()
        await engine.dispose()


async def _async(value):
    return value


@pytest.mark.asyncio
async def test_brand_alternatives_filters_unrelated_and_handles_missing(monkeypatch):
    client, engine, app, factory = await _client()
    try:
        brand_id = uuid4()
        now = datetime.now(timezone.utc)
        async with factory() as session:
            session.add(
                Brand(
                    id=brand_id,
                    name="Test Label",
                    slug="test-label",
                    domain="testlabel.example",
                    official_url="https://testlabel.example/",
                    country="IN",
                    image_url=None,
                    publication_status=PublicationStatus.PUBLISHED.value,
                    published_at=now,
                )
            )
            await session.commit()

        admin = await _admin_headers(client, factory)
        monkeypatch.setattr(image_engine, "list_engine_brands", lambda limit=1000: _async([_engine_brand()]))
        monkeypatch.setattr(image_engine, "get_engine_brand_products", lambda brand_id: _async([]))
        monkeypatch.setattr(image_engine, "get_engine_brand_images", lambda brand_id: _async(_engine_images()))

        req = await client.post(
            f"/api/v1/admin/images/entities/brand/{brand_id}/alternatives",
            headers=admin,
            json={"limit": 10},
        )
        assert req.status_code == 200
        body = req.json()
        urls = {c["image_url"] for c in body["candidates"]}
        assert "https://testlabel.example/hero.jpg" in urls
        assert "https://cdn.testlabel.example/good-tee-1.jpg" in urls
        assert "https://unrelated.example/stock-photo.jpg" not in urls
        assert "https://testlabel.example/logo.png" not in urls
        assert body["current"] is None
        assert len(body["candidates"]) >= 2

        # No engine brand match -> graceful empty result.
        monkeypatch.setattr(image_engine, "list_engine_brands", lambda limit=1000: _async([]))
        no_match = await client.post(
            f"/api/v1/admin/images/entities/brand/{brand_id}/alternatives",
            headers=admin,
            json={},
        )
        assert no_match.status_code == 200
        assert no_match.json()["engine"]["brand_matched"] is False
        assert no_match.json()["created"] == 0

        # Engine disabled/unavailable -> clear 503.
        def unavailable(limit=1000):
            raise image_engine.ImageEngineUnavailableError("engine disabled")

        monkeypatch.setattr(image_engine, "list_engine_brands", unavailable)
        down = await client.post(
            f"/api/v1/admin/images/entities/brand/{brand_id}/alternatives",
            headers=admin,
            json={},
        )
        assert down.status_code == 503
        assert down.json()["error"]["code"] == "image_engine_unavailable"
    finally:
        await client.aclose()
        app.dependency_overrides.clear()
        await engine.dispose()


@pytest.mark.asyncio
async def test_collection_image_resolution_and_visibility():
    client, engine, app, factory = await _client()
    try:
        brand_id, product_id = uuid4(), uuid4()
        now = datetime.now(timezone.utc)
        async with factory() as session:
            session.add(
                Brand(
                    id=brand_id,
                    name="Collection Label",
                    slug="collection-label",
                    domain="collection.example",
                    country="IN",
                    image_url="/static/official-images/collection-label/brand.jpg",
                    image_permission_status="source_display",
                    publication_status=PublicationStatus.PUBLISHED.value,
                    published_at=now,
                )
            )
            session.add(
                Product(
                    id=product_id,
                    brand_id=brand_id,
                    name="Collection Tee",
                    slug="collection-tee",
                    image_url="/static/official-images/collection-label/tee.jpg",
                    image_permission_status="source_display",
                    currency="INR",
                    publication_status=PublicationStatus.PUBLISHED.value,
                    published_at=now,
                )
            )
            await session.commit()

        owner = (
            await client.post(
                "/api/v1/auth/register",
                json={"email": "owner@example.com", "password": "securepass1", "display_name": "Owner"},
            )
        ).json()
        headers = {"Authorization": f"Bearer {owner['access_token']}"}
        public = await client.post(
            "/api/v1/collections",
            json={"title": "Editorial Edit", "slug": "editorial-edit", "visibility": "public"},
            headers=headers,
        )
        assert public.status_code == 200
        col = public.json()
        cid, share_slug = col["id"], col["share_slug"]
        for entity_type, entity_id in (("product", str(product_id)), ("brand", str(brand_id)), ("product", str(uuid4()))):
            added = await client.post(
                f"/api/v1/collections/{cid}/items",
                json={"entity_type": entity_type, "entity_id": entity_id},
                headers=headers,
            )
            assert added.status_code == 200

        shared = await client.get(f"/api/v1/images/collections/share/{share_slug}")
        assert shared.status_code == 200
        data = shared.json()
        assert data["collection_id"] == cid
        assert data["item_count"] == 3
        assert data["cover"]["entity_type"] == "product"
        assert data["cover"]["image_url"] == "/static/official-images/collection-label/tee.jpg"
        by_entity = {(i["entity_type"], i["entity_id"]): i for i in data["items"]}
        assert by_entity[("product", str(product_id))]["displayable"] is True
        assert by_entity[("brand", str(brand_id))]["image"]["image_url"] == (
            "/static/official-images/collection-label/brand.jpg"
        )
        missing = [i for i in data["items"] if i["missing"]]
        assert len(missing) == 1
        assert missing[0]["image"] is None

        # Private collection is not visible to anonymous viewers.
        private = await client.post(
            "/api/v1/collections",
            json={"title": "Private Edit", "slug": "private-edit", "visibility": "private"},
            headers=headers,
        )
        private_id = private.json()["id"]
        denied = await client.get(f"/api/v1/images/collections/{private_id}")
        assert denied.status_code == 403
        allowed = await client.get(f"/api/v1/images/collections/{private_id}", headers=headers)
        assert allowed.status_code == 200
        assert allowed.json()["item_count"] == 0
        assert allowed.json()["cover"] is None
    finally:
        await client.aclose()
        app.dependency_overrides.clear()
        await engine.dispose()


@pytest.mark.asyncio
async def test_sale_radar_offer_image_matching_and_demo_image_hiding():
    client, engine, app, factory = await _client()
    try:
        brand_id, product_id, missing_product_id = uuid4(), uuid4(), uuid4()
        now = datetime.now(timezone.utc)
        async with factory() as session:
            session.add(
                Brand(
                    id=brand_id,
                    name="Radar Label",
                    slug="radar-label",
                    domain="radar.example",
                    country="IN",
                    image_url="/static/official-images/radar-label/brand.jpg",
                    image_permission_status="source_display",
                    publication_status=PublicationStatus.PUBLISHED.value,
                    published_at=now,
                )
            )
            session.add_all(
                [
                    Product(
                        id=product_id,
                        brand_id=brand_id,
                        name="Radar Tee",
                        slug="radar-tee",
                        image_url="/static/official-images/radar-label/tee.jpg",
                        image_permission_status="source_display",
                        currency="INR",
                        publication_status=PublicationStatus.PUBLISHED.value,
                        published_at=now,
                    ),
                    Product(
                        id=missing_product_id,
                        brand_id=brand_id,
                        name="Radar Tee Without Image",
                        slug="radar-tee-no-image",
                        image_url=None,
                        currency="INR",
                        publication_status=PublicationStatus.PUBLISHED.value,
                        published_at=now,
                    ),
                ]
            )
            await session.commit()

        async with factory() as session:
            offers = [
                {
                    "offer_id": "offer-1",
                    "brand_id": str(brand_id),
                    "product_id": str(product_id),
                    "official_image_url": "https://demo.example/demo-image.jpg",
                },
                {
                    "offer_id": "offer-2",
                    "brand_id": "brand_demo",
                    "product_id": "prod_demo",
                    "official_image_url": "/bundled/demo-tee.jpg",
                },
                {
                    "offer_id": "offer-3",
                    "brand_id": str(brand_id),
                    "product_id": str(missing_product_id),
                    "official_image_url": "https://demo.example/demo-image.jpg",
                },
            ]
            matched = await attach_images_to_offers(session, offers)
            by_id = {o["offer_id"]: o for o in matched}
            good = by_id["offer-1"]
            assert good["official_image_url"] == "/static/official-images/radar-label/tee.jpg"
            assert good["image_available"] is True
            assert good["image_source"] == "unfound_catalogue"
            assert good["image_match"]["matched"] is True
            assert good["product_image"]["image_url"] == "/static/official-images/radar-label/tee.jpg"
            assert good["product_image"]["source_url"] is None  # derived from legacy field, no evidence row
            assert good["product_image"]["provenance"]["retrieval_method"] == "entity_image_field"

            demo = by_id["offer-2"]
            assert demo["official_image_url"] is None
            assert demo["product_image"] is None
            assert demo["image_available"] is False
            assert demo["image_match"]["matched"] is False
            assert demo["image_match"]["hidden_radar_image"] is True

            no_image = by_id["offer-3"]
            assert no_image["official_image_url"] is None
            assert no_image["image_available"] is False
            assert no_image["image_match"]["matched"] is True
            assert no_image["image_match"]["reason"] == "matched_product_has_no_displayable_image"

        # Mock-mode bundled demo offers must not expose bundled demo images.
        previous = sale_radar_service._service
        sale_radar_service._service = SaleRadarService(
            settings.model_copy(update={"sale_radar_mode": "mock", "sale_radar_enabled": True})
        )
        try:
            resp = await client.get("/api/v1/sale-radar/offers", params={"limit": 3})
            assert resp.status_code == 200
            body = resp.json()
            assert body["mode"] == "mock"
            assert body["offers"]
            for offer in body["offers"]:
                assert offer["official_image_url"] is None
                assert offer["image_available"] is False
                assert offer["image_match"]["matched"] is False
                assert offer["product_image"] is None
        finally:
            sale_radar_service._service = previous
    finally:
        await client.aclose()
        app.dependency_overrides.clear()
        await engine.dispose()
