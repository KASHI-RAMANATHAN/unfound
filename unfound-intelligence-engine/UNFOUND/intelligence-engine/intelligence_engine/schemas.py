"""Stable Pydantic v2 schemas and enums for UNFOUND Intelligence Engine."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class SourceType(str, Enum):
    DIRECTORY = "directory"
    PUBLICATION = "publication"
    EDITORIAL_LIST = "editorial_list"
    SHOWCASE = "showcase"
    RSS = "rss"
    SITEMAP = "sitemap"
    COMMUNITY = "community"
    CURATED_SEED = "curated_seed"


class DiscoveryMethod(str, Enum):
    HTML_LINKS = "html_links"
    RSS_FEED = "rss_feed"
    SITEMAP_XML = "sitemap_xml"
    CURATED_JSON = "curated_json"


class CrawlStatus(str, Enum):
    PENDING = "pending"
    SUCCESS = "success"
    PARTIAL = "partial"
    BLOCKED = "blocked"
    FAILED = "failed"
    DISABLED = "disabled"


class BrandStatus(str, Enum):
    DISCOVERED = "DISCOVERED"
    RESEARCHED = "RESEARCHED"
    EVALUATED = "EVALUATED"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    RESEARCHABLE_AGAIN = "RESEARCHABLE_AGAIN"


class VerificationStatus(str, Enum):
    EXTRACTED = "extracted"
    VERIFIED = "verified"
    HUMAN_VERIFIED = "human_verified"
    UNCERTAIN = "uncertain"


class ImageDiscoveryStatus(str, Enum):
    DISCOVERED = "discovered"
    ACCESSIBLE = "accessible"
    UNREACHABLE = "unreachable"


class ImagePermissionStatus(str, Enum):
    PERMITTED = "permitted"
    RESTRICTED = "restricted"
    UNKNOWN = "unknown"


class EvaluationMethod(str, Enum):
    DETERMINISTIC = "deterministic"
    GROQ_AI = "groq_ai"


class ConfidenceLevel(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class ReviewRecommendation(str, Enum):
    APPROVE_CANDIDATE = "approve_candidate"
    NEEDS_REVIEW = "needs_review"
    REJECT_CANDIDATE = "reject_candidate"
    INSUFFICIENT_DATA = "insufficient_data"


class ReviewAction(str, Enum):
    APPROVE = "approve"
    REJECT = "reject"
    NEEDS_REVIEW = "needs_review"
    REQUEUE_RESEARCH = "requeue_research"
    EDIT = "edit"


class SourceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    url: str = Field(min_length=1, max_length=2048)
    source_type: SourceType = SourceType.CURATED_SEED
    discovery_method: DiscoveryMethod = DiscoveryMethod.HTML_LINKS
    permission_notes: str = Field(default="Publicly accessible source")
    enabled: bool = True
    seed_brands: list[dict[str, Any]] = Field(default_factory=list)


class SourceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    url: str
    source_type: SourceType
    discovery_method: DiscoveryMethod
    last_checked_at: Optional[datetime] = None
    crawl_status: CrawlStatus = CrawlStatus.PENDING
    permission_notes: str
    enabled: bool
    created_at: datetime


class BrandCandidate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    official_website: str = Field(min_length=1, max_length=2048)
    category: Optional[str] = None
    subcategory: Optional[str] = None
    location: Optional[str] = None
    description: Optional[str] = None
    discovery_source: str
    discovery_source_url: Optional[str] = None
    notes: Optional[str] = None
    is_synthetic_test: bool = False


class BrandUpdate(BaseModel):
    name: Optional[str] = None
    official_website: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = None
    subcategory: Optional[str] = None
    location: Optional[str] = None
    brand_story: Optional[str] = None
    social_links: Optional[dict[str, str]] = None
    contact_email: Optional[str] = None


class BrandRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    slug: str
    official_website: str
    canonical_domain: str
    description: Optional[str] = None
    category: Optional[str] = None
    subcategory: Optional[str] = None
    location: Optional[str] = None
    brand_story: Optional[str] = None
    social_links: dict[str, str] = Field(default_factory=dict)
    contact_email: Optional[str] = None
    discovery_source: str
    discovery_source_url: Optional[str] = None
    discovered_at: datetime
    last_researched_at: Optional[datetime] = None
    research_status: CrawlStatus = CrawlStatus.PENDING
    editorial_status: BrandStatus = BrandStatus.DISCOVERED
    latest_overall_score: Optional[float] = None
    visual_signals: dict[str, Any] = Field(default_factory=dict)
    is_synthetic_test: bool = False


class ProductCreate(BaseModel):
    brand_id: str
    name: str = Field(min_length=1, max_length=512)
    description: Optional[str] = None
    category: Optional[str] = None
    price: Optional[float] = None
    currency: Optional[str] = None
    product_url: str = Field(min_length=1, max_length=2048)
    image_urls: list[str] = Field(default_factory=list)
    source_url: str
    extracted_at: datetime = Field(default_factory=utc_now)


class ProductRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    brand_id: str
    name: str
    description: Optional[str] = None
    category: Optional[str] = None
    price: Optional[float] = None
    currency: Optional[str] = None
    product_url: str
    image_urls: list[str] = Field(default_factory=list)
    source_url: str
    last_checked_at: datetime


class EvidenceCreate(BaseModel):
    entity_type: str = Field(description="brand or product")
    entity_id: str
    field_name: str
    extracted_value: str
    source_url: str
    extraction_method: str
    extracted_at: datetime = Field(default_factory=utc_now)
    confidence: float = Field(default=0.7, ge=0.0, le=1.0)
    verification_status: VerificationStatus = VerificationStatus.EXTRACTED


class EvidenceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    entity_type: str
    entity_id: str
    field_name: str
    extracted_value: str
    source_url: str
    extraction_method: str
    extracted_at: datetime
    confidence: float
    verification_status: VerificationStatus


class ImageReferenceCreate(BaseModel):
    brand_id: str
    product_id: Optional[str] = None
    image_url: str = Field(min_length=1, max_length=2048)
    source_page_url: str = Field(min_length=1, max_length=2048)
    alt_text: Optional[str] = None
    width: Optional[int] = None
    height: Optional[int] = None
    image_format: Optional[str] = None
    discovered_at: datetime = Field(default_factory=utc_now)
    discovery_status: ImageDiscoveryStatus = ImageDiscoveryStatus.DISCOVERED
    reuse_permission: ImagePermissionStatus = ImagePermissionStatus.UNKNOWN
    is_cleared_asset: bool = False
    licence_note: Optional[str] = None
    attribution: Optional[str] = None


class ImageReferenceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    brand_id: str
    product_id: Optional[str] = None
    image_url: str
    source_page_url: str
    alt_text: Optional[str] = None
    width: Optional[int] = None
    height: Optional[int] = None
    image_format: Optional[str] = None
    discovered_at: datetime
    discovery_status: ImageDiscoveryStatus
    reuse_permission: ImagePermissionStatus
    is_cleared_asset: bool
    licence_note: Optional[str] = None
    attribution: Optional[str] = None


class EvaluationDimensionScores(BaseModel):
    brand_identity: float = Field(ge=0.0, le=100.0)
    product_originality: float = Field(ge=0.0, le=100.0)
    visual_quality: float = Field(ge=0.0, le=100.0)
    audience_relevance: float = Field(ge=0.0, le=100.0)
    editorial_suitability: float = Field(ge=0.0, le=100.0)


class EvaluationResult(BaseModel):
    brand_id: str
    scores: EvaluationDimensionScores
    overall_score: float = Field(ge=0.0, le=100.0)
    explanation: str
    supporting_evidence: list[str] = Field(default_factory=list)
    confidence_level: ConfidenceLevel
    missing_information: list[str] = Field(default_factory=list)
    recommendation: ReviewRecommendation
    evaluation_method: EvaluationMethod
    model_name: Optional[str] = None
    is_subjective_assessment: bool = True
    evaluated_at: datetime = Field(default_factory=utc_now)


class EvaluationRead(EvaluationResult):
    model_config = ConfigDict(from_attributes=True)
    id: str


class ReviewCreate(BaseModel):
    brand_id: str
    action: ReviewAction
    reviewer: str = Field(default="human_editor")
    notes: Optional[str] = None
    changes: dict[str, Any] = Field(default_factory=dict)


class ReviewRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    brand_id: str
    action: ReviewAction
    resulting_status: BrandStatus
    reviewer: str
    notes: Optional[str] = None
    changes: dict[str, Any] = Field(default_factory=dict)
    reviewed_at: datetime


class BrandBundleExport(BaseModel):
    """Complete structured export payload for a single brand."""

    brand: BrandRead
    products: list[ProductRead] = Field(default_factory=list)
    image_references: list[ImageReferenceRead] = Field(default_factory=list)
    evidence: list[EvidenceRead] = Field(default_factory=list)
    latest_evaluation: Optional[EvaluationRead] = None
    reviews: list[ReviewRead] = Field(default_factory=list)


class DiscoveryBatchResult(BaseModel):
    sources_checked: int
    candidates_found: int
    new_brands_saved: int
    duplicates_skipped: int
    errors: list[str] = Field(default_factory=list)


class ResearchResult(BaseModel):
    brand_id: str
    brand_name: str
    official_website: str
    crawl_status: CrawlStatus
    pages_fetched: int
    pages_cached_304: int
    products_extracted: int
    images_discovered: int
    evidence_recorded: int
    errors: list[str] = Field(default_factory=list)


class PipelineStats(BaseModel):
    total_sources: int
    enabled_sources: int
    total_brands: int
    brands_by_status: dict[str, int]
    total_products: int
    total_images: int
    images_by_permission: dict[str, int]
    total_evidence: int
    total_evaluations: int
    total_reviews: int
