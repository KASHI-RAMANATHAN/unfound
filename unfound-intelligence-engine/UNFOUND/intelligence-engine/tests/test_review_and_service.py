"""End-to-end integration tests for IntelligenceEngineService and human review workflow."""

from __future__ import annotations

from pathlib import Path

from intelligence_engine.schemas import BrandStatus, BrandUpdate, ReviewAction
from intelligence_engine.service import IntelligenceEngineService
from tests.conftest import (
    SYNTHETIC_ABOUT_HTML,
    SYNTHETIC_BRAND_HOME_HTML,
    SYNTHETIC_PRODUCT_HTML,
    make_mock_transport,
)


def test_full_service_pipeline_and_human_review(engine_config, db_manager, tmp_path: Path) -> None:
    transport = make_mock_transport(
        {
            "https://kathaloom.example.in/robots.txt": (404, {}, ""),
            "https://kathaloom.example.in/": (200, {"content-type": "text/html"}, SYNTHETIC_BRAND_HOME_HTML),
            "https://kathaloom.example.in/about": (200, {"content-type": "text/html"}, SYNTHETIC_ABOUT_HTML),
            "https://kathaloom.example.in/products/indigo-kurta": (
                200,
                {"content-type": "text/html"},
                SYNTHETIC_PRODUCT_HTML,
            ),
        }
    )

    service = IntelligenceEngineService(config=engine_config, db=db_manager, transport=transport)
    res = service.research_brand_by_url("https://kathaloom.example.in", brand_name="Katha Loom")
    assert res.products_extracted >= 1

    ev = service.evaluate_brand(res.brand_id, use_ai=False)
    assert ev is not None
    assert ev.overall_score > 60.0

    edited = service.edit_brand(
        res.brand_id,
        BrandUpdate(category="Fashion & Apparel", subcategory="Handloom"),
        reviewer="editor_asha",
        notes="Confirmed subcategory from About page",
    )
    assert edited is not None
    assert edited.subcategory == "Handloom"

    approved = service.review_brand(
        res.brand_id,
        action=ReviewAction.APPROVE,
        reviewer="editor_asha",
        notes="Strong indie Jaipur craft direction",
    )
    assert approved is not None
    assert approved.editorial_status == BrandStatus.APPROVED

    approved_bundles = service.get_approved_brands()
    assert len(approved_bundles) == 1
    assert approved_bundles[0].latest_evaluation is not None
    assert len(approved_bundles[0].reviews) == 2

    out_path, count = service.export_records(output_path=tmp_path / "approved.json", fmt="json")
    assert count == 1
    assert out_path.exists()

    # Requeue for fresh research
    requeued = service.review_brand(res.brand_id, action=ReviewAction.REQUEUE_RESEARCH, reviewer="editor_asha")
    assert requeued is not None
    assert requeued.editorial_status == BrandStatus.RESEARCHABLE_AGAIN
