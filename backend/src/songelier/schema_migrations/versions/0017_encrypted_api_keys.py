"""encrypted api keys

The app encrypts the keys there are when it starts, as that takes the secret key
from the settings.

Revision ID: 0017
Revises: 0016
Create Date: 2026-12-12 22:50:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0017"
down_revision: str | None = "0016"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("api_keys", schema=None) as batch_op:
        batch_op.alter_column(
            "key",
            new_column_name="readable_key",
            existing_type=sa.String(length=64),
            nullable=True,
        )
        batch_op.add_column(
            sa.Column("encrypted_key", sa.String(length=255), nullable=True)
        )


def downgrade() -> None:
    # Encrypted keys can't go back.
    op.execute("DELETE FROM api_keys WHERE readable_key IS NULL")
    with op.batch_alter_table("api_keys", schema=None) as batch_op:
        batch_op.drop_column("encrypted_key")
        batch_op.alter_column(
            "readable_key",
            new_column_name="key",
            existing_type=sa.String(length=64),
            nullable=False,
        )
