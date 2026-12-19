import uuid
from datetime import datetime
from typing import Optional
from sqlalchemy import Boolean, DateTime, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column
from app.core.database import Base, TimestampMixin

class Source(Base, TimestampMixin):
    __tablename__ = "sources"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    domain: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    base_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    terms_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    robots_txt_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    allows_indexing: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    allows_image_use: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    requires_attribution: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    attribution_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    image_rights_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    rate_limit_per_minute: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    rate_limit_per_day: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    contact_email: Mapped[Optional[str]] = mapped_column(String(320), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_checked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    health_status: Mapped[str] = mapped_column(String(32), default="unknown", nullable=False)
    extra: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
