"""Tests for deterministic evaluation, optional Groq AI evaluation, caching, and fallback."""

from __future__ import annotations

import json
from datetime import datetime, timezone

import httpx

from intelligence_engine.config import EngineConfig
from intelligence_engine.evaluation.ai_evaluator import BrandEvaluator
from intelligence_engine.evaluation.scoring import evaluate_brand_deterministic
from intelligence_engine.integrations.ai_provider import GroqAIProvider
from intelligence_engine.schemas import (
    BrandRead,
    BrandStatus,
    CrawlStatus,
    EvaluationMethod,
    ImageDiscoveryStatus,
    ImagePermissionStatus,
    ImageReferenceRead,
    ProductRead,
    ReviewRecommendation,
)
from intelligence_engine.storage.repositories import CacheRepository


def _sample_brand(story: str, desc: str) -> BrandRead:
    now = datetime.now(timezone.utc)
    return BrandRead(
        id="brand-eval-1",
        name="Katha Loom",
        slug="katha-loom",
        official_website="https://kathaloom.example.in/",
        canonical_domain="kathaloom.example.in",
        description=desc,
        category="Fashion & Apparel",
        location="Jaipur, India",
        brand_story=story,
        social_links={"instagram": "https://instagram.com/kathaloom_test"},
        contact_email="hello@kathaloom.example.in",
        discovery_source="synthetic_seed",
        discovered_at=now,
        research_status=CrawlStatus.SUCCESS,
        editorial_status=BrandStatus.RESEARCHED,
        visual_signals={
            "fonts_detected": ["Cormorant Garamond", "Inter"],
            "has_responsive_viewport": True,
            "has_open_graph": True,
            "has_json_ld": True,
            "avg_alt_text_ratio": 0.9,
        },
        is_synthetic_test=True,
    )


def _sample_products() -> list[ProductRead]:
    now = datetime.now(timezone.utc)
    return [
        ProductRead(
            id=f"prod-{i}",
            brand_id="brand-eval-1",
            name=f"Handloom Indigo Piece {i}",
            description="Small-batch handcrafted natural dye apparel made in Jaipur.",
            price=3500.0 + i * 200,
            currency="INR",
            product_url=f"https://kathaloom.example.in/products/item-{i}",
            image_urls=[f"https://kathaloom.example.in/images/item-{i}.jpg"],
            source_url="https://kathaloom.example.in/",
            last_checked_at=now,
        )
        for i in range(5)
    ]


def _sample_images() -> list[ImageReferenceRead]:
    now = datetime.now(timezone.utc)
    return [
        ImageReferenceRead(
            id=f"img-{i}",
            brand_id="brand-eval-1",
            image_url=f"https://kathaloom.example.in/images/item-{i}.jpg",
            source_page_url="https://kathaloom.example.in/",
            alt_text=f"Editorial lookbook image {i}",
            discovered_at=now,
            discovery_status=ImageDiscoveryStatus.DISCOVERED,
            reuse_permission=ImagePermissionStatus.UNKNOWN,
            is_cleared_asset=False,
        )
        for i in range(6)
    ]


def test_deterministic_scoring_rewards_craft_and_penalizes_commodity() -> None:
    indie_brand = _sample_brand(
        story="Founded in Jaipur, our independent atelier creates handcrafted small-batch natural dye handloom pieces.",
        desc="Contemporary slow fashion studio rooted in Bagru craft.",
    )
    indie_result = evaluate_brand_deterministic(indie_brand, _sample_products(), _sample_images())
    assert indie_result.evaluation_method == EvaluationMethod.DETERMINISTIC
    assert indie_result.is_subjective_assessment is True
    assert indie_result.overall_score >= 70.0
    assert indie_result.recommendation == ReviewRecommendation.APPROVE_CANDIDATE

    commodity_brand = _sample_brand(
        story="Wholesale bulk order dropship deals with cheap price and flash sale 90% every day.",
        desc="Multi-brand reseller with lowest price guaranteed.",
    )
    commodity_result = evaluate_brand_deterministic(commodity_brand, [], [])
    assert commodity_result.overall_score < indie_result.overall_score - 20.0


def test_groq_ai_evaluator_caches_and_falls_back_on_error(db_manager) -> None:
    calls = 0
    ai_json = {
        "brand_identity": 86,
        "product_originality": 84,
        "visual_quality": 82,
        "audience_relevance": 88,
        "editorial_suitability": 87,
        "explanation": "Strong independent craft identity rooted in Jaipur natural dyeing.",
        "supporting_evidence": ["Stated location: Jaipur, India", "5 INR products extracted"],
        "missing_information": [],
        "recommendation": "approve_candidate",
    }

    def ok_handler(request):
        nonlocal calls
        calls += 1
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": json.dumps(ai_json)}}]},
        )

    cfg = EngineConfig(groq_api_key="test-secret-key-not-real", groq_model="llama-3.3-70b-versatile")
    brand = _sample_brand("Independent Jaipur handloom atelier.", "Contemporary block print fashion.")

    with db_manager.session() as session:
        provider = GroqAIProvider(cfg, cache_repo=CacheRepository(session), transport=httpx.MockTransport(ok_handler))
        evaluator = BrandEvaluator(ai_provider=provider)
        res1 = evaluator.evaluate(brand, _sample_products(), _sample_images(), use_ai=True)
        res2 = evaluator.evaluate(brand, _sample_products(), _sample_images(), use_ai=True)
        assert res1.evaluation_method == EvaluationMethod.GROQ_AI
        assert res1.model_name == "llama-3.3-70b-versatile"
        assert res2.overall_score == res1.overall_score
        assert calls == 1  # Second evaluation served from AI cache

    # Test rate-limit (429) graceful deterministic fallback
    def rate_limit_handler(request):
        return httpx.Response(429, json={"error": "rate_limit_exceeded"})

    failing_provider = GroqAIProvider(cfg, transport=httpx.MockTransport(rate_limit_handler))
    fallback_evaluator = BrandEvaluator(ai_provider=failing_provider)
    fallback_res = fallback_evaluator.evaluate(brand, _sample_products(), _sample_images(), use_ai=True)
    assert fallback_res.evaluation_method == EvaluationMethod.DETERMINISTIC
