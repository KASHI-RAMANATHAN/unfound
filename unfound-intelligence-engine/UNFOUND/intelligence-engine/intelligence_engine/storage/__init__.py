"""Storage layer for UNFOUND Intelligence Engine."""

from intelligence_engine.storage.database import DatabaseManager, create_database_manager
from intelligence_engine.storage.models import (
    AICacheORM,
    Base,
    BrandORM,
    CrawlCacheORM,
    EvaluationORM,
    EvidenceORM,
    ImageReferenceORM,
    ProductORM,
    ReviewORM,
    SourceORM,
)
from intelligence_engine.storage.repositories import (
    BrandRepository,
    CacheRepository,
    EvaluationRepository,
    EvidenceRepository,
    ImageRepository,
    ProductRepository,
    ReviewRepository,
    SourceRepository,
)

__all__ = [
    "AICacheORM",
    "Base",
    "BrandORM",
    "BrandRepository",
    "CacheRepository",
    "CrawlCacheORM",
    "DatabaseManager",
    "EvaluationORM",
    "EvaluationRepository",
    "EvidenceORM",
    "EvidenceRepository",
    "ImageReferenceORM",
    "ImageRepository",
    "ProductORM",
    "ProductRepository",
    "ReviewORM",
    "ReviewRepository",
    "SourceORM",
    "SourceRepository",
    "create_database_manager",
]
