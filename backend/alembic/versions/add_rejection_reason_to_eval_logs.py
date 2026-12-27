"""Add rejection_reason column to strategy_eval_logs

Revision ID: add_rejection_reason
Revises: add_ai_review
Create Date: 2026-02-26
"""

from alembic import op
import sqlalchemy as sa

revision: str = "add_rejection_reason"
down_revision: str = "add_ai_review"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "strategy_eval_logs",
        sa.Column("rejection_reason", sa.String(50), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("strategy_eval_logs", "rejection_reason")
