"""Insight Generator: analyzes daily trading data to produce strategy insights."""
from __future__ import annotations

import logging
from datetime import date, timedelta
from typing import Any

from app.db.base import async_session_factory
from app.db.crud import trades as trade_crud
from app.kis.base_client import KISBaseClient
from app.kis.rest.auth import KISAuth
from app.kis.rest.market import KISMarket

logger = logging.getLogger(__name__)

DEFAULT_TAKE_PROFIT_PCT = 2.5
DEFAULT_DIP_BUY_PCT = -1.5


class InsightGenerator:
    """Analyze a single trading day and produce insight dicts."""

    def __init__(self, ticker: str):
        self._ticker = ticker

    async def generate_daily_insights(
        self, trade_date: date, mode: str
    ) -> list[dict[str, Any]]:
        """Main entry: fetch data, run all detectors, return insight dicts."""
        candles = await self._fetch_minute_candles(trade_date)
        if not candles:
            logger.warning("No minute candle data for %s", trade_date)
            return []

        day_summary = self._build_day_summary(candles)

        actual_trades = await self._fetch_actual_trades(trade_date, mode)

        insights: list[dict[str, Any]] = []
        insights.extend(self._detect_missed_buys(candles, actual_trades, day_summary, trade_date, mode))
        insights.extend(self._detect_early_exits(candles, actual_trades, day_summary, trade_date, mode))
        insights.extend(self._detect_late_entries(candles, actual_trades, day_summary, trade_date, mode))
        insights.extend(self._detect_good_calls(candles, actual_trades, day_summary, trade_date, mode))
        insights.extend(self._suggest_param_tunes(candles, actual_trades, day_summary, trade_date, mode))

        return insights


    async def _fetch_minute_candles(self, trade_date: date) -> list[dict]:
        """Fetch 1-minute candles with multi-source fallback."""
        candles = await self._fetch_candles_from_kis(trade_date)
        if candles and len(candles) >= 10:
            return candles

        candles = await self._fetch_candles_from_db(trade_date)
        if candles and len(candles) >= 10:
            return candles

        candles = await self._reconstruct_candles_from_tf_events(trade_date)
        if candles:
            logger.info(
                "Using TF event reconstructed candles (%d) for %s",
                len(candles), trade_date,
            )
        return candles

    async def _fetch_candles_from_kis(self, trade_date: date) -> list[dict]:
        """Fetch 1-minute candles from KIS API."""
        try:
            client = KISBaseClient()
            auth = KISAuth(client)
            await auth.get_access_token()
            market = KISMarket(client)
            candles = await market.get_minute_candles(self._ticker, time_unit="1")
            filtered = []
            for c in candles:
                open_time = c.get("open_time", "")
                if open_time and open_time[:10] == str(trade_date):
                    filtered.append(c)
            return filtered if filtered else candles
        except Exception:
            logger.debug("KIS API minute candles unavailable", exc_info=True)
            return []

    async def _fetch_candles_from_db(self, trade_date: date) -> list[dict]:
        """Fetch stored 1m candles from DB."""
        try:
            from app.db.crud.candles import get_candles
            from app.db.crud.stocks import get_stock_by_ticker
            from datetime import datetime, time as dtime

            async with async_session_factory() as db:
                stock = await get_stock_by_ticker(db, self._ticker)
                if not stock:
                    return []
                start = datetime.combine(trade_date, dtime(9, 0))
                end = datetime.combine(trade_date, dtime(15, 30))
                rows = await get_candles(
                    db, stock.id, "1m", start=start, end=end, limit=500
                )

            if not rows:
                return []

            candles = []
            for r in sorted(rows, key=lambda x: x.open_time):
                candles.append({
                    "open_time": r.open_time.isoformat(),
                    "open": r.open,
                    "high": r.high,
                    "low": r.low,
                    "close": r.close,
                    "volume": r.volume,
                })
            return candles
        except Exception:
            logger.debug("DB candle fetch failed", exc_info=True)
            return []

    async def _reconstruct_candles_from_tf_events(
        self, trade_date: date
    ) -> list[dict]:
        """Reconstruct pseudo-candles from TF breakdown events."""
        try:
            from app.db.crud.tf_breakdown_events import get_tf_events_for_date
            from app.config import get_settings

            mode = get_settings().trading_mode.value
            async with async_session_factory() as db:
                events = await get_tf_events_for_date(
                    db, trade_date, mode=mode, ticker=self._ticker
                )
                if not events:
                    events = await get_tf_events_for_date(
                        db, trade_date, ticker=self._ticker
                    )

            if not events:
                return []

            prices_by_minute: dict[str, list[float]] = {}
            for ev in events:
                if ev.event_at is None or ev.price <= 0:
                    continue
                minute_key = ev.event_at.strftime("%H:%M")
                prices_by_minute.setdefault(minute_key, []).append(ev.price)

            candles = []
            for minute_key in sorted(prices_by_minute.keys()):
                ps = prices_by_minute[minute_key]
                candles.append({
                    "open_time": f"{trade_date} {minute_key}:00",
                    "open": ps[0],
                    "high": max(ps),
                    "low": min(ps),
                    "close": ps[-1],
                    "volume": 0,
                })

            return candles
        except Exception:
            logger.debug("TF event candle reconstruction failed", exc_info=True)
            return []

    async def _fetch_actual_trades(self, trade_date: date, mode: str) -> list[dict]:
        """Fetch executed trades for the given date."""
        try:
            async with async_session_factory() as db:
                trades = await trade_crud.get_trades(db, mode=mode, limit=200)
            result = []
            for t in trades:
                exec_date = t.executed_at.date() if t.executed_at else None
                if exec_date == trade_date:
                    result.append({
                        "type": t.trade_type,
                        "price": float(t.price),
                        "qty": t.quantity,
                        "time": t.executed_at.isoformat() if t.executed_at else None,
                        "pnl": float(t.realized_pnl) if t.realized_pnl else 0.0,
                        "strategy": t.strategy_name or "",
                        "reason": t.reason or "",
                    })
            return result
        except Exception:
            logger.exception("Failed to fetch trades for insight generation")
            return []


    @staticmethod
    def _build_day_summary(candles: list[dict]) -> dict:
        if not candles:
            return {}
        closes = [c["close"] for c in candles]
        highs = [c["high"] for c in candles]
        lows = [c["low"] for c in candles]
        volumes = [c.get("volume", 0) for c in candles]
        day_open = candles[0]["open"]
        day_close = closes[-1]
        day_high = max(highs)
        day_low = min(lows)
        total_volume = sum(volumes)
        range_pct = round((day_high - day_low) / day_low * 100, 2) if day_low > 0 else 0
        return {
            "open": day_open,
            "high": day_high,
            "low": day_low,
            "close": day_close,
            "volume": total_volume,
            "range_pct": range_pct,
        }

    @staticmethod
    def _compute_ma(closes: list[float], period: int) -> list[float | None]:
        """Simple moving average with None padding."""
        result: list[float | None] = [None] * len(closes)
        for i in range(period - 1, len(closes)):
            result[i] = sum(closes[i - period + 1: i + 1]) / period
        return result


    def _detect_missed_buys(
        self, candles: list[dict], actual_trades: list[dict],
        day_summary: dict, trade_date: date, mode: str,
    ) -> list[dict]:
        """Detect MA5 dips that recovered without a buy."""
        if len(candles) < 10:
            return []

        closes = [c["close"] for c in candles]
        ma5 = self._compute_ma(closes, 5)

        buy_times = {t["time"] for t in actual_trades if t["type"] == "BUY"}
        had_buy = len(buy_times) > 0

        insights = []
        i = 5
        while i < len(candles) - 5:
            price = closes[i]
            ma_val = ma5[i]
            if ma_val is None:
                i += 1
                continue

            dip_pct = (price - ma_val) / ma_val * 100
            if dip_pct < DEFAULT_DIP_BUY_PCT:
                recovery_price = max(closes[i + 1: min(i + 30, len(closes))])
                recovery_pct = (recovery_price - price) / price * 100

                if recovery_pct > 1.0 and not had_buy:
                    gap = round((recovery_price - price) * 1, 0)
                    insights.append({
                        "ticker": self._ticker,
                        "mode": mode,
                        "trade_date": trade_date,
                        "insight_type": "MISSED_BUY",
                        "title": f"MA5 이탈 후 +{recovery_pct:.1f}% 반등, 매수 없음",
                        "description": (
                            f"{candles[i].get('open_time', '')} MA5 이탈 "
                            f"(가격 {price:,}, MA5 {ma_val:,.0f}, 이탈 {dip_pct:.1f}%) → "
                            f"이후 {recovery_price:,}까지 반등 (+{recovery_pct:.1f}%)"
                        ),
                        "day_summary": day_summary,
                        "actual_trades": actual_trades,
                        "ideal_scenario": {
                            "entry_price": price,
                            "exit_price": recovery_price,
                            "qty": 1,
                            "pnl": gap,
                            "reasoning": "MA5 이탈 시점에 매수했으면 반등 이익",
                        },
                        "gap_amount": gap,
                        "hypothesis": f"dip_buy_pct를 {dip_pct:.1f}%로 낮추면 이 시점에 매수 가능했을 것",
                        "expected_outcome": {
                            "param_name": "dip_buy_pct",
                            "old_value": DEFAULT_DIP_BUY_PCT,
                            "new_value": round(dip_pct, 1),
                            "expected_pnl_diff": gap,
                        },
                        "validate_after": trade_date + timedelta(days=7),
                        "confidence": min(85, int(40 + recovery_pct * 10)),
                    })
                    i += 30
                    continue
            i += 1

        return insights

    def _detect_early_exits(
        self, candles: list[dict], actual_trades: list[dict],
        day_summary: dict, trade_date: date, mode: str,
    ) -> list[dict]:
        """Detect sells that were followed by continued price increase."""
        sells = [t for t in actual_trades if t["type"] == "SELL"]
        if not sells:
            return []

        day_close = day_summary.get("close", 0)
        day_high = day_summary.get("high", 0)

        insights = []
        for sell in sells:
            sell_price = sell["price"]
            if sell_price <= 0:
                continue

            continued_gain_pct = (day_high - sell_price) / sell_price * 100
            close_gain_pct = (day_close - sell_price) / sell_price * 100

            if continued_gain_pct > 1.0:
                gap = round((day_high - sell_price) * sell.get("qty", 1), 0)
                insights.append({
                    "ticker": self._ticker,
                    "mode": mode,
                    "trade_date": trade_date,
                    "insight_type": "EARLY_EXIT",
                    "title": f"+{sell['pnl']/sell_price*100 if sell_price else 0:.1f}% 익절 후 고가 {day_high:,}까지 상승",
                    "description": (
                        f"매도가 {sell_price:,}원 이후 당일 고가 {day_high:,}원 "
                        f"(+{continued_gain_pct:.1f}%), "
                        f"종가 {day_close:,}원 (+{close_gain_pct:.1f}%)"
                    ),
                    "day_summary": day_summary,
                    "actual_trades": actual_trades,
                    "ideal_scenario": {
                        "entry_price": sell_price,
                        "exit_price": day_high,
                        "qty": sell.get("qty", 1),
                        "pnl": gap,
                        "reasoning": "홀드했으면 추가 이익 가능",
                    },
                    "gap_amount": gap,
                    "hypothesis": f"take_profit을 {DEFAULT_TAKE_PROFIT_PCT + continued_gain_pct/2:.1f}%로 올리면 추가 이익 확보 가능",
                    "expected_outcome": {
                        "param_name": "take_profit_pct",
                        "old_value": DEFAULT_TAKE_PROFIT_PCT,
                        "new_value": round(DEFAULT_TAKE_PROFIT_PCT + continued_gain_pct / 2, 1),
                        "expected_pnl_diff": gap,
                    },
                    "validate_after": trade_date + timedelta(days=7),
                    "confidence": min(80, int(35 + continued_gain_pct * 8)),
                })

        return insights

    def _detect_late_entries(
        self, candles: list[dict], actual_trades: list[dict],
        day_summary: dict, trade_date: date, mode: str,
    ) -> list[dict]:
        """Detect cases where confirmation delay caused missed entry timing."""
        buys = [t for t in actual_trades if t["type"] == "BUY"]
        if not buys or len(candles) < 10:
            return []

        insights = []
        day_low = day_summary.get("low", float("inf"))

        for buy in buys:
            buy_price = buy["price"]
            if buy_price <= 0:
                continue

            price_diff_from_low = (buy_price - day_low) / day_low * 100
            if price_diff_from_low > 0.5:
                gap = round((buy_price - day_low) * buy.get("qty", 1), 0)
                insights.append({
                    "ticker": self._ticker,
                    "mode": mode,
                    "trade_date": trade_date,
                    "insight_type": "LATE_ENTRY",
                    "title": f"당일 저가 대비 +{price_diff_from_low:.1f}% 높은 가격에 진입",
                    "description": (
                        f"매수가 {buy_price:,}원, 당일 저가 {day_low:,}원 "
                        f"(차이 {price_diff_from_low:.1f}%). "
                        f"더 빠른 확인 주기로 진입 타이밍 개선 가능"
                    ),
                    "day_summary": day_summary,
                    "actual_trades": actual_trades,
                    "ideal_scenario": {
                        "entry_price": day_low,
                        "exit_price": buy_price,
                        "qty": buy.get("qty", 1),
                        "pnl": gap,
                        "reasoning": "저가 시점 진입 가능했으면 더 낮은 평균가",
                    },
                    "gap_amount": gap,
                    "hypothesis": "평가 주기를 10초 → 5초로 줄이면 진입 타이밍 개선 가능",
                    "expected_outcome": {
                        "param_name": "eval_interval_sec",
                        "old_value": 10,
                        "new_value": 5,
                        "expected_pnl_diff": gap,
                    },
                    "validate_after": trade_date + timedelta(days=7),
                    "confidence": min(60, int(25 + price_diff_from_low * 10)),
                })

        return insights

    def _detect_good_calls(
        self, candles: list[dict], actual_trades: list[dict],
        day_summary: dict, trade_date: date, mode: str,
    ) -> list[dict]:
        """Detect profitable decisions: good hold, timely exit, etc."""
        insights = []

        total_pnl = sum(t.get("pnl", 0) for t in actual_trades)
        if total_pnl > 0:
            insights.append({
                "ticker": self._ticker,
                "mode": mode,
                "trade_date": trade_date,
                "insight_type": "GOOD_CALL",
                "title": f"당일 순이익 {total_pnl:+,.0f}원 달성",
                "description": (
                    f"총 {len(actual_trades)}건 거래, 순이익 {total_pnl:+,.0f}원. "
                    f"장 범위 {day_summary.get('range_pct', 0):.1f}%"
                ),
                "day_summary": day_summary,
                "actual_trades": actual_trades,
                "ideal_scenario": None,
                "gap_amount": 0.0,
                "hypothesis": None,
                "expected_outcome": None,
                "validation_status": "VALIDATED",
                "validate_after": None,
                "confidence": 90,
            })

        if not actual_trades and day_summary.get("range_pct", 0) > 2.0:
            day_close = day_summary.get("close", 0)
            day_open = day_summary.get("open", 0)
            if day_close < day_open:
                insights.append({
                    "ticker": self._ticker,
                    "mode": mode,
                    "trade_date": trade_date,
                    "insight_type": "GOOD_CALL",
                    "title": "하락 변동장에서 매매 자제, 손실 회피",
                    "description": (
                        f"당일 시가 {day_open:,} → 종가 {day_close:,}, "
                        f"범위 {day_summary.get('range_pct', 0):.1f}%. 거래 없음."
                    ),
                    "day_summary": day_summary,
                    "actual_trades": actual_trades,
                    "ideal_scenario": None,
                    "gap_amount": 0.0,
                    "hypothesis": None,
                    "expected_outcome": None,
                    "validation_status": "VALIDATED",
                    "validate_after": None,
                    "confidence": 75,
                })

        return insights

    def _suggest_param_tunes(
        self, candles: list[dict], actual_trades: list[dict],
        day_summary: dict, trade_date: date, mode: str,
    ) -> list[dict]:
        """Simulate alternative parameter values and suggest improvements."""
        if len(candles) < 20:
            return []

        closes = [c["close"] for c in candles]
        day_high = max(closes)
        day_low = min(closes)
        day_range = day_high - day_low
        if day_range <= 0:
            return []

        insights = []

        for tp_pct in [1.5, 2.0, 3.0, 3.5, 4.0]:
            if tp_pct == DEFAULT_TAKE_PROFIT_PCT:
                continue

            tp_price = day_low * (1 + tp_pct / 100)
            crosses = sum(1 for c in closes if c >= tp_price)
            if crosses > 5:
                potential_gain = round((tp_price - day_low), 0)
                if potential_gain > 0:
                    insights.append({
                        "ticker": self._ticker,
                        "mode": mode,
                        "trade_date": trade_date,
                        "insight_type": "PARAM_TUNE",
                        "title": f"take_profit {tp_pct}%였으면 매도 기회 {crosses}회",
                        "description": (
                            f"저가 {day_low:,}원 기준 TP {tp_pct}% = {tp_price:,.0f}원, "
                            f"이 가격 도달 {crosses}회. "
                            f"현재 TP {DEFAULT_TAKE_PROFIT_PCT}% 대비 차이 분석."
                        ),
                        "day_summary": day_summary,
                        "actual_trades": actual_trades,
                        "ideal_scenario": {
                            "entry_price": day_low,
                            "exit_price": tp_price,
                            "qty": 1,
                            "pnl": potential_gain,
                            "reasoning": f"TP {tp_pct}% 적용 시 시뮬레이션",
                        },
                        "gap_amount": potential_gain,
                        "hypothesis": f"take_profit_pct를 {tp_pct}%로 변경하면 수익 기회 증가",
                        "expected_outcome": {
                            "param_name": "take_profit_pct",
                            "old_value": DEFAULT_TAKE_PROFIT_PCT,
                            "new_value": tp_pct,
                            "expected_pnl_diff": potential_gain,
                        },
                        "validate_after": trade_date + timedelta(days=7),
                        "confidence": min(65, int(30 + crosses * 3)),
                    })
                    break

        return insights
