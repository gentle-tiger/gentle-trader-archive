"""add category column to api_logs

Revision ID: c3f8a1b2d4e5
Revises: aebc3c34ca24
Create Date: 2026-02-22 22:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c3f8a1b2d4e5'
down_revision: Union[str, None] = 'aebc3c34ca24'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'api_logs',
        sa.Column('category', sa.String(length=20), nullable=False, server_default='etc'),
    )


def downgrade() -> None:
    op.drop_column('api_logs', 'category')
