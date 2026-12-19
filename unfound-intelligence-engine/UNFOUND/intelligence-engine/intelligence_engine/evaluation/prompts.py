"""Token-efficient structured prompts for optional AI editorial evaluation."""

from __future__ import annotations

import json
from typing import Any

from intelligence_engine.schemas import BrandRead, ImageReferenceRead, ProductRead

SYSTEM_EVALUATION_PROMPT = """You are the senior editorial curator for UNFOUND, an India-first discovery platform for Gen Z and taste-driven young consumers seeking genuinely interesting independent brands.

Rules:
1. Evaluate ONLY based on the extracted factual evidence provided below.
2. NEVER invent brand facts, locations, prices, products, or verification status.
3. Do NOT reward sheer popularity or press volume; reward distinctiveness, craft, original products, aesthetic direction, and emerging independent authenticity.
4. Return STRICT JSON matching this schema:
{
  "brand_identity": <float 0-100>,
  "product_originality": <float 0-100>,
  "visual_quality": <float 0-100>,
  "audience_relevance": <float 0-100>,
  "editorial_suitability": <float 0-100>,
  "explanation": "<2-3 concise sentences citing extracted signals and gaps>",
  "supporting_evidence": ["<short factual bullet>", ...],
  "missing_information": ["<missing fact>", ...],
  "recommendation": "<approve_candidate|needs_review|reject_candidate|insufficient_data>"
}"""


def build_brand_evaluation_prompt(
    brand: BrandRead,
    products: list[ProductRead],
    images: list[ImageReferenceRead],
) -> tuple[str, str]:
    """Return (user_prompt, content_fingerprint) for compact, deterministic caching."""
    compact_products = [
        {
            "name": p.name[:80],
            "price": p.price,
            "currency": p.currency,
            "category": p.category,
        }
        for p in products[:10]
    ]
    payload: dict[str, Any] = {
        "brand": {
            "name": brand.name,
            "website": brand.official_website,
            "category": brand.category,
            "location": brand.location,
            "description": (brand.description or "")[:400],
            "brand_story": (brand.brand_story or "")[:700],
            "social_platforms": sorted(brand.social_links.keys()),
            "has_contact_email": bool(brand.contact_email),
        },
        "products_sample": compact_products,
        "total_products_extracted": len(products),
        "visual_signals": brand.visual_signals,
        "total_images_discovered": len(images),
        "images_with_alt_text": sum(1 for i in images if i.alt_text),
    }
    serialized = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    user_prompt = f"Evaluate this Indian independent brand candidate for UNFOUND:\n{serialized}"
    return user_prompt, serialized
