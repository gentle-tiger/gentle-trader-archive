"""Populate existing strategies with default params based on strategy_type.

Revision ID: populate_strategy_params
Revises: seed_multi_strategies
Create Date: 2026-02-28
"""
import json

from alembic import op
import sqlalchemy as sa

revision: str = "populate_strategy_params"
down_revision: str = "seed_multi_strategies"
branch_labels = None
depends_on = None

DEFAULT_PARAMS = {
    "dca_scalping": {
        "take_profit_pct": 1.5,
        "dip_buy_pct": -0.7,
        "max_dca_count": 1,
        "hold_on_surge": True,
        "buy_qty": 1,
        "max_position": 1,
    },
    "mtf_cascade": {
        "take_profit_pct": 2.0,
        "max_add_buys": 0,
        "add_buy_drop_pct": -3.0,
        "aggressive_ratio": 0.3,
        "defensive_ratio": 0.15,
        "max_position": 1,
        "reference_ma": "ma20",
    },
    "conviction_scalper": {
        "ma60_touch_pct": 0.3,
        "rsi_low": 30.0,
        "rsi_high": 50.0,
        "day_take_profit_pct": 1.5,
        "swing_take_profit_pct": 5.0,
        "dead_cross_sell_pct": 50.0,
        "add_buy_level_1_pct": -7.0,
        "add_buy_level_2_pct": -15.0,
        "max_add_buys": 2,
        "gap_up_limit_pct": 2.0,
        "bb_width_min": 0.08,
        "conviction": "NEUTRAL",
        "buy_qty": 1,
        "max_position": 2,
    },
}


def upgrade() -> None:
    conn = op.get_bind()
    for strategy_type, defaults in DEFAULT_PARAMS.items():
        params_json = json.dumps(defaults)
        conn.execute(
            sa.text(
                "UPDATE strategies SET params = :params "
                "WHERE strategy_type = :stype AND (params IS NULL OR params = '{}' OR params = 'null')"
            ),
            {"params": params_json, "stype": strategy_type},
        )


def downgrade() -> None:
    conn = op.get_bind()
    for strategy_type in DEFAULT_PARAMS:
        conn.execute(
            sa.text(
                "UPDATE strategies SET params = '{}' WHERE strategy_type = :stype"
            ),
            {"stype": strategy_type},
        )
