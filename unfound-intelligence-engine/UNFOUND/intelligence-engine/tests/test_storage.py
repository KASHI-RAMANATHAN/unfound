"""Tests for SQLAlchemy 2.x storage models and repository CRUD operations."""

from __future__ import annotations

from intelligence_engine.schemas import (
    BrandCandidate,
    BrandStatus,
    BrandUpdate,
    CrawlStatus,
    EvidenceCreate,
    ImageReferenceCreate,
    ProductCreate,
)
from intelligence_engine.storage.repositories import (
    BrandRepository,
    EvidenceRepository,
    ImageRepository,
    ProductRepository,
    collect_pipeline_stats,
)


def test_storage_crud_and_stats(db_manager) -> None:
    with db_manager.session() as session:
        brands = BrandRepository(session)
        products = ProductRepository(session)
        images = ImageRepository(session)
        evidence = EvidenceRepository(session)

        b1, created1 = brands.create_from_candidate(
            BrandCandidate(
                name="Mitti Craft",
                official_website="https://mitticraft.example.in/",
                category="Home & Lifestyle",
                discovery_source="seed",
                is_synthetic_test=True,
            )
        )
        b2, created2 = brands.create_from_candidate(
            BrandCandidate(
                name="Mitti Craft Duplicate",
                official_website="https://www.mitticraft.example.in/shop",
                discovery_source="seed",
                is_synthetic_test=True,
            )
        )
        assert created1 is True
        assert created2 is False
        assert b1.id == b2.id

        updated = brands.update_fields(b1.id, BrandUpdate(location="Bengaluru, India"))
        assert updated is not None
        assert updated.location == "Bengaluru, India"

        prod = products.upsert_product(
            ProductCreate(
                brand_id=b1.id,
                name="Terracotta Pour-Over",
                price=1450.0,
                currency="INR",
                product_url="https://mitticraft.example.in/products/pour-over",
                image_urls=["https://mitticraft.example.in/img/pourover.jpg"],
                source_url="https://mitticraft.example.in/products/pour-over",
            )
        )
        assert prod.price == 1450.0

        images.upsert_image(
            ImageReferenceCreate(
                brand_id=b1.id,
                product_id=prod.id,
                image_url="https://mitticraft.example.in/img/pourover.jpg",
                source_page_url="https://mitticraft.example.in/products/pour-over",
            )
        )
        evidence.add_evidence(
            EvidenceCreate(
                entity_type="brand",
                entity_id=b1.id,
                field_name="location",
                extracted_value="Bengaluru, India",
                source_url="https://mitticraft.example.in/",
                extraction_method="test",
            )
        )

        brands.set_status(b1.id, BrandStatus.RESEARCHED)
        stats = collect_pipeline_stats(session)
        assert stats.total_brands == 1
        assert stats.total_products == 1
        assert stats.total_images == 1
        assert stats.images_by_permission["unknown"] == 1
        assert stats.total_evidence == 1
        assert stats.brands_by_status["RESEARCHED"] == 1
