import uuid
from typing import TYPE_CHECKING, List, Optional
from sqlalchemy import Boolean, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base, TimestampMixin
from app.core.enums import UserRole
if TYPE_CHECKING:
    from app.modules.collections.models import Collection, Save

class User(Base, TimestampMixin):
    __tablename__ = "users"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), default=UserRole.USER.value, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # Incremented on logout; tokens carrying an older version are rejected.
    token_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    preferences: Mapped[Optional["UserPreference"]] = relationship(back_populates="user", uselist=False, cascade="all, delete-orphan")
    saves: Mapped[List["Save"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    collections: Mapped[List["Collection"]] = relationship(back_populates="owner", cascade="all, delete-orphan")

class UserPreference(Base, TimestampMixin):
    __tablename__ = "user_preferences"
    __table_args__ = (UniqueConstraint("user_id", name="uq_user_preferences_user"),)
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    preferred_cities: Mapped[Optional[list]] = mapped_column(ARRAY(String(120)), nullable=True)
    preferred_categories: Mapped[Optional[list]] = mapped_column(ARRAY(String(80)), nullable=True)
    preferred_regions: Mapped[Optional[list]] = mapped_column(ARRAY(String(120)), nullable=True)
    preferred_styles: Mapped[Optional[list]] = mapped_column(ARRAY(String(80)), nullable=True)
    budget_max_minor: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    locale: Mapped[str] = mapped_column(String(16), default="en-IN", nullable=False)
    extra: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    user: Mapped["User"] = relationship(back_populates="preferences")
