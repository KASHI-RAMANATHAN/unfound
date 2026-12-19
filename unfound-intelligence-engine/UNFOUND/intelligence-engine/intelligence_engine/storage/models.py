"""SQLAlchemy 2.x ORM models for UNFOUND Intelligence Engine."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def _uuid_str() -> str:
    return str(uuid.uuid4())


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class SourceORM(Base):
    __tablename__ = "sources"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    url: Mapped[str] = mapped_column(String(2048), nullable=False, unique=True)
    source_type: Mapped[str] = mapped_column(String(64), nullable=False)
    discovery_method: Mapped[str] = mapped_column(String(64), nullable=False)
    last_checked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    crawl_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    permission_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now)


class BrandORM(Base):
    __tablename__ = "brands"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    official_website: Mapped[str] = mapped_column(String(2048), nullable=False)
    canonical_domain: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    category: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    subcategory: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    location: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    brand_story: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    social_links: Mapped[dict[str, str]] = mapped_column(JSON, nullable=False, default=dict)
    contact_email: Mapped[Optional[str]] = mapped_column(String(320), nullable=True)
    discovery_source: Mapped[str] = mapped_column(String(255), nullable=False)
    discovery_source_url: Mapped[Optional[str]] = mapped_column(String(2048), nullable=True)
    discovered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now)
    last_researched_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    research_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    editorial_status: Mapped[str] = mapped_column(String(32), nullable=False, default="DISCOVERED", index=True)
    latest_overall_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    visual_signals: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    is_synthetic_test: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    products: Mapped[list["ProductORM"]] = relationship(
        back_populates="brand", cascade="all, delete-orphan"
    )
    images: Mapped[list["ImageReferenceORM"]] = relationship(
        back_populates="brand", cascade="all, delete-orphan"
    )
    evaluations: Mapped[list["EvaluationORM"]] = relationship(
        back_populates="brand", cascade="all, delete-orphan"
    )
    reviews: Mapped[list["ReviewORM"]] = relationship(
        back_populates="brand", cascade="all, delete-orphan"
    )


class ProductORM(Base):
    __tablename__ = "products"
    __table_args__ = (UniqueConstraint("brand_id", "product_url", name="uq_brand_product_url"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    brand_id: Mapped[str] = mapped_column(ForeignKey("brands.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(512), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    category: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    price: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    currency: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    product_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    image_urls: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    source_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    last_checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now)

    brand: Mapped["BrandORM"] = relationship(back_populates="products")


class EvidenceORM(Base):
    __tablename__ = "evidence"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    entity_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    entity_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    field_name: Mapped[str] = mapped_column(String(128), nullable=False)
    extracted_value: Mapped[str] = mapped_column(Text, nullable=False)
    source_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    extraction_method: Mapped[str] = mapped_column(String(128), nullable=False)
    extracted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.7)
    verification_status: Mapped[str] = mapped_column(String(32), nullable=False, default="extracted")


class ImageReferenceORM(Base):
    __tablename__ = "image_references"
    __table_args__ = (UniqueConstraint("brand_id", "image_url", name="uq_brand_image_url"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    brand_id: Mapped[str] = mapped_column(ForeignKey("brands.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("products.id", ondelete="SET NULL"), nullable=True
    )
    image_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    source_page_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    alt_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    width: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    height: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    image_format: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    discovered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now)
    discovery_status: Mapped[str] = mapped_column(String(32), nullable=False, default="discovered")
    reuse_permission: Mapped[str] = mapped_column(String(32), nullable=False, default="unknown")
    is_cleared_asset: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    licence_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    attribution: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    brand: Mapped["BrandORM"] = relationship(back_populates="images")


class EvaluationORM(Base):
    __tablename__ = "evaluations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    brand_id: Mapped[str] = mapped_column(ForeignKey("brands.id", ondelete="CASCADE"), nullable=False, index=True)
    brand_identity_score: Mapped[float] = mapped_column(Float, nullable=False)
    product_originality_score: Mapped[float] = mapped_column(Float, nullable=False)
    visual_quality_score: Mapped[float] = mapped_column(Float, nullable=False)
    audience_relevance_score: Mapped[float] = mapped_column(Float, nullable=False)
    editorial_suitability_score: Mapped[float] = mapped_column(Float, nullable=False)
    overall_score: Mapped[float] = mapped_column(Float, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    supporting_evidence: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    confidence_level: Mapped[str] = mapped_column(String(32), nullable=False)
    missing_information: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    recommendation: Mapped[str] = mapped_column(String(64), nullable=False)
    evaluation_method: Mapped[str] = mapped_column(String(32), nullable=False)
    model_name: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    is_subjective_assessment: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now)

    brand: Mapped["BrandORM"] = relationship(back_populates="evaluations")


class ReviewORM(Base):
    __tablename__ = "reviews"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    brand_id: Mapped[str] = mapped_column(ForeignKey("brands.id", ondelete="CASCADE"), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    resulting_status: Mapped[str] = mapped_column(String(32), nullable=False)
    reviewer: Mapped[str] = mapped_column(String(128), nullable=False, default="human_editor")
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    changes_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    reviewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now)

    brand: Mapped["BrandORM"] = relationship(back_populates="reviews")


class CrawlCacheORM(Base):
    __tablename__ = "crawl_cache"

    url: Mapped[str] = mapped_column(String(2048), primary_key=True)
    etag: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    last_modified: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    content_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    status_code: Mapped[int] = mapped_column(Integer, nullable=False, default=200)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now)


class AICacheORM(Base):
    __tablename__ = "ai_cache"

    cache_key: Mapped[str] = mapped_column(String(128), primary_key=True)
    model_name: Mapped[str] = mapped_column(String(128), nullable=False)
    response_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now)
