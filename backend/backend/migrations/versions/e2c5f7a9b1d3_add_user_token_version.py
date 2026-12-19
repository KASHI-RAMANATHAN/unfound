"""add user token_version for session invalidation

Additive migration. Every issued JWT carries the user's token_version. Logging
out increments the version, so earlier tokens stop authorising requests.

Revision ID: e2c5f7a9b1d3
Revises: d7e1b4a9c2f0
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "e2c5f7a9b1d3"
down_revision: Union[str, Sequence[str], None] = "d7e1b4a9c2f0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("token_version", sa.Integer(), nullable=False, server_default="0"),
    )


def downgrade() -> None:
    op.drop_column("users", "token_version")
