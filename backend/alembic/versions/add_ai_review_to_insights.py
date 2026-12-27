"""Add ai_review and conclusion columns to strategy_insights

Revision ID: add_ai_review
Revises: add_sector_category
Create Date: 2026-02-26
"""

from alembic import op
import sqlalchemy as sa

revision: str = "add_ai_review"
down_revision: str = "add_sector_category"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("strategy_insights", sa.Column("ai_review", sa.Text(), nullable=True))
    op.add_column(
        "strategy_insights",
        sa.Column("ai_review_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column("strategy_insights", sa.Column("conclusion", sa.Text(), nullable=True))
    op.add_column(
        "strategy_insights",
        sa.Column("conclusion_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("strategy_insights", "conclusion_at")
    op.drop_column("strategy_insights", "conclusion")
    op.drop_column("strategy_insights", "ai_review_at")
    op.drop_column("strategy_insights", "ai_review")
