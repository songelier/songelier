"""listening history of a migration

Revision ID: 0022
Revises: 0021
Create Date: 2026-12-13 17:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0022"
down_revision: str | None = "0021"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "migrated_plays",
        sa.Column("member_id", sa.Integer(), nullable=False),
        sa.Column("track_id", sa.Integer(), nullable=False),
        sa.Column("song", sa.String(), nullable=False),
        sa.Column("plays", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["member_id", "track_id"],
            ["library_entries.member_id", "library_entries.track_id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("member_id", "track_id", "song"),
    )
    op.create_table(
        "waiting_history",
        sa.Column("track_id", sa.Integer(), nullable=False),
        sa.Column("history", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(["track_id"], ["tracks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("track_id"),
    )
    op.add_column(
        "migration_songs",
        sa.Column("history", sa.JSON(), nullable=False, server_default="{}"),
    )


def downgrade() -> None:
    op.drop_column("migration_songs", "history")
    op.drop_table("waiting_history")
    op.drop_table("migrated_plays")
