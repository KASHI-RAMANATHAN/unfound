"""Storage for image provenance and alternative candidates.

Existing catalogue images are stored as ``current`` assets. Alternatives from the
existing Intelligence Engine image subsystem are stored as ``candidate`` assets.
A candidate never changes a catalogue record until an admin explicitly approves it.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional
from sqlalchemy import DateTime, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column
from app.core.database import Base, TimestampMixin


class ImageAsset(Base, TimestampMixin):
    __tablename__ = "image_assets"
    __table_args__ = (
        Index("ix_image_assets_entity_status", "entity_type", "entity_id", "status"),
        Index("ix_image_assets_brand_id", "brand_id"),
        Index("ix_image_assets_product_id", "product_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    entity_type: Mapped[str] = mapped_column(String(32), nullable=False)
    entity_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    brand_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    product_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    role: Mapped[str] = mapped_column(String(32), default="primary", nullable=False)
    # current | candidate | rejected | superseded
    status: Mapped[str] = mapped_column(String(16), default="candidate", nullable=False)

    image_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    source_url: Mapped[Optional[str]] = mapped_column(String(2048), nullable=True)
    source_page_url: Mapped[Optional[str]] = mapped_column(String(2048), nullable=True)
    local_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    alt_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    width: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    height: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    image_format: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    permission_status: Mapped[str] = mapped_column(String(32), default="unknown", nullable=False)
    licence_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    attribution: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    provenance: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)

    engine_image_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    engine_brand_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    engine_product_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    approved_by: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    reviewed_by: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    review_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
