"""Brand discovery pipeline: source registry, candidate discovery, and deduplication."""

from intelligence_engine.discovery.candidate_discovery import CandidateDiscoverer
from intelligence_engine.discovery.deduplication import (
    brand_similarity,
    deduplicate_candidates,
    is_official_brand_domain,
    normalize_brand_name,
    normalize_website_url,
)
from intelligence_engine.discovery.source_registry import SourceRegistry

__all__ = [
    "CandidateDiscoverer",
    "SourceRegistry",
    "brand_similarity",
    "deduplicate_candidates",
    "is_official_brand_domain",
    "normalize_brand_name",
    "normalize_website_url",
]
