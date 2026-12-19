"""AI-assisted brand evaluator with schema validation and deterministic fallback."""

from __future__ import annotations

import logging
from typing import Optional

from pydantic import BaseModel, Field

from intelligence_engine.evaluation.prompts import (
    SYSTEM_EVALUATION_PROMPT,
    build_brand_evaluation_prompt,
)
from intelligence_engine.evaluation.scoring import evaluate_brand_deterministic
from intelligence_engine.integrations.ai_provider import AIProvider, AIProviderError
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

logger = logging.getLogger(__name__)


class _AIResponseSchema(BaseModel):
    brand_identity: float = Field(ge=0.0, le=100.0)
    product_originality: float = Field(ge=0.0, le=100.0)
    visual_quality: float = Field(ge=0.0, le=100.0)
    audience_relevance: float = Field(ge=0.0, le=100.0)
    editorial_suitability: float = Field(ge=0.0, le=100.0)
    explanation: str = Field(min_length=5, max_length=1500)
    supporting_evidence: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    recommendation: ReviewRecommendation = ReviewRecommendation.NEEDS_REVIEW


class BrandEvaluator:
    """Evaluates brands using optional AI provider or deterministic fallback."""

    def __init__(self, ai_provider: Optional[AIProvider] = None) -> None:
        self.ai_provider = ai_provider

    def evaluate(
        self,
        brand: BrandRead,
        products: list[ProductRead],
        images: list[ImageReferenceRead],
        use_ai: bool = True,
    ) -> EvaluationResult:
        baseline = evaluate_brand_deterministic(brand, products, images)
        if not use_ai or self.ai_provider is None or not self.ai_provider.is_available:
            return baseline

        readiness = validate_brand_readiness(brand, len(products), len(images))
        user_prompt, fingerprint = build_brand_evaluation_prompt(brand, products, images)

        try:
            raw_json = self.ai_provider.complete_json(
                system_prompt=SYSTEM_EVALUATION_PROMPT,
                user_prompt=user_prompt,
                cache_key=f"{brand.id}:{fingerprint}",
            )
            validated = _AIResponseSchema.model_validate(raw_json)
        except (AIProviderError, ValueError, Exception) as exc:
            logger.warning(
                "AI evaluation failed for %s (%s); falling back to deterministic rubric.",
                brand.canonical_domain,
                exc,
            )
            return baseline

        scores = EvaluationDimensionScores(
            brand_identity=round(validated.brand_identity, 1),
            product_originality=round(validated.product_originality, 1),
            visual_quality=round(validated.visual_quality, 1),
            audience_relevance=round(validated.audience_relevance, 1),
            editorial_suitability=round(validated.editorial_suitability, 1),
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

        merged_missing = list(dict.fromkeys([*readiness.missing_fields, *validated.missing_information]))

        return EvaluationResult(
            brand_id=brand.id,
            scores=scores,
            overall_score=overall,
            explanation=validated.explanation,
            supporting_evidence=validated.supporting_evidence[:8],
            confidence_level=confidence,
            missing_information=merged_missing,
            recommendation=validated.recommendation,
            evaluation_method=EvaluationMethod.GROQ_AI,
            model_name=self.ai_provider.model_name,
            is_subjective_assessment=True,
        )
