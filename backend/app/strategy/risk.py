from __future__ import annotations

import logging
from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.crud.daily_limits import can_buy, add_buy_amount
from app.db.crud.settings import get_setting

logger = logging.getLogger(__name__)


class RiskManager:
    """Safety checks: daily limit, cash reserve, duplicate order prevention."""

    def __init__(
        self,
        daily_buy_limit: float = 500_000,
        cash_reserve_pct: float = 30.0,
    ):
        self.daily_buy_limit = daily_buy_limit
        self.cash_reserve_pct = cash_reserve_pct
        self._recent_order_keys: set[str] = set()

    async def refresh_from_settings(self, db: AsyncSession) -> None:
        """Reload risk parameters from the settings table."""
        raw_limit = await get_setting(db, "daily_buy_limit")
        if raw_limit is not None:
            try:
                self.daily_buy_limit = float(raw_limit)
            except (ValueError, TypeError):
                logger.warning(
                    "Invalid daily_buy_limit setting: %s, keeping %.0f",
                    raw_limit,
                    self.daily_buy_limit,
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

        logger.info(
            "RiskManager refreshed: daily_buy_limit=%.0f, cash_reserve_pct=%.1f%%",
            self.daily_buy_limit,
            self.cash_reserve_pct,
        )

    async def check_daily_limit(
        self, db: AsyncSession, mode: str, amount: float
    ) -> bool:
        """Check if buy amount is within daily limit."""
        today = date.today()
        ok = await can_buy(db, mode, today, amount)
        if not ok:
            logger.warning("Daily buy limit exceeded: amount=%.0f", amount)
        return ok

    async def record_buy(
        self, db: AsyncSession, mode: str, amount: float
    ) -> None:
        """Record a buy transaction against daily limit."""
        today = date.today()
        await add_buy_amount(db, mode, today, amount, self.daily_buy_limit)

    def check_cash_reserve(
        self, available_cash: float, total_assets: float
    ) -> bool:
        """Ensure cash reserve percentage is maintained."""
        if total_assets <= 0:
            return True
        cash_ratio = available_cash / total_assets * 100
        ok = cash_ratio >= self.cash_reserve_pct
        if not ok:
            logger.warning(
                "Cash reserve too low: %.1f%% (min %.1f%%)",
                cash_ratio,
                self.cash_reserve_pct,
            )
        return ok

    def compute_dynamic_daily_limit(
        self, prev_close: float, total_assets: float, max_total_position: int = 2,
    ) -> float:
        """Compute dynamic daily buy limit: min(prev_close * max_pos * 1.1, total_assets * 0.95)."""
        formula_limit = prev_close * max_total_position * 1.1
        asset_cap = total_assets * 0.95
        limit = min(formula_limit, asset_cap)
        logger.info(
            "Dynamic daily_buy_limit: %.0f (formula=%.0f, asset_cap=%.0f, prev_close=%.0f, max_pos=%d)",
            limit, formula_limit, asset_cap, prev_close, max_total_position,
        )
        return limit

    def check_duplicate_order(self, idempotency_key: str) -> bool:
        """Prevent duplicate orders using in-memory key set."""
        if idempotency_key in self._recent_order_keys:
            logger.warning("Duplicate order blocked: %s", idempotency_key)
            return False
        self._recent_order_keys.add(idempotency_key)
        if len(self._recent_order_keys) > 10000:
            self._recent_order_keys.clear()
        return True
