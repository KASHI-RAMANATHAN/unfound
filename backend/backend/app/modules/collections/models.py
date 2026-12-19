import uuid
from typing import TYPE_CHECKING, List, Optional
from sqlalchemy import ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base, TimestampMixin
from app.core.enums import CollectionVisibility
if TYPE_CHECKING:
    from app.modules.users.models import User

class Collection(Base, TimestampMixin):
    __tablename__ = "collections"
    __table_args__ = (
        UniqueConstraint("owner_id", "slug", name="uq_collections_owner_slug"),
        Index("ix_collections_visibility", "visibility"),
        Index("ix_collections_owner_id", "owner_id"),
    )
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(220), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    visibility: Mapped[str] = mapped_column(String(16), default=CollectionVisibility.PRIVATE.value, nullable=False)
    share_slug: Mapped[Optional[str]] = mapped_column(String(64), unique=True, nullable=True, index=True)
    owner: Mapped["User"] = relationship(back_populates="collections")
    items: Mapped[List["CollectionItem"]] = relationship(back_populates="collection", cascade="all, delete-orphan", order_by="CollectionItem.position")

class CollectionItem(Base, TimestampMixin):
    __tablename__ = "collection_items"
    __table_args__ = (
        UniqueConstraint("collection_id", "entity_type", "entity_id", name="uq_collection_items_entity"),
        Index("ix_collection_items_collection_id", "collection_id"),
    )
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    collection_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("collections.id", ondelete="CASCADE"), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(32), nullable=False)
    entity_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    collection: Mapped["Collection"] = relationship(back_populates="items")

class Save(Base, TimestampMixin):
    __tablename__ = "saves"
    __table_args__ = (
        UniqueConstraint("user_id", "entity_type", "entity_id", name="uq_saves_user_entity"),
        Index("ix_saves_user_id", "user_id"),
        Index("ix_saves_entity", "entity_type", "entity_id"),
    )
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(32), nullable=False)
    entity_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    user: Mapped["User"] = relationship(back_populates="saves")
