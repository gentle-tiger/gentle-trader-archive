"""add strategy_eval_logs table

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-02-23 14:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB


revision: str = 'b2c3d4e5f6a7'
down_revision: Union[str, None] = 'a1b2c3d4e5f6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'strategy_eval_logs',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('ticker', sa.String(length=20), nullable=False, server_default='000660'),
        sa.Column('mode', sa.String(length=10), nullable=False),
        sa.Column('strategy_name', sa.String(length=100), nullable=False),
        sa.Column('signal', sa.String(length=10), nullable=False),
        sa.Column('reason', sa.String(length=500), nullable=True),
        sa.Column('price', sa.Integer(), nullable=False),
        sa.Column('position_qty', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('pnl_pct', sa.Float(), nullable=True),
        sa.Column('available_cash', sa.Float(), nullable=True),
        sa.Column('volume_surge', sa.Boolean(), nullable=True, server_default='false'),
        sa.Column('mtf_summary', JSONB(), nullable=True),
        sa.Column('metadata_json', JSONB(), nullable=True),
        sa.Column('evaluated_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index('ix_sel_evaluated_at', 'strategy_eval_logs', ['evaluated_at'])
    op.create_index('ix_sel_mode_signal', 'strategy_eval_logs', ['mode', 'signal'])


def downgrade() -> None:
    op.drop_index('ix_sel_mode_signal', table_name='strategy_eval_logs')
    op.drop_index('ix_sel_evaluated_at', table_name='strategy_eval_logs')
    op.drop_table('strategy_eval_logs')
