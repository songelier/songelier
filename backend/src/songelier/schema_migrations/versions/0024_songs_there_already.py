"""songs there already

Revision ID: 0024
Revises: 0023
Create Date: 2026-12-13 19:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0024"
down_revision: str | None = "0023"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("tracks", sa.Column("source_path", sa.String(), nullable=True))
    op.add_column(
        "migration_albums",
        sa.Column("completes", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.create_table(
        "migration_matches",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("migration_id", sa.Integer(), nullable=False),
        sa.Column("track_id", sa.Integer(), nullable=False),
        sa.Column("path", sa.String(), nullable=False),
        sa.Column("size", sa.BigInteger(), nullable=False),
        sa.Column("seconds", sa.Double(), nullable=False),
        sa.Column("codec", sa.String(length=20), nullable=False),
        sa.Column("history", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(
            ["migration_id"], ["migrations.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["track_id"], ["tracks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    for column in ("migration_id", "track_id"):
        op.create_index(f"ix_migration_matches_{column}", "migration_matches", [column])


def downgrade() -> None:
    op.drop_table("migration_matches")
    op.drop_column("migration_albums", "completes")
    op.drop_column("tracks", "source_path")
