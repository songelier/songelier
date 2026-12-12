"""logins by device

Revision ID: 0018
Revises: 0017
Create Date: 2026-12-12 23:20:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0018"
down_revision: str | None = "0017"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("sessions", sa.Column("device", sa.String(length=60), nullable=True))
    op.add_column("sessions", sa.Column("last_used_at", sa.DateTime(), nullable=True))


def downgrade() -> None:
    op.drop_column("sessions", "last_used_at")
    op.drop_column("sessions", "device")
