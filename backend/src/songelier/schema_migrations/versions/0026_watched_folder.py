"""watched folder

Revision ID: 0026
Revises: 0025
Create Date: 2026-12-25 14:51:01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0026"
down_revision: str | None = "0025"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "watched_files",
        sa.Column("path", sa.String(), nullable=False),
        sa.Column("size", sa.BigInteger(), nullable=False),
        sa.Column("modified", sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint("path"),
    )
    for table in ("migrations", "tracks"):
        op.add_column(
            table,
            sa.Column("watched", sa.Boolean(), nullable=False, server_default="0"),
        )
    for name in ("replace", "replaced"):
        op.add_column(
            "migration_matches",
            sa.Column(name, sa.Boolean(), nullable=False, server_default="0"),
        )
    op.add_column("migration_matches", sa.Column("target", sa.String()))
    op.add_column("migration_matches", sa.Column("not_replaced", sa.String()))


def downgrade() -> None:
    for name in ("not_replaced", "target", "replaced", "replace"):
        op.drop_column("migration_matches", name)
    for table in ("tracks", "migrations"):
        op.drop_column(table, "watched")
    op.drop_table("watched_files")
