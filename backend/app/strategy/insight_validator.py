"""Insight Validator: verifies past hypotheses against subsequent data."""
from __future__ import annotations

import logging
from datetime import date, datetime, timezone

from app.db.base import async_session_factory
from app.db.crud.strategy_insights import update_insight
from app.kis.base_client import KISBaseClient
from app.kis.rest.auth import KISAuth
from app.kis.rest.market import KISMarket

logger = logging.getLogger(__name__)

_PROMOTABLE = {"PENDING"}


class InsightValidator:
    """Validate pending insights using subsequent market data."""

    def __init__(self, ticker: str):
        self._ticker = ticker

    async def promote_to_observing(self, mode: str) -> int:
        """Promote PENDING insights to OBSERVING when trading day starts."""
        from sqlalchemy import select
        from app.db.models.strategy_insight import StrategyInsight

        today = date.today()
        count = 0
        async with async_session_factory() as db:
            stmt = (
                select(StrategyInsight)
                .where(StrategyInsight.validation_status == "PENDING")
                .where(StrategyInsight.mode == mode)
                .where(StrategyInsight.ticker == self._ticker)
            )
            result = await db.execute(stmt)
            insights = list(result.scalars().all())

            for ins in insights:
                if ins.validate_after and ins.validate_after > today:
                    ins.validation_status = "OBSERVING"
                    count += 1
                elif not ins.validate_after:
                    ins.validation_status = "OBSERVING"
                    count += 1

            if count > 0:
                await db.commit()
                logger.info("Promoted %d insights to OBSERVING", count)

        return count

    async def validate_pending_insights(self, mode: str) -> int:
        """Validate insights that are due (PENDING or OBSERVING with validate_after <= today)."""
        from sqlalchemy import select, or_
        from app.db.models.strategy_insight import StrategyInsight

        today = date.today()

        async with async_session_factory() as db:
            stmt = (
                select(StrategyInsight)
                .where(StrategyInsight.mode == mode)
                .where(StrategyInsight.ticker == self._ticker)
                .where(
                    or_(
                        StrategyInsight.validation_status == "PENDING",
                        StrategyInsight.validation_status == "OBSERVING",
                    )
                )
                .where(StrategyInsight.validate_after <= today)
            )
            result = await db.execute(stmt)
            pending = list(result.scalars().all())

        if not pending:
            return 0

        recent_candles = await self._fetch_recent_candles()
        if not recent_candles:
            logger.warning("No recent candle data for validation")
            return 0

        validated_count = 0
        async with async_session_factory() as db:
            for insight in pending:
                try:
                    result = self._validate_single(insight, recent_candles)
                    await update_insight(
                        db, insight.id,
                        validation_status=result["status"],
                        validation_result=result["details"],
                        validated_at=datetime.now(timezone.utc),
                    )
                    validated_count += 1
                except Exception:
                    logger.exception("Failed to validate insight %d", insight.id)
            await db.commit()

        return validated_count

    async def _fetch_recent_candles(self) -> list[dict]:
        """Fetch recent daily candles."""
        try:
            client = KISBaseClient()
            auth = KISAuth(client)
            await auth.get_access_token()
            market = KISMarket(client)
            return await market.get_daily_candles(self._ticker, period="D")
        except Exception:
            logger.exception("Failed to fetch candles for validation")
            return []

    def _validate_single(self, insight, candles: list[dict]) -> dict:
        """Validate a single insight against subsequent candle data."""
        insight_type = insight.insight_type
        trade_date = insight.trade_date

        subsequent = [
            c for c in candles
            if c.get("open_time", "")[:10] > str(trade_date)
        ]
        if not subsequent:
            return {"status": "OBSERVING", "details": {"reason": "데이터 수집 중"}}

        if insight_type == "MISSED_BUY":
            return self._validate_missed_buy(insight, subsequent)
        elif insight_type == "EARLY_EXIT":
            return self._validate_early_exit(insight, subsequent)
        elif insight_type == "LATE_ENTRY":
            return self._validate_late_entry(insight, subsequent)
        elif insight_type == "GOOD_CALL":
            return {"status": "VALIDATED", "details": {"reason": "Good calls auto-validated"}}
        elif insight_type == "PARAM_TUNE":
            return self._validate_param_tune(insight, subsequent)
        else:
            return {"status": "OBSERVING", "details": {"reason": f"Unknown type: {insight_type}"}}

    def _validate_missed_buy(self, insight, subsequent: list[dict]) -> dict:
        """Check if the missed buy price would have resulted in profit."""
        ideal = insight.ideal_scenario or {}
        entry_price = ideal.get("entry_price", 0)
        if entry_price <= 0:
            return {"status": "OBSERVING", "details": {"reason": "이상 시나리오 진입가 없음"}}

        highs = [c["high"] for c in subsequent[:5]]
        max_high = max(highs) if highs else 0
        gain_pct = (max_high - entry_price) / entry_price * 100 if entry_price > 0 else 0

        if gain_pct > 1.0:
            return {
                "status": "VALIDATED",
                "details": {
                    "reason": f"매수 시점 이후 5일 내 고가 {max_high:,}원 (+{gain_pct:.1f}%)",
                    "max_price_after": max_high,
                    "gain_pct": round(gain_pct, 2),
                },
            }
        elif gain_pct > 0:
            return {
                "status": "INVALIDATED",
                "details": {
                    "reason": f"소폭 상승 (+{gain_pct:.1f}%), 의미 있는 이익은 아님",
                    "max_price_after": max_high,
                    "gain_pct": round(gain_pct, 2),
                },
            }
        else:
            return {
                "status": "INVALIDATED",
                "details": {
                    "reason": f"매수 시점 이후 하락 ({gain_pct:.1f}%)",
                    "max_price_after": max_high,
                    "gain_pct": round(gain_pct, 2),
                },
            }

    def _validate_early_exit(self, insight, subsequent: list[dict]) -> dict:
        """Check if holding longer would have been profitable."""
        ideal = insight.ideal_scenario or {}
        sell_price = ideal.get("entry_price", 0)
        if sell_price <= 0:
            return {"status": "OBSERVING", "details": {"reason": "매도 가격 없음"}}

        highs = [c["high"] for c in subsequent[:3]]
        max_high = max(highs) if highs else 0
        continued_gain = (max_high - sell_price) / sell_price * 100 if sell_price > 0 else 0

        if continued_gain > 1.0:
            return {
                "status": "VALIDATED",
                "details": {
                    "reason": f"매도 후 3일 내 {max_high:,}원까지 상승 (+{continued_gain:.1f}%)",
                    "max_price_after": max_high,
                    "continued_gain_pct": round(continued_gain, 2),
                },
            }
        else:
            return {
                "status": "INVALIDATED",
                "details": {
                    "reason": f"매도 후 추가 상승 미미 (+{continued_gain:.1f}%), 적시 매도였음",
                    "max_price_after": max_high,
                    "continued_gain_pct": round(continued_gain, 2),
                },
            }

    def _validate_late_entry(self, insight, subsequent: list[dict]) -> dict:
        """Check if similar late entry patterns recurred."""
        wide_range_days = 0
        for c in subsequent[:5]:
            if c["high"] > 0:
                day_range = (c["high"] - c["low"]) / c["low"] * 100
                if day_range > 1.5:
                    wide_range_days += 1

        if wide_range_days >= 2:
            return {
                "status": "VALIDATED",
                "details": {
                    "reason": f"후속 5일 중 {wide_range_days}일 넓은 범위, 빠른 진입 유효",
                    "wide_range_days": wide_range_days,
                },
            }
        else:
            return {
                "status": "INVALIDATED",
                "details": {
                    "reason": "후속 5일 좁은 범위, 진입 타이밍 영향 미미",
                    "wide_range_days": wide_range_days,
                },
            }

    def _validate_param_tune(self, insight, subsequent: list[dict]) -> dict:
        """Validate parameter tuning suggestion."""
        expected = insight.expected_outcome or {}
        param_name = expected.get("param_name", "")
        new_value = expected.get("new_value")

        if param_name == "take_profit_pct" and new_value is not None:
            closes = [c["close"] for c in subsequent[:5]]
            if not closes:
                return {"status": "OBSERVING", "details": {"reason": "후속 데이터 없음"}}

            base_price = closes[0]
            tp_price = base_price * (1 + float(new_value) / 100)
            hits = sum(1 for c in subsequent[:5] if c["high"] >= tp_price)

            if hits > 0:
                return {
                    "status": "VALIDATED",
                    "details": {
                        "reason": f"제안 TP {new_value}% 도달 {hits}회 (5일간)",
                        "tp_hits": hits,
                    },
                }
            else:
                return {
                    "status": "INVALIDATED",
                    "details": {
                        "reason": f"제안 TP {new_value}% 미도달 (5일간)",
                        "tp_hits": 0,
                    },
                }

        return {"status": "OBSERVING", "details": {"reason": f"자동검증 미지원 파라미터: {param_name}"}}
