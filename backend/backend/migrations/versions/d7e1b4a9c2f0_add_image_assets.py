"""add image assets for Image Engine integration

Additive migration: stores image provenance and alternative candidates keyed to
canonical UNFOUND brands/products. Also widens catalogue image URLs so a full
official source URL can be stored when a candidate is explicitly approved.

Revision ID: d7e1b4a9c2f0
Revises: c4a7e9d1b2f3
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "d7e1b4a9c2f0"
down_revision: Union[str, Sequence[str], None] = "c4a7e9d1b2f3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "image_assets",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("entity_type", sa.String(length=32), nullable=False),
        sa.Column("entity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("brand_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("product_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("role", sa.String(length=32), nullable=False, server_default="primary"),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="candidate"),
        sa.Column("image_url", sa.String(length=2048), nullable=False),
        sa.Column("source_url", sa.String(length=2048), nullable=True),
        sa.Column("source_page_url", sa.String(length=2048), nullable=True),
        sa.Column("local_path", sa.String(length=500), nullable=True),
        sa.Column("alt_text", sa.Text(), nullable=True),
        sa.Column("width", sa.Integer(), nullable=True),
        sa.Column("height", sa.Integer(), nullable=True),
        sa.Column("image_format", sa.String(length=32), nullable=True),
        sa.Column("permission_status", sa.String(length=32), nullable=False, server_default="unknown"),
        sa.Column("licence_note", sa.Text(), nullable=True),
        sa.Column("attribution", sa.Text(), nullable=True),
        sa.Column("provenance", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("engine_image_id", sa.String(length=64), nullable=True),
        sa.Column("engine_brand_id", sa.String(length=64), nullable=True),
        sa.Column("engine_product_id", sa.String(length=64), nullable=True),
        sa.Column("approved_by", sa.String(length=200), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reviewed_by", sa.String(length=200), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_image_assets_entity_status", "image_assets", ["entity_type", "entity_id", "status"])
    op.create_index("ix_image_assets_brand_id", "image_assets", ["brand_id"])
    op.create_index("ix_image_assets_product_id", "image_assets", ["product_id"])

    for table in ("brands", "products", "events"):
        op.alter_column(
            table,
            "image_url",
            existing_type=sa.String(length=500),
            type_=sa.String(length=2048),
            existing_nullable=True,
        )


def downgrade() -> None:
    for table in ("events", "products", "brands"):
        op.alter_column(
            table,
            "image_url",
            existing_type=sa.String(length=2048),
            type_=sa.String(length=500),
            existing_nullable=True,
        )
    op.drop_index("ix_image_assets_product_id", table_name="image_assets")
    op.drop_index("ix_image_assets_brand_id", table_name="image_assets")
    op.drop_index("ix_image_assets_entity_status", table_name="image_assets")
    op.drop_table("image_assets")
