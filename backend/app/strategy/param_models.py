"""Pydantic models for strategy parameters with validation."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class DcaScalpingParams(BaseModel):
    take_profit_pct: float = Field(1.5, ge=0.1, le=20.0)
    dip_buy_pct: float = Field(-0.7, le=0, ge=-10.0)
    max_dca_count: int = Field(1, ge=0, le=10)
    hold_on_surge: bool = Field(True)
    buy_qty: int = Field(1, ge=1, le=100)
    max_position: int = Field(1, ge=1, le=100)


class MtfCascadeParams(BaseModel):
    take_profit_pct: float = Field(2.0, ge=0.1, le=30.0)
    max_add_buys: int = Field(0, ge=0, le=10)
    add_buy_drop_pct: float = Field(-3.0, le=0, ge=-30.0)
    aggressive_ratio: float = Field(0.3, ge=0.01, le=1.0)
    defensive_ratio: float = Field(0.15, ge=0.01, le=1.0)
    max_position: int = Field(1, ge=1, le=100)
    reference_ma: Literal["ma20", "ma60"] = Field("ma20")


class ConvictionScalperParams(BaseModel):
    ma60_touch_pct: float = Field(0.3, ge=0.0, le=5.0)
    rsi_low: float = Field(30.0, ge=0.0, le=100.0)
    rsi_high: float = Field(50.0, ge=0.0, le=100.0)
    day_take_profit_pct: float = Field(1.5, ge=0.1, le=30.0)
    swing_take_profit_pct: float = Field(5.0, ge=0.1, le=50.0)
    dead_cross_sell_pct: float = Field(50.0, ge=0.0, le=100.0)
    add_buy_level_1_pct: float = Field(-7.0, le=0, ge=-50.0)
    add_buy_level_2_pct: float = Field(-15.0, le=0, ge=-50.0)
    max_add_buys: int = Field(2, ge=0, le=10)
    gap_up_limit_pct: float = Field(2.0, ge=0.0, le=20.0)
    bb_width_min: float = Field(0.08, ge=0.0, le=1.0)
    conviction: Literal["BULLISH", "NEUTRAL", "BEARISH"] = Field("NEUTRAL")
    buy_qty: int = Field(1, ge=1, le=100)
    max_position: int = Field(2, ge=1, le=100)


PARAM_MODELS: dict[str, type[BaseModel]] = {
    "dca_scalping": DcaScalpingParams,
    "mtf_cascade": MtfCascadeParams,
    "conviction_scalper": ConvictionScalperParams,
}


def validate_strategy_params(strategy_type: str, params: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalize params for a given strategy_type."""
    model_cls = PARAM_MODELS.get(strategy_type)
    if model_cls is None:
        raise ValueError(f"Unknown strategy_type '{strategy_type}'")
    validated = model_cls(**params)
    return validated.model_dump()


def get_default_params(strategy_type: str) -> dict[str, Any]:
    """Get default params for a strategy_type."""
    model_cls = PARAM_MODELS.get(strategy_type)
    if model_cls is None:
        raise ValueError(f"Unknown strategy_type '{strategy_type}'")
    return model_cls().model_dump()
