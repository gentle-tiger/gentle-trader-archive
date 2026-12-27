"""add tf_breakdown_events table

Revision ID: d4e5f6a7b8c9
Revises: c3f8a1b2d4e5
Create Date: 2026-02-22 23:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB


revision: str = 'd4e5f6a7b8c9'
down_revision: Union[str, None] = 'c3f8a1b2d4e5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'tf_breakdown_events',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('ticker', sa.String(length=20), nullable=False),
        sa.Column('mode', sa.String(length=10), nullable=False),
        sa.Column('source', sa.String(length=10), nullable=False),
        sa.Column('trigger_tf', sa.String(length=10), nullable=False),
        sa.Column('event_type', sa.String(length=30), nullable=False),
        sa.Column('event_subtype', sa.String(length=30), nullable=True),
        sa.Column('price', sa.Float(), nullable=False),
        sa.Column('ma_short_val', sa.Float(), nullable=True),
        sa.Column('ma_long_val', sa.Float(), nullable=True),
        sa.Column('price_vs_ma_short_pct', sa.Float(), nullable=True),
        sa.Column('price_vs_ma_long_pct', sa.Float(), nullable=True),
        sa.Column('tf_status_json', JSONB(), nullable=True),
        sa.Column('bounce_tf', sa.String(length=10), nullable=True),
        sa.Column('break_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('hold_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('memo', sa.Text(), nullable=True),
        sa.Column('event_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index('ix_tfbe_mode_created', 'tf_breakdown_events', ['mode', 'created_at'])
    op.create_index('ix_tfbe_ticker_created', 'tf_breakdown_events', ['ticker', 'created_at'])


def downgrade() -> None:
    op.drop_index('ix_tfbe_ticker_created', table_name='tf_breakdown_events')
    op.drop_index('ix_tfbe_mode_created', table_name='tf_breakdown_events')
    op.drop_table('tf_breakdown_events')
