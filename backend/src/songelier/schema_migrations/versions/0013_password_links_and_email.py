"""password links and email

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-12 14:24:17.683650
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0013"
down_revision: str | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# The table is copied to change it, and the copy would lose the collation that
# makes usernames ignore case.
USERNAME = sa.Column("username", sa.String(40, collation="NOCASE"), nullable=False)


def upgrade() -> None:
    op.create_table(
        "password_links",
        sa.Column("member_id", sa.Integer(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["member_id"], ["members.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("member_id"),
        sa.UniqueConstraint("token_hash"),
    )
    with op.batch_alter_table("members", reflect_args=(USERNAME,)) as batch_op:
        batch_op.add_column(sa.Column("email", sa.String(length=254), nullable=True))
        batch_op.alter_column(
            "password_hash", existing_type=sa.VARCHAR(), nullable=True
        )


def downgrade() -> None:
    with op.batch_alter_table("members", reflect_args=(USERNAME,)) as batch_op:
        batch_op.alter_column(
            "password_hash", existing_type=sa.VARCHAR(), nullable=False
        )
        batch_op.drop_column("email")

    op.drop_table("password_links")
