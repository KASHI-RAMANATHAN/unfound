import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, List, Optional
from sqlalchemy import DateTime, Index, Numeric, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import ARRAY, TSVECTOR, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base, TimestampMixin
from app.core.enums import CheckStatus, PublicationStatus
if TYPE_CHECKING:
    from app.modules.products.models import Product

class Brand(Base, TimestampMixin):
    __tablename__ = "brands"
    __table_args__ = (
        UniqueConstraint("slug", name="uq_brands_slug"),
        Index("ix_brands_publication_status", "publication_status"),
        Index("ix_brands_city_country", "city", "country"),
        Index("ix_brands_categories", "categories", postgresql_using="gin"),
        Index("ix_brands_tags", "tags", postgresql_using="gin"),
    )
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(220), nullable=False)
    official_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    domain: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, index=True)
    short_description: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    city: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    region: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    country: Mapped[str] = mapped_column(String(2), default="IN", nullable=False, index=True)
    categories: Mapped[Optional[list]] = mapped_column(ARRAY(String(80)), nullable=True)
    tags: Mapped[Optional[list]] = mapped_column(ARRAY(String(80)), nullable=True)
    styles: Mapped[Optional[list]] = mapped_column(ARRAY(String(80)), nullable=True)
    image_url: Mapped[Optional[str]] = mapped_column(String(2048), nullable=True)
    image_permission_status: Mapped[str] = mapped_column(String(32), default="unknown", nullable=False)
    publication_status: Mapped[str] = mapped_column(String(32), default=PublicationStatus.DRAFT.value, nullable=False)
    identity_check_status: Mapped[str] = mapped_column(String(32), default=CheckStatus.UNCHECKED.value, nullable=False)
    store_check_status: Mapped[str] = mapped_column(String(32), default=CheckStatus.UNCHECKED.value, nullable=False)
    editorial_check_status: Mapped[str] = mapped_column(String(32), default=CheckStatus.UNCHECKED.value, nullable=False)
    editorial_score: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 2), nullable=True)
    evidence_quality: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 2), nullable=True)
    published_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_checked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    archived_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    search_vector = mapped_column(TSVECTOR, nullable=True)
    products: Mapped[List["Product"]] = relationship(back_populates="brand", cascade="all, delete-orphan")
