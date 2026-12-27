"""Add allocation_pct to stocks for per-stock budget allocation

Revision ID: add_allocation_pct
Revises: add_multi_stock
Create Date: 2026-02-27
"""

from alembic import op
import sqlalchemy as sa

revision: str = "add_allocation_pct"
down_revision: str = "add_multi_stock"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "stocks",
        sa.Column("allocation_pct", sa.Float(), nullable=False, server_default="0"),
    )
    op.execute("UPDATE stocks SET allocation_pct = 50 WHERE ticker = '005930'")
    op.execute("UPDATE stocks SET allocation_pct = 50 WHERE ticker = '170920'")


def downgrade() -> None:
    op.drop_column("stocks", "allocation_pct")
