"""Add multi-stock support: trading_enabled on stocks, stock_id FK on strategies/eval_logs/insights

Revision ID: add_multi_stock
Revises: add_priority
Create Date: 2026-02-26
"""

from alembic import op
import sqlalchemy as sa

revision: str = "add_multi_stock"
down_revision: str = "add_priority"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "stocks",
        sa.Column("trading_enabled", sa.Boolean(), nullable=False, server_default="true"),
    )

    op.add_column(
        "strategies",
        sa.Column("stock_id", sa.Integer(), sa.ForeignKey("stocks.id"), nullable=True),
    )

    op.add_column(
        "strategy_eval_logs",
        sa.Column("stock_id", sa.Integer(), sa.ForeignKey("stocks.id"), nullable=True),
    )

    op.add_column(
        "strategy_insights",
        sa.Column("stock_id", sa.Integer(), sa.ForeignKey("stocks.id"), nullable=True),
    )

    #    First ensure SK하이닉스 exists, then backfill
    op.execute("""
        UPDATE strategies SET stock_id = (
            SELECT id FROM stocks WHERE ticker = '000660' LIMIT 1
        ) WHERE stock_id IS NULL
    """)
    op.execute("""
        UPDATE strategy_eval_logs SET stock_id = (
            SELECT id FROM stocks WHERE ticker = '000660' LIMIT 1
        ) WHERE stock_id IS NULL
    """)
    op.execute("""
        UPDATE strategy_insights SET stock_id = (
            SELECT id FROM stocks WHERE ticker = '000660' LIMIT 1
        ) WHERE stock_id IS NULL
    """)

    op.execute("""
        INSERT INTO stocks (ticker, name, market, is_active, trading_enabled)
        VALUES ('005930', '삼성전자', 'KRX', true, false)
        ON CONFLICT (ticker) DO NOTHING
    """)

    op.create_index("ix_strategies_stock_id", "strategies", ["stock_id"])
    op.create_index("ix_eval_logs_stock_id", "strategy_eval_logs", ["stock_id"])
    op.create_index("ix_insights_stock_id", "strategy_insights", ["stock_id"])


def downgrade() -> None:
    op.drop_index("ix_insights_stock_id", "strategy_insights")
    op.drop_index("ix_eval_logs_stock_id", "strategy_eval_logs")
    op.drop_index("ix_strategies_stock_id", "strategies")
    op.drop_column("strategy_insights", "stock_id")
    op.drop_column("strategy_eval_logs", "stock_id")
    op.drop_column("strategies", "stock_id")
    op.drop_column("stocks", "trading_enabled")
