"""add strategy_insights table

Revision ID: a1b2c3d4e5f6
Revises: f6a7b8c9d0e1
Create Date: 2026-02-23 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB


revision: str = 'a1b2c3d4e5f6'
down_revision: Union[str, None] = 'f6a7b8c9d0e1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'strategy_insights',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('ticker', sa.String(length=20), nullable=False, server_default='000660'),
        sa.Column('mode', sa.String(length=10), nullable=False),
        sa.Column('trade_date', sa.Date(), nullable=False),
        sa.Column('insight_type', sa.String(length=20), nullable=False),
        sa.Column('title', sa.String(length=200), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('day_summary', JSONB(), nullable=True),
        sa.Column('actual_trades', JSONB(), nullable=True),
        sa.Column('ideal_scenario', JSONB(), nullable=True),
        sa.Column('gap_amount', sa.Float(), nullable=True),
        sa.Column('hypothesis', sa.Text(), nullable=True),
        sa.Column('expected_outcome', JSONB(), nullable=True),
        sa.Column('validation_status', sa.String(length=15), nullable=False, server_default='PENDING'),
        sa.Column('validation_result', JSONB(), nullable=True),
        sa.Column('validated_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('validate_after', sa.Date(), nullable=True),
        sa.Column('confidence', sa.Integer(), nullable=False, server_default='50'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index('ix_si_trade_date', 'strategy_insights', ['trade_date'])
    op.create_index('ix_si_mode_type', 'strategy_insights', ['mode', 'insight_type'])
    op.create_index('ix_si_validation', 'strategy_insights', ['validation_status', 'validate_after'])


def downgrade() -> None:
    op.drop_index('ix_si_validation', table_name='strategy_insights')
    op.drop_index('ix_si_mode_type', table_name='strategy_insights')
    op.drop_index('ix_si_trade_date', table_name='strategy_insights')
    op.drop_table('strategy_insights')
