import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Optional
from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import ARRAY, TSVECTOR, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base, TimestampMixin
from app.core.enums import AvailabilityStatus, ImagePermissionStatus, PublicationStatus
if TYPE_CHECKING:
    from app.modules.brands.models import Brand

class Product(Base, TimestampMixin):
    __tablename__ = "products"
    __table_args__ = (
        UniqueConstraint("brand_id", "slug", name="uq_products_brand_slug"),
        Index("ix_products_publication_status", "publication_status"),
        Index("ix_products_category", "category"),
        Index("ix_products_brand_id", "brand_id"),
        Index("ix_products_price_minor", "price_minor"),
    )
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    brand_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("brands.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(300), nullable=False)
    slug: Mapped[str] = mapped_column(String(320), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    official_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    category: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    tags: Mapped[Optional[list]] = mapped_column(ARRAY(String(80)), nullable=True)
    styles: Mapped[Optional[list]] = mapped_column(ARRAY(String(80)), nullable=True)
    price_minor: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="INR", nullable=False)
    availability: Mapped[str] = mapped_column(String(32), default=AvailabilityStatus.UNKNOWN.value, nullable=False)
    image_url: Mapped[Optional[str]] = mapped_column(String(2048), nullable=True)
    image_permission_status: Mapped[str] = mapped_column(String(32), default=ImagePermissionStatus.UNKNOWN.value, nullable=False)
    publication_status: Mapped[str] = mapped_column(String(32), default=PublicationStatus.DRAFT.value, nullable=False)
    last_checked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    published_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    archived_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    search_vector = mapped_column(TSVECTOR, nullable=True)
    brand: Mapped["Brand"] = relationship(back_populates="products")
