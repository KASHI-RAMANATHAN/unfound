"""add media fields for brands and events

Backward-compatible additive migration: exposes first-class image references and
image reuse-permission state on brands and events, mirroring the columns already
present on products.

Revision ID: c4a7e9d1b2f3
Revises: b59fa3c608da
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "c4a7e9d1b2f3"
down_revision: Union[str, Sequence[str], None] = "b59fa3c608da"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("brands", sa.Column("image_url", sa.String(length=500), nullable=True))
    op.add_column(
        "brands",
        sa.Column(
            "image_permission_status",
            sa.String(length=32),
            nullable=False,
            server_default="unknown",
        ),
    )
    op.add_column("events", sa.Column("image_url", sa.String(length=500), nullable=True))
    op.add_column(
        "events",
        sa.Column(
            "image_permission_status",
            sa.String(length=32),
            nullable=False,
            server_default="unknown",
        ),
    )


def downgrade() -> None:
    op.drop_column("events", "image_permission_status")
    op.drop_column("events", "image_url")
    op.drop_column("brands", "image_permission_status")
    op.drop_column("brands", "image_url")
