"""confirmed email addresses

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-12 14:41:45.690144
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0014"
down_revision: str | None = "0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "mail_requests",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(length=10), nullable=False),
        sa.Column("username", sa.String(length=40), nullable=False),
        sa.Column("client", sa.String(length=64), nullable=False),
        sa.Column("at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("mail_requests", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_mail_requests_at"), ["at"], unique=False)
        batch_op.create_index(
            batch_op.f("ix_mail_requests_client"), ["client"], unique=False
        )
        batch_op.create_index(
            batch_op.f("ix_mail_requests_username"), ["username"], unique=False
        )

    op.create_table(
        "email_confirmations",
        sa.Column("member_id", sa.Integer(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["member_id"], ["members.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("member_id"),
        sa.UniqueConstraint("token_hash"),
    )
    # Added in place: a copy of the table would lose the collation that makes
    # usernames ignore case.
    op.add_column(
        "members",
        sa.Column(
            "email_confirmed", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
    )
    with op.batch_alter_table("password_links", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("mailed_to", sa.String(length=254), nullable=True)
        )


def downgrade() -> None:
    with op.batch_alter_table("password_links", schema=None) as batch_op:
        batch_op.drop_column("mailed_to")

    op.drop_column("members", "email_confirmed")

    op.drop_table("email_confirmations")
    with op.batch_alter_table("mail_requests", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_mail_requests_username"))
        batch_op.drop_index(batch_op.f("ix_mail_requests_client"))
        batch_op.drop_index(batch_op.f("ix_mail_requests_at"))

    op.drop_table("mail_requests")
