"""playlists of a migration

Revision ID: 0023
Revises: 0022
Create Date: 2026-12-13 18:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0023"
down_revision: str | None = "0022"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("playlists", sa.Column("library_id", sa.String(), nullable=True))
    op.add_column("playlist_entries", sa.Column("place", sa.Integer(), nullable=True))
    op.create_table(
        "playlist_gaps",
        sa.Column("playlist_id", sa.Integer(), nullable=False),
        sa.Column("place", sa.Integer(), nullable=False),
        sa.Column("song", sa.String(), nullable=False),
        sa.ForeignKeyConstraint(["playlist_id"], ["playlists.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("playlist_id", "place"),
    )
    op.create_index("ix_playlist_gaps_song", "playlist_gaps", ["song"])


def downgrade() -> None:
    op.drop_table("playlist_gaps")
    op.drop_column("playlist_entries", "place")
    op.drop_column("playlists", "library_id")
