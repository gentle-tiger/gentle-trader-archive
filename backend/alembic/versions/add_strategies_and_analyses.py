"""add strategies and strategy_analyses tables

Revision ID: e5f6a7b8c9d0
Revises: d4e5f6a7b8c9
Create Date: 2026-02-22 23:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB


revision: str = 'e5f6a7b8c9d0'
down_revision: Union[str, None] = 'd4e5f6a7b8c9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'strategies',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('description', sa.Text(), nullable=False, server_default=''),
        sa.Column('mode', sa.String(length=10), nullable=False),
        sa.Column('status', sa.String(length=10), nullable=False, server_default='NEW'),
        sa.Column('strategy_type', sa.String(length=30), nullable=False),
        sa.Column('params', JSONB(), nullable=True),
        sa.Column('activated_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index('ix_strategies_mode_status', 'strategies', ['mode', 'status'])

    op.create_table(
        'strategy_analyses',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('strategy_id', sa.Integer(),
                  sa.ForeignKey('strategies.id', ondelete='CASCADE'), nullable=False),
        sa.Column('analysis_type', sa.String(length=30), nullable=False),
        sa.Column('timeframe', sa.String(length=10), nullable=False, server_default='ALL'),
        sa.Column('ticker', sa.String(length=20), nullable=False),
        sa.Column('data', JSONB(), nullable=True),
        sa.Column('summary', sa.Text(), nullable=True),
        sa.Column('status', sa.String(length=10), nullable=False, server_default='PENDING'),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index('ix_sa_strategy_id', 'strategy_analyses', ['strategy_id'])
    op.create_index('ix_sa_created_at', 'strategy_analyses', ['created_at'])


def downgrade() -> None:
    op.drop_index('ix_sa_created_at', table_name='strategy_analyses')
    op.drop_index('ix_sa_strategy_id', table_name='strategy_analyses')
    op.drop_table('strategy_analyses')
    op.drop_index('ix_strategies_mode_status', table_name='strategies')
    op.drop_table('strategies')
