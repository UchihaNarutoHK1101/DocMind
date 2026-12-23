"""documents.series: versions of one document share it

Revision ID: c7d2a91e5f30
Revises: b1cb2ffd4398
Create Date: 2026-12-24 03:00:00+07:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c7d2a91e5f30"
down_revision: str | Sequence[str] | None = "b1cb2ffd4398"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("documents", sa.Column("series", sa.String(length=255), nullable=True))


def downgrade() -> None:
    op.drop_column("documents", "series")
