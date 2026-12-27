"""Strategy abstraction framework."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum


class StrategySignal(str, Enum):
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"


@dataclass
class StrategyContext:
    """Context the engine passes to each strategy for evaluation."""

    current_price: int
    position_qty: int
    avg_price: float
    add_buy_count: int
    available_cash: float
    total_eval: float
    tick_volume_surge: bool
    mtf_status: dict | None

    @property
    def pnl_pct(self) -> float:
        """Unrealised P&L percentage vs average cost."""
        if self.avg_price <= 0 or self.position_qty == 0:
            return 0.0
        return (self.current_price - self.avg_price) / self.avg_price * 100


@dataclass
class StrategyResult:
    """Result returned by a strategy evaluation."""

    signal: StrategySignal
    quantity: int
    price: int
    reason: str
    metadata: dict = field(default_factory=dict)


class BaseStrategy(ABC):
    """Abstract base class for all pluggable strategies."""

    @abstractmethod
    async def evaluate(self, ctx: StrategyContext) -> StrategyResult:
        """Evaluate the current market context and return a trading decision."""

    @abstractmethod
    def name(self) -> str:
        """Return the strategy's display name."""
