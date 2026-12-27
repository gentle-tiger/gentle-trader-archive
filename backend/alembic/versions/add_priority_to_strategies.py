"""Add priority column to strategies

Revision ID: add_priority
Revises: add_rejection_reason
Create Date: 2026-02-26
"""

from alembic import op
import sqlalchemy as sa

revision: str = "add_priority"
down_revision: str = "add_rejection_reason"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "strategies",
        sa.Column("priority", sa.Integer(), nullable=False, server_default="10"),
    )


def downgrade() -> None:
    op.drop_column("strategies", "priority")
