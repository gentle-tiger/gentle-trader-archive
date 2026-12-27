from __future__ import annotations

import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.crud.settings import get_setting

logger = logging.getLogger(__name__)


class PositionManager:
    """Manages position sizing for additional buys and take-profit calculation."""

    def __init__(
        self,
        add_buy_ratios: list[float] | None = None,
        cash_reserve_pct: float = 30.0,
        take_profit_pct: float = 3.0,
        max_add_buys: int = 3,
    ):
        self.add_buy_ratios = add_buy_ratios if add_buy_ratios is not None else [20.0, 30.0, 50.0]
        self.cash_reserve_pct = cash_reserve_pct
        self.take_profit_pct = take_profit_pct
        self.max_add_buys = max_add_buys

    async def refresh_from_settings(self, db: AsyncSession) -> None:
        """Reload position sizing parameters from the settings table."""
        raw_ratios = await get_setting(db, "add_buy_ratios")
        if raw_ratios is not None:
            try:
                self.add_buy_ratios = [float(r.strip()) for r in raw_ratios.split(",")]
            except (ValueError, TypeError):
                logger.warning(
                    "Invalid add_buy_ratios setting: %s, keeping %s",
                    raw_ratios,
                    self.add_buy_ratios,
                )

        raw_reserve = await get_setting(db, "cash_reserve_pct")
        if raw_reserve is not None:
            try:
                self.cash_reserve_pct = float(raw_reserve)
            except (ValueError, TypeError):
                logger.warning(
                    "Invalid cash_reserve_pct setting: %s, keeping %.1f",
                    raw_reserve,
                    self.cash_reserve_pct,
                )

        raw_tp = await get_setting(db, "take_profit_pct")
        if raw_tp is not None:
            try:
                self.take_profit_pct = float(raw_tp)
            except (ValueError, TypeError):
                logger.warning(
                    "Invalid take_profit_pct setting: %s, keeping %.1f",
                    raw_tp,
                    self.take_profit_pct,
                )

        raw_max = await get_setting(db, "max_add_buys")
        if raw_max is not None:
            try:
                self.max_add_buys = int(raw_max)
            except (ValueError, TypeError):
                logger.warning(
                    "Invalid max_add_buys setting: %s, keeping %d",
                    raw_max,
                    self.max_add_buys,
                )

        logger.info(
            "PositionManager refreshed: ratios=%s, reserve=%.1f%%, tp=%.1f%%, max_adds=%d",
            self.add_buy_ratios,
            self.cash_reserve_pct,
            self.take_profit_pct,
            self.max_add_buys,
        )

    def initial_buy_amount(self, available_cash: float) -> float:
        """Calculate initial buy amount considering cash reserve."""
        investable = available_cash * (1 - self.cash_reserve_pct / 100)
        if not self.add_buy_ratios:
            return 0.0
        return investable * (self.add_buy_ratios[0] / 100)

    def additional_buy_amount(
        self, available_cash: float, add_buy_count: int
    ) -> float:
        """Calculate additional buy amount based on step."""
        if add_buy_count >= len(self.add_buy_ratios):
            return 0.0
        if add_buy_count >= self.max_add_buys:
            return 0.0
        investable = available_cash * (1 - self.cash_reserve_pct / 100)
        return investable * (self.add_buy_ratios[add_buy_count] / 100)

    def calculate_quantity(self, amount: float, price: float) -> int:
        """Calculate number of shares to buy given amount and price."""
        if price <= 0:
            return 0
        return int(amount // price)

    def calculate_avg_price(
        self,
        current_qty: int,
        current_avg: float,
        new_qty: int,
        new_price: float,
    ) -> float:
        """Calculate new average price after additional buy."""
        total_cost = (current_qty * current_avg) + (new_qty * new_price)
        total_qty = current_qty + new_qty
        return total_cost / total_qty if total_qty > 0 else 0.0

    def take_profit_price(self, avg_price: float, pct: float | None = None) -> float:
        """Calculate take-profit target price."""
        tp = pct if pct is not None else self.take_profit_pct
        return avg_price * (1 + tp / 100)
