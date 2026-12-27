"""Seed MTF Cascade + DCA Scalping strategies for Samsung Electronics and LTC

Revision ID: seed_multi_strategies
Revises: add_allocation_pct
Create Date: 2026-02-27
"""

from alembic import op

revision: str = "seed_multi_strategies"
down_revision: str = "add_allocation_pct"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        UPDATE strategies
        SET status = 'PAUSED',
            stock_id = (SELECT id FROM stocks WHERE ticker = '000660' LIMIT 1),
            updated_at = NOW()
        WHERE id IN (3, 4)
    """)

    op.execute("""
        INSERT INTO strategies (name, description, mode, status, strategy_type, params, priority, stock_id, activated_at, created_at, updated_at)
        VALUES (
            'MTF Cascade (삼성전자)',
            '삼성전자 다중 타임프레임 캐스케이드 전략',
            'REAL',
            'ACTIVE',
            'mtf_cascade',
            '{}',
            5,
            (SELECT id FROM stocks WHERE ticker = '005930' LIMIT 1),
            NOW(), NOW(), NOW()
        )
    """)

    op.execute("""
        INSERT INTO strategies (name, description, mode, status, strategy_type, params, priority, stock_id, activated_at, created_at, updated_at)
        VALUES (
            'DCA Scalping (삼성전자)',
            '삼성전자 분할매수 스캘핑 전략',
            'REAL',
            'ACTIVE',
            'dca_scalping',
            '{}',
            10,
            (SELECT id FROM stocks WHERE ticker = '005930' LIMIT 1),
            NOW(), NOW(), NOW()
        )
    """)

    op.execute("""
        INSERT INTO strategies (name, description, mode, status, strategy_type, params, priority, stock_id, activated_at, created_at, updated_at)
        VALUES (
            'MTF Cascade (엘티씨)',
            '엘티씨 다중 타임프레임 캐스케이드 전략',
            'REAL',
            'ACTIVE',
            'mtf_cascade',
            '{}',
            5,
            (SELECT id FROM stocks WHERE ticker = '170920' LIMIT 1),
            NOW(), NOW(), NOW()
        )
    """)

    op.execute("""
        INSERT INTO strategies (name, description, mode, status, strategy_type, params, priority, stock_id, activated_at, created_at, updated_at)
        VALUES (
            'DCA Scalping (엘티씨)',
            '엘티씨 분할매수 스캘핑 전략',
            'REAL',
            'ACTIVE',
            'dca_scalping',
            '{}',
            10,
            (SELECT id FROM stocks WHERE ticker = '170920' LIMIT 1),
            NOW(), NOW(), NOW()
        )
    """)


def downgrade() -> None:
    op.execute("""
        DELETE FROM strategies
        WHERE name IN (
            'MTF Cascade (삼성전자)',
            'DCA Scalping (삼성전자)',
            'MTF Cascade (엘티씨)',
            'DCA Scalping (엘티씨)'
        )
    """)

    op.execute("""
        UPDATE strategies
        SET status = 'ACTIVE',
            updated_at = NOW()
        WHERE id IN (3, 4)
    """)
