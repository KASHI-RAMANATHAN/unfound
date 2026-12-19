"""Repository abstractions decoupling pipeline logic from SQLAlchemy ORM."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Optional
from urllib.parse import urlparse

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from intelligence_engine.schemas import (
    BrandCandidate,
    BrandRead,
    BrandStatus,
    BrandUpdate,
    CrawlStatus,
    EvaluationDimensionScores,
    EvaluationMethod,
    EvaluationRead,
    EvaluationResult,
    EvidenceCreate,
    EvidenceRead,
    ImageReferenceCreate,
    ImageReferenceRead,
    PipelineStats,
    ProductCreate,
    ProductRead,
    ReviewAction,
    ReviewCreate,
    ReviewRead,
    SourceCreate,
    SourceRead,
)
from intelligence_engine.storage.models import (
    AICacheORM,
    BrandORM,
    CrawlCacheORM,
    EvaluationORM,
    EvidenceORM,
    ImageReferenceORM,
    ProductORM,
    ReviewORM,
    SourceORM,
)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def slugify(text: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return cleaned or "brand"


def extract_canonical_domain(url: str) -> str:
    parsed = urlparse(url.strip())
    host = (parsed.netloc or parsed.path.split("/")[0]).lower()
    if ":" in host:
        host = host.split(":", 1)[0]
    if host.startswith("www."):
        host = host[4:]
    return host


def _evaluation_to_schema(row: EvaluationORM) -> EvaluationRead:
    return EvaluationRead(
        id=row.id,
        brand_id=row.brand_id,
        scores=EvaluationDimensionScores(
            brand_identity=row.brand_identity_score,
            product_originality=row.product_originality_score,
            visual_quality=row.visual_quality_score,
            audience_relevance=row.audience_relevance_score,
            editorial_suitability=row.editorial_suitability_score,
        ),
        overall_score=row.overall_score,
        explanation=row.explanation,
        supporting_evidence=list(row.supporting_evidence or []),
        confidence_level=row.confidence_level,  # type: ignore[arg-type]
        missing_information=list(row.missing_information or []),
        recommendation=row.recommendation,  # type: ignore[arg-type]
        evaluation_method=EvaluationMethod(row.evaluation_method),
        model_name=row.model_name,
        is_subjective_assessment=row.is_subjective_assessment,
        evaluated_at=row.evaluated_at,
    )


def _review_to_schema(row: ReviewORM) -> ReviewRead:
    return ReviewRead(
        id=row.id,
        brand_id=row.brand_id,
        action=ReviewAction(row.action),
        resulting_status=BrandStatus(row.resulting_status),
        reviewer=row.reviewer,
        notes=row.notes,
        changes=dict(row.changes_json or {}),
        reviewed_at=row.reviewed_at,
    )


class SourceRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def upsert_source(self, data: SourceCreate) -> SourceRead:
        stmt = select(SourceORM).where(SourceORM.url == data.url)
        existing = self.session.scalar(stmt)
        if existing:
            existing.name = data.name
            existing.source_type = data.source_type.value
            existing.discovery_method = data.discovery_method.value
            existing.permission_notes = data.permission_notes
            existing.enabled = data.enabled
            if data.seed_brands:
                existing.metadata_json = {**existing.metadata_json, "seed_brands": data.seed_brands}
            self.session.flush()
            return SourceRead.model_validate(existing)

        row = SourceORM(
            name=data.name,
            url=data.url,
            source_type=data.source_type.value,
            discovery_method=data.discovery_method.value,
            permission_notes=data.permission_notes,
            enabled=data.enabled,
            metadata_json={"seed_brands": data.seed_brands} if data.seed_brands else {},
        )
        self.session.add(row)
        self.session.flush()
        return SourceRead.model_validate(row)

    def get_source(self, source_id: str) -> Optional[SourceORM]:
        return self.session.get(SourceORM, source_id)

    def list_sources(self, enabled_only: bool = False) -> list[SourceORM]:
        stmt = select(SourceORM).order_by(SourceORM.created_at.asc())
        if enabled_only:
            stmt = stmt.where(SourceORM.enabled.is_(True))
        return list(self.session.scalars(stmt).all())

    def set_enabled(self, source_id: str, enabled: bool) -> Optional[SourceRead]:
        row = self.session.get(SourceORM, source_id)
        if not row:
            return None
        row.enabled = enabled
        if not enabled:
            row.crawl_status = CrawlStatus.DISABLED.value
        elif row.crawl_status == CrawlStatus.DISABLED.value:
            row.crawl_status = CrawlStatus.PENDING.value
        self.session.flush()
        return SourceRead.model_validate(row)

    def mark_checked(self, source_id: str, status: CrawlStatus) -> None:
        row = self.session.get(SourceORM, source_id)
        if row:
            row.last_checked_at = _utc_now()
            row.crawl_status = status.value
            self.session.flush()


class BrandRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_by_id(self, brand_id: str) -> Optional[BrandORM]:
        return self.session.get(BrandORM, brand_id)

    def get_by_domain(self, canonical_domain: str) -> Optional[BrandORM]:
        stmt = select(BrandORM).where(BrandORM.canonical_domain == canonical_domain.lower())
        return self.session.scalar(stmt)

    def get_by_slug(self, slug: str) -> Optional[BrandORM]:
        stmt = select(BrandORM).where(BrandORM.slug == slug)
        return self.session.scalar(stmt)

    def list_brands(
        self,
        status: Optional[BrandStatus] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[BrandRead]:
        stmt = select(BrandORM).order_by(BrandORM.discovered_at.desc())
        if status is not None:
            stmt = stmt.where(BrandORM.editorial_status == status.value)
        stmt = stmt.limit(limit).offset(offset)
        return [BrandRead.model_validate(row) for row in self.session.scalars(stmt).all()]

    def list_for_research(self, limit: int = 20) -> list[BrandORM]:
        stmt = (
            select(BrandORM)
            .where(
                or_(
                    and_(
                        BrandORM.editorial_status == BrandStatus.DISCOVERED.value,
                        BrandORM.research_status == CrawlStatus.PENDING.value,
                    ),
                    BrandORM.editorial_status == BrandStatus.RESEARCHABLE_AGAIN.value,
                )
            )
            .order_by(BrandORM.discovered_at.asc())
            .limit(limit)
        )
        return list(self.session.scalars(stmt).all())

    def create_from_candidate(self, candidate: BrandCandidate) -> tuple[BrandRead, bool]:
        domain = extract_canonical_domain(candidate.official_website)
        existing = self.get_by_domain(domain)
        if existing:
            return BrandRead.model_validate(existing), False

        base_slug = slugify(candidate.name)
        slug = base_slug
        suffix = 2
        while self.get_by_slug(slug) is not None:
            slug = f"{base_slug}-{suffix}"
            suffix += 1

        row = BrandORM(
            name=candidate.name.strip(),
            slug=slug,
            official_website=candidate.official_website.strip(),
            canonical_domain=domain,
            description=candidate.description,
            category=candidate.category,
            subcategory=candidate.subcategory,
            location=candidate.location,
            discovery_source=candidate.discovery_source,
            discovery_source_url=candidate.discovery_source_url,
            editorial_status=BrandStatus.DISCOVERED.value,
            research_status=CrawlStatus.PENDING.value,
            is_synthetic_test=candidate.is_synthetic_test,
        )
        self.session.add(row)
        self.session.flush()
        return BrandRead.model_validate(row), True

    def update_fields(self, brand_id: str, patch: BrandUpdate) -> Optional[BrandRead]:
        row = self.session.get(BrandORM, brand_id)
        if not row:
            return None
        data = patch.model_dump(exclude_none=True)
        for field, value in data.items():
            setattr(row, field, value)
        if patch.official_website:
            row.canonical_domain = extract_canonical_domain(patch.official_website)
        self.session.flush()
        return BrandRead.model_validate(row)

    def update_research_outcome(
        self,
        brand_id: str,
        crawl_status: CrawlStatus,
        extracted_fields: dict[str, Any],
        visual_signals: Optional[dict[str, Any]] = None,
    ) -> Optional[BrandRead]:
        row = self.session.get(BrandORM, brand_id)
        if not row:
            return None
        row.last_researched_at = _utc_now()
        row.research_status = crawl_status.value
        if crawl_status in {CrawlStatus.SUCCESS, CrawlStatus.PARTIAL}:
            if row.editorial_status in {
                BrandStatus.DISCOVERED.value,
                BrandStatus.RESEARCHABLE_AGAIN.value,
            }:
                row.editorial_status = BrandStatus.RESEARCHED.value
        elif crawl_status in {CrawlStatus.BLOCKED, CrawlStatus.FAILED}:
            if row.editorial_status in {
                BrandStatus.DISCOVERED.value,
                BrandStatus.RESEARCHABLE_AGAIN.value,
            }:
                row.editorial_status = BrandStatus.NEEDS_REVIEW.value
        for key in (
            "name",
            "description",
            "category",
            "subcategory",
            "location",
            "brand_story",
            "social_links",
            "contact_email",
        ):
            val = extracted_fields.get(key)
            if val:
                if key == "social_links" and isinstance(val, dict):
                    row.social_links = {**(row.social_links or {}), **val}
                elif key == "name" and row.name and len(row.name) >= 2:
                    # Keep curated name unless current name looks like a raw domain
                    if "." in row.name:
                        row.name = val
                elif not getattr(row, key) or key in {"description", "brand_story"}:
                    setattr(row, key, val)
        if visual_signals is not None:
            row.visual_signals = visual_signals
        self.session.flush()
        return BrandRead.model_validate(row)

    def set_status(self, brand_id: str, status: BrandStatus) -> Optional[BrandRead]:
        row = self.session.get(BrandORM, brand_id)
        if not row:
            return None
        row.editorial_status = status.value
        self.session.flush()
        return BrandRead.model_validate(row)


class ProductRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def upsert_product(self, data: ProductCreate) -> ProductRead:
        stmt = select(ProductORM).where(
            ProductORM.brand_id == data.brand_id,
            ProductORM.product_url == data.product_url,
        )
        existing = self.session.scalar(stmt)
        if existing:
            existing.name = data.name
            existing.description = data.description or existing.description
            existing.category = data.category or existing.category
            if data.price is not None:
                existing.price = data.price
                existing.currency = data.currency
            if data.image_urls:
                merged = list(dict.fromkeys([*(existing.image_urls or []), *data.image_urls]))
                existing.image_urls = merged
            existing.source_url = data.source_url
            existing.last_checked_at = data.extracted_at
            self.session.flush()
            return ProductRead.model_validate(existing)

        row = ProductORM(
            brand_id=data.brand_id,
            name=data.name,
            description=data.description,
            category=data.category,
            price=data.price,
            currency=data.currency,
            product_url=data.product_url,
            image_urls=list(dict.fromkeys(data.image_urls)),
            source_url=data.source_url,
            last_checked_at=data.extracted_at,
        )
        self.session.add(row)
        self.session.flush()
        return ProductRead.model_validate(row)

    def list_by_brand(self, brand_id: str) -> list[ProductRead]:
        stmt = select(ProductORM).where(ProductORM.brand_id == brand_id).order_by(ProductORM.name.asc())
        return [ProductRead.model_validate(r) for r in self.session.scalars(stmt).all()]


class EvidenceRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def add_evidence(self, data: EvidenceCreate) -> EvidenceRead:
        row = EvidenceORM(
            entity_type=data.entity_type,
            entity_id=data.entity_id,
            field_name=data.field_name,
            extracted_value=data.extracted_value,
            source_url=data.source_url,
            extraction_method=data.extraction_method,
            extracted_at=data.extracted_at,
            confidence=data.confidence,
            verification_status=data.verification_status.value,
        )
        self.session.add(row)
        self.session.flush()
        return EvidenceRead.model_validate(row)

    def list_for_entity(self, entity_type: str, entity_id: str) -> list[EvidenceRead]:
        stmt = (
            select(EvidenceORM)
            .where(EvidenceORM.entity_type == entity_type, EvidenceORM.entity_id == entity_id)
            .order_by(EvidenceORM.extracted_at.desc())
        )
        return [EvidenceRead.model_validate(r) for r in self.session.scalars(stmt).all()]


class ImageRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def upsert_image(self, data: ImageReferenceCreate) -> ImageReferenceRead:
        stmt = select(ImageReferenceORM).where(
            ImageReferenceORM.brand_id == data.brand_id,
            ImageReferenceORM.image_url == data.image_url,
        )
        existing = self.session.scalar(stmt)
        if existing:
            existing.source_page_url = data.source_page_url
            existing.alt_text = data.alt_text or existing.alt_text
            existing.width = data.width or existing.width
            existing.height = data.height or existing.height
            existing.image_format = data.image_format or existing.image_format
            existing.discovery_status = data.discovery_status.value
            existing.reuse_permission = data.reuse_permission.value
            existing.is_cleared_asset = data.is_cleared_asset
            existing.licence_note = data.licence_note or existing.licence_note
            existing.attribution = data.attribution or existing.attribution
            if data.product_id:
                existing.product_id = data.product_id
            self.session.flush()
            return ImageReferenceRead.model_validate(existing)

        row = ImageReferenceORM(
            brand_id=data.brand_id,
            product_id=data.product_id,
            image_url=data.image_url,
            source_page_url=data.source_page_url,
            alt_text=data.alt_text,
            width=data.width,
            height=data.height,
            image_format=data.image_format,
            discovered_at=data.discovered_at,
            discovery_status=data.discovery_status.value,
            reuse_permission=data.reuse_permission.value,
            is_cleared_asset=data.is_cleared_asset,
            licence_note=data.licence_note,
            attribution=data.attribution,
        )
        self.session.add(row)
        self.session.flush()
        return ImageReferenceRead.model_validate(row)

    def list_by_brand(self, brand_id: str) -> list[ImageReferenceRead]:
        stmt = (
            select(ImageReferenceORM)
            .where(ImageReferenceORM.brand_id == brand_id)
            .order_by(ImageReferenceORM.discovered_at.desc())
        )
        return [ImageReferenceRead.model_validate(r) for r in self.session.scalars(stmt).all()]


class EvaluationRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def save_evaluation(self, result: EvaluationResult) -> EvaluationRead:
        row = EvaluationORM(
            brand_id=result.brand_id,
            brand_identity_score=result.scores.brand_identity,
            product_originality_score=result.scores.product_originality,
            visual_quality_score=result.scores.visual_quality,
            audience_relevance_score=result.scores.audience_relevance,
            editorial_suitability_score=result.scores.editorial_suitability,
            overall_score=result.overall_score,
            explanation=result.explanation,
            supporting_evidence=result.supporting_evidence,
            confidence_level=result.confidence_level.value,
            missing_information=result.missing_information,
            recommendation=result.recommendation.value,
            evaluation_method=result.evaluation_method.value,
            model_name=result.model_name,
            is_subjective_assessment=result.is_subjective_assessment,
            evaluated_at=result.evaluated_at,
        )
        self.session.add(row)
        brand = self.session.get(BrandORM, result.brand_id)
        if brand:
            brand.latest_overall_score = result.overall_score
            if result.recommendation.value == "needs_review":
                brand.editorial_status = BrandStatus.NEEDS_REVIEW.value
            elif brand.editorial_status in {
                BrandStatus.DISCOVERED.value,
                BrandStatus.RESEARCHED.value,
                BrandStatus.RESEARCHABLE_AGAIN.value,
            }:
                brand.editorial_status = BrandStatus.EVALUATED.value
        self.session.flush()
        return _evaluation_to_schema(row)

    def get_latest_for_brand(self, brand_id: str) -> Optional[EvaluationRead]:
        stmt = (
            select(EvaluationORM)
            .where(EvaluationORM.brand_id == brand_id)
            .order_by(EvaluationORM.evaluated_at.desc())
            .limit(1)
        )
        row = self.session.scalar(stmt)
        return _evaluation_to_schema(row) if row else None


class ReviewRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def record_review(self, data: ReviewCreate, resulting_status: BrandStatus) -> ReviewRead:
        row = ReviewORM(
            brand_id=data.brand_id,
            action=data.action.value,
            resulting_status=resulting_status.value,
            reviewer=data.reviewer,
            notes=data.notes,
            changes_json=data.changes,
        )
        self.session.add(row)
        self.session.flush()
        return _review_to_schema(row)

    def list_by_brand(self, brand_id: str) -> list[ReviewRead]:
        stmt = (
            select(ReviewORM)
            .where(ReviewORM.brand_id == brand_id)
            .order_by(ReviewORM.reviewed_at.desc())
        )
        return [_review_to_schema(r) for r in self.session.scalars(stmt).all()]


class CacheRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_crawl_cache(self, url: str) -> Optional[CrawlCacheORM]:
        return self.session.get(CrawlCacheORM, url)

    def upsert_crawl_cache(
        self,
        url: str,
        etag: Optional[str],
        last_modified: Optional[str],
        content_hash: Optional[str],
        status_code: int,
    ) -> None:
        existing = self.session.get(CrawlCacheORM, url)
        if existing:
            existing.etag = etag
            existing.last_modified = last_modified
            existing.content_hash = content_hash
            existing.status_code = status_code
            existing.fetched_at = _utc_now()
        else:
            self.session.add(
                CrawlCacheORM(
                    url=url,
                    etag=etag,
                    last_modified=last_modified,
                    content_hash=content_hash,
                    status_code=status_code,
                    fetched_at=_utc_now(),
                )
            )
        self.session.flush()

    def get_ai_cache(self, cache_key: str) -> Optional[dict[str, Any]]:
        row = self.session.get(AICacheORM, cache_key)
        return dict(row.response_json) if row else None

    def set_ai_cache(self, cache_key: str, model_name: str, response_json: dict[str, Any]) -> None:
        existing = self.session.get(AICacheORM, cache_key)
        if existing:
            existing.model_name = model_name
            existing.response_json = response_json
            existing.created_at = _utc_now()
        else:
            self.session.add(
                AICacheORM(
                    cache_key=cache_key,
                    model_name=model_name,
                    response_json=response_json,
                )
            )
        self.session.flush()


def collect_pipeline_stats(session: Session) -> PipelineStats:
    total_sources = session.scalar(select(func.count(SourceORM.id))) or 0
    enabled_sources = (
        session.scalar(select(func.count(SourceORM.id)).where(SourceORM.enabled.is_(True))) or 0
    )
    total_brands = session.scalar(select(func.count(BrandORM.id))) or 0
    status_rows = session.execute(
        select(BrandORM.editorial_status, func.count(BrandORM.id)).group_by(BrandORM.editorial_status)
    ).all()
    brands_by_status = {str(status): int(count) for status, count in status_rows}

    total_products = session.scalar(select(func.count(ProductORM.id))) or 0
    total_images = session.scalar(select(func.count(ImageReferenceORM.id))) or 0
    perm_rows = session.execute(
        select(ImageReferenceORM.reuse_permission, func.count(ImageReferenceORM.id)).group_by(
            ImageReferenceORM.reuse_permission
        )
    ).all()
    images_by_permission = {str(perm): int(count) for perm, count in perm_rows}
    total_evidence = session.scalar(select(func.count(EvidenceORM.id))) or 0
    total_evaluations = session.scalar(select(func.count(EvaluationORM.id))) or 0
    total_reviews = session.scalar(select(func.count(ReviewORM.id))) or 0

    return PipelineStats(
        total_sources=int(total_sources),
        enabled_sources=int(enabled_sources),
        total_brands=int(total_brands),
        brands_by_status=brands_by_status,
        total_products=int(total_products),
        total_images=int(total_images),
        images_by_permission=images_by_permission,
        total_evidence=int(total_evidence),
        total_evaluations=int(total_evaluations),
        total_reviews=int(total_reviews),
    )
