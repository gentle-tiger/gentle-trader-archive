"""Strategy registry: maps strategy_type strings to classes."""
from __future__ import annotations

from app.strategy.base_strategy import BaseStrategy
from app.strategy.mtf_cascade import MtfCascadeStrategy
from app.strategy.dca_scalping import DcaScalpingStrategy
from app.strategy.conviction_scalper import ConvictionScalperStrategy
from app.strategy.param_models import validate_strategy_params

STRATEGY_MAP: dict[str, type[BaseStrategy]] = {
    "mtf_cascade": MtfCascadeStrategy,
    "dca_scalping": DcaScalpingStrategy,
    "conviction_scalper": ConvictionScalperStrategy,
}


def create_strategy(strategy_type: str, params: dict | None = None) -> BaseStrategy:
    """Instantiate a strategy by type name and optional params dict."""
    cls = STRATEGY_MAP.get(strategy_type)
    if cls is None:
        raise ValueError(
            f"Unknown strategy_type '{strategy_type}'. "
            f"Available: {list(STRATEGY_MAP.keys())}"
        )
    validated = validate_strategy_params(strategy_type, params or {})
    return cls(**validated)
