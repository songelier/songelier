"""held back by a migration

Revision ID: 0021
Revises: 0020
Create Date: 2026-12-13 16:30:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0021"
down_revision: str | None = "0020"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Added in place: Alembic would copy the table for the foreign key, and lose
    # the triggers that keep the search index.
    op.execute(
        "ALTER TABLE tracks ADD COLUMN migration_id INTEGER REFERENCES migrations (id)"
    )
    op.create_index("ix_tracks_migration_id", "tracks", ["migration_id"])
    op.add_column(
        "migration_albums",
        sa.Column("held", sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade() -> None:
    op.drop_column("migration_albums", "held")
    op.drop_index("ix_tracks_migration_id", "tracks")
    op.drop_column("tracks", "migration_id")
