"""Deterministic brand evaluation and scoring rubric (zero-AI baseline)."""

from __future__ import annotations

import re

from intelligence_engine.quality.validation import validate_brand_readiness
from intelligence_engine.schemas import (
    BrandRead,
    ConfidenceLevel,
    EvaluationDimensionScores,
    EvaluationMethod,
    EvaluationResult,
    ImageReferenceRead,
    ProductRead,
    ReviewRecommendation,
)

_CRAFT_AND_INDIE_CUES = (
    "independent",
    "homegrown",
    "small batch",
    "small-batch",
    "handcrafted",
    "handmade",
    "artisan",
    "atelier",
    "studio",
    "handloom",
    "block print",
    "block-printed",
    "natural dye",
    "sustainable",
    "upcycled",
    "slow fashion",
    "limited edition",
    "crafted in india",
    "made in india",
    "designed in india",
    "indigenous",
    "bespoke",
    "botanical",
    "ceramic",
    "silver",
    "streetwear",
    "archive",
    "unisex",
)

_CULTURAL_GENZ_CUES = (
    "contemporary",
    "culture",
    "community",
    "drop",
    "capsule",
    "experimental",
    "minimal",
    "sculptural",
    "playful",
    "subculture",
    "editorial",
    "modern indian",
    "genderless",
    "clean beauty",
    "conscious",
    "ethical",
    "craft",
)

_COMMODITY_PENALTY_CUES = (
    "wholesale",
    "bulk order",
    "dropship",
    "lowest price guaranteed",
    "flash sale 90%",
    "cheap price",
    "free gift with every order",
    "multi-brand reseller",
)


def _count_phrase_hits(text: str, phrases: tuple[str, ...]) -> list[str]:
    lower = text.lower()
    return [p for p in phrases if re.search(rf"\b{re.escape(p)}\b", lower)]


def _clamp(val: float) -> float:
    return round(max(0.0, min(100.0, val)), 1)


def evaluate_brand_deterministic(
    brand: BrandRead,
    products: list[ProductRead],
    images: list[ImageReferenceRead],
) -> EvaluationResult:
    """Compute transparent, reproducible scores from extracted facts alone."""
    readiness = validate_brand_readiness(brand, len(products), len(images))
    combined_text = " ".join(
        filter(
            None,
            [
                brand.name,
                brand.description,
                brand.brand_story,
                brand.category,
                brand.subcategory,
                *[p.name for p in products[:15]],
                *[p.description or "" for p in products[:10]],
            ],
        )
    )

    craft_hits = _count_phrase_hits(combined_text, _CRAFT_AND_INDIE_CUES)
    cultural_hits = _count_phrase_hits(combined_text, _CULTURAL_GENZ_CUES)
    penalty_hits = _count_phrase_hits(combined_text, _COMMODITY_PENALTY_CUES)
    penalty = min(25.0, len(penalty_hits) * 8.0)

    # 1. Brand Identity (0-100)
    identity_score = 32.0
    if brand.description and len(brand.description) >= 40:
        identity_score += 14.0
    if brand.brand_story and len(brand.brand_story) >= 120:
        identity_score += 18.0
    elif brand.brand_story and len(brand.brand_story) >= 40:
        identity_score += 10.0
    if brand.location:
        identity_score += 8.0
    if brand.category:
        identity_score += 6.0
    identity_score += min(18.0, len(craft_hits) * 4.5)
    identity_score -= penalty

    # 2. Product Originality (0-100)
    product_score = 25.0
    if len(products) >= 5:
        product_score += 20.0
    elif len(products) >= 1:
        product_score += 12.0
    priced_products = [p for p in products if p.price is not None]
    if priced_products:
        product_score += 10.0
    unique_names = {p.name.lower().strip() for p in products}
    if len(unique_names) >= 3:
        product_score += 8.0
    described_products = [p for p in products if p.description and len(p.description) >= 30]
    if described_products:
        product_score += 8.0
    product_score += min(22.0, (len(craft_hits) + len(cultural_hits)) * 3.5)
    product_score -= penalty

    # 3. Visual Quality (0-100)
    visual_score = 28.0
    vis = brand.visual_signals or {}
    if vis.get("has_responsive_viewport"):
        visual_score += 8.0
    if vis.get("has_open_graph"):
        visual_score += 7.0
    if vis.get("has_json_ld"):
        visual_score += 7.0
    fonts = vis.get("fonts_detected") or []
    if len(fonts) >= 1:
        visual_score += 10.0
    if len(images) >= 8:
        visual_score += 18.0
    elif len(images) >= 3:
        visual_score += 12.0
    elif len(images) >= 1:
        visual_score += 6.0
    alt_ratio = float(vis.get("avg_alt_text_ratio") or 0.0)
    visual_score += round(alt_ratio * 14.0, 1)

    # 4. Audience Relevance (0-100)
    audience_score = 35.0
    if brand.location and "india" in brand.location.lower():
        audience_score += 14.0
    if any(p.currency == "INR" for p in products):
        audience_score += 10.0
    audience_score += min(22.0, len(cultural_hits) * 5.5)
    audience_score += min(12.0, len(craft_hits) * 3.0)
    if brand.social_links:
        audience_score += 5.0
    audience_score -= penalty

    # 5. Editorial Suitability (0-100)
    # Intentionally NOT driven by follower count; driven by story coherence, originality, indie signals
    editorial_score = (
        0.30 * _clamp(identity_score)
        + 0.30 * _clamp(product_score)
        + 0.20 * _clamp(visual_score)
        + 0.20 * _clamp(audience_score)
    )
    if len(craft_hits) >= 2 and brand.brand_story:
        editorial_score += 5.0
    if len(products) == 0 and not brand.brand_story:
        editorial_score -= 10.0

    scores = EvaluationDimensionScores(
        brand_identity=_clamp(identity_score),
        product_originality=_clamp(product_score),
        visual_quality=_clamp(visual_score),
        audience_relevance=_clamp(audience_score),
        editorial_suitability=_clamp(editorial_score),
    )

    overall = round(
        0.22 * scores.brand_identity
        + 0.25 * scores.product_originality
        + 0.18 * scores.visual_quality
        + 0.15 * scores.audience_relevance
        + 0.20 * scores.editorial_suitability,
        1,
    )

    if readiness.completeness_score >= 0.7:
        confidence = ConfidenceLevel.HIGH
    elif readiness.completeness_score >= 0.4:
        confidence = ConfidenceLevel.MEDIUM
    else:
        confidence = ConfidenceLevel.LOW

    if confidence == ConfidenceLevel.LOW and len(products) == 0 and not brand.description:
        recommendation = ReviewRecommendation.INSUFFICIENT_DATA
    elif overall >= 68.0 and confidence in {ConfidenceLevel.HIGH, ConfidenceLevel.MEDIUM}:
        recommendation = ReviewRecommendation.APPROVE_CANDIDATE
    elif overall < 42.0 and confidence != ConfidenceLevel.LOW:
        recommendation = ReviewRecommendation.REJECT_CANDIDATE
    else:
        recommendation = ReviewRecommendation.NEEDS_REVIEW

    evidence_notes: list[str] = []
    if brand.location:
        evidence_notes.append(f"Stated location: {brand.location}")
    if brand.category:
        evidence_notes.append(f"Category signal: {brand.category}")
    if products:
        evidence_notes.append(f"{len(products)} product(s) extracted from {brand.canonical_domain}")
    if images:
        evidence_notes.append(f"{len(images)} image reference(s) discovered (alt coverage {int(alt_ratio * 100)}%)")
    if craft_hits:
        evidence_notes.append(f"Craft/indie vocabulary cues: {', '.join(craft_hits[:5])}")
    if fonts:
        evidence_notes.append(f"Typography detected: {', '.join(fonts[:3])}")
    if penalty_hits:
        evidence_notes.append(f"Commodity/reseller cues penalized: {', '.join(penalty_hits[:3])}")

    explanation = (
        f"Deterministic editorial score {overall}/100 ({confidence.value} confidence). "
        f"Evaluated across {len(products)} extracted product(s) and {len(images)} image reference(s)."
    )
    if readiness.missing_fields:
        explanation += f" Missing data: {', '.join(readiness.missing_fields)}."

    return EvaluationResult(
        brand_id=brand.id,
        scores=scores,
        overall_score=overall,
        explanation=explanation,
        supporting_evidence=evidence_notes,
        confidence_level=confidence,
        missing_information=readiness.missing_fields,
        recommendation=recommendation,
        evaluation_method=EvaluationMethod.DETERMINISTIC,
        model_name=None,
        is_subjective_assessment=True,
    )
