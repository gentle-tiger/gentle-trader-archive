"""Conviction Scalper Strategy.

소액 단타+단기스윙 전략 (SK하이닉스 전용):
  - 장전 3가지 체크: 일봉 60MA 위치, 갭(+2% 이상 → 매매 안함), 60분봉 60MA
  - 매수: 60분봉 60MA 근접(±0.3%) + RSI 30~50 + 일봉 120MA 위
         → 09:30~10:30 or 13:30~14:30 시간대만
  - 매도: 당일 익절 +1.5%, 스윙 +5% 1주, 5/20 데드크로스 → 50%
  - 절대 손실 매도 없음, -7%/-15% 추가매수
  - 주간 레이어: BULLISH/NEUTRAL/BEARISH 컨빅션, BB폭 8% 미만 시 매매 축소
"""
from __future__ import annotations

import logging
from datetime import datetime, time

from app.strategy.base_strategy import (
    BaseStrategy,
    StrategyContext,
    StrategyResult,
    StrategySignal,
)

logger = logging.getLogger(__name__)


def _hold(price: int, reason: str) -> StrategyResult:
    return StrategyResult(
        signal=StrategySignal.HOLD,
        quantity=0,
        price=price,
        reason=reason,
    )


def _buy(price: int, qty: int, reason: str, **meta) -> StrategyResult:
    return StrategyResult(
        signal=StrategySignal.BUY,
        quantity=qty,
        price=price,
        reason=reason,
        metadata=meta,
    )


def _sell(price: int, qty: int, reason: str, **meta) -> StrategyResult:
    return StrategyResult(
        signal=StrategySignal.SELL,
        quantity=qty,
        price=price,
        reason=reason,
        metadata=meta,
    )


class ConvictionScalperStrategy(BaseStrategy):
    """Conviction-based scalping / short-swing strategy."""

    def __init__(
        self,
        ma60_touch_pct: float = 0.3,
        rsi_low: float = 30.0,
        rsi_high: float = 50.0,
        day_take_profit_pct: float = 1.5,
        swing_take_profit_pct: float = 5.0,
        dead_cross_sell_pct: float = 50.0,
        add_buy_level_1_pct: float = -7.0,
        add_buy_level_2_pct: float = -15.0,
        max_add_buys: int = 2,
        gap_up_limit_pct: float = 2.0,
        bb_width_min: float = 0.08,
        conviction: str = "NEUTRAL",
        buy_qty: int = 1,
        max_position: int = 2,
    ):
        self._ma60_touch_pct = ma60_touch_pct
        self._rsi_low = rsi_low
        self._rsi_high = rsi_high
        self._day_take_profit_pct = day_take_profit_pct
        self._swing_take_profit_pct = swing_take_profit_pct
        self._dead_cross_sell_pct = dead_cross_sell_pct
        self._add_buy_level_1_pct = add_buy_level_1_pct
        self._add_buy_level_2_pct = add_buy_level_2_pct
        self._max_add_buys = max_add_buys
        self._gap_up_limit_pct = gap_up_limit_pct
        self._bb_width_min = bb_width_min
        self._conviction = conviction.upper()
        self._buy_qty = buy_qty
        self._max_position = max_position

    def name(self) -> str:
        return "Conviction Scalper"


    async def evaluate(self, ctx: StrategyContext) -> StrategyResult:
        mtf = ctx.mtf_status or {}
        daily = mtf.get("daily", {})
        hourly = mtf.get("60m", {})
        price = ctx.current_price

        if self._conviction == "BEARISH":
            return _hold(price, "컨빅션 BEARISH: 매매 중지")

        daily_close = daily.get("close", 0)
        daily_ma60 = daily.get("ma60")
        below_daily_ma60 = daily_ma60 is not None and daily_close < daily_ma60

        # 갭 +2% 이상이면 당일 매매하지 않는다
        gap_pct = daily.get("gap_pct")
        if gap_pct is not None and gap_pct >= self._gap_up_limit_pct:
            return _hold(price, f"갭상승 +{gap_pct:.1f}% → 당일 매매 보류")

        hourly_above_ma60 = hourly.get("above_ma60")
        hourly_ma60 = hourly.get("ma60")
        hourly_close = hourly.get("close", 0)

        if ctx.position_qty > 0:
            sell = self._check_sell(ctx, daily, hourly)
            if sell is not None:
                return sell

        if below_daily_ma60:
            return _hold(price, "일봉 60MA 아래: 매수 보류")

        if hourly_above_ma60 is False:
            return _hold(price, "60분봉 60MA 아래: 하루 쉼")

        # BB폭이 좁고 컨빅션이 NEUTRAL이면 매수하지 않는다
        bb_width = daily.get("bb_width")
        if bb_width and bb_width < self._bb_width_min and self._conviction != "BULLISH":
            return _hold(price, f"BB폭 {bb_width * 100:.1f}% < 8%: 변동성 부족")

        now_time = datetime.now().time()
        in_window = (
            (time(9, 30) <= now_time <= time(10, 30))
            or (time(13, 30) <= now_time <= time(14, 30))
        )
        if not in_window:
            return _hold(price, "매수 시간대 밖")

        if ctx.position_qty >= self._max_position:
            return _hold(price, "최대 포지션")

        if ctx.current_price > ctx.available_cash:
            return _hold(price, "자금 부족")

        hourly_rsi = hourly.get("rsi14")
        daily_ma120 = daily.get("ma120")

        ma60_near = False
        if hourly_ma60 and hourly_close:
            dist_pct = abs(hourly_close - hourly_ma60) / hourly_ma60 * 100
            ma60_near = dist_pct <= self._ma60_touch_pct

        rsi_ok = hourly_rsi is not None and self._rsi_low <= hourly_rsi <= self._rsi_high
        above_ma120 = daily_ma120 is not None and daily_close > daily_ma120

        if ma60_near and rsi_ok and above_ma120:
            return _buy(
                price, self._buy_qty,
                f"복합조건 충족: 60m MA60 근접({dist_pct:.1f}%), RSI {hourly_rsi:.0f}, 120MA 위",
                trigger="composite_entry",
            )

        # BULLISH 모드: RSI 조건만으로 진입 허용 (완화)
        if self._conviction == "BULLISH" and rsi_ok and above_ma120:
            return _buy(
                price, self._buy_qty,
                f"BULLISH 완화 진입: RSI {hourly_rsi:.0f}",
                trigger="bullish_entry",
            )

        return _hold(price, "매수 조건 미충족")


    def _check_sell(
        self,
        ctx: StrategyContext,
        daily: dict,
        hourly: dict,
    ) -> StrategyResult | None:
        """Check sell conditions. Returns StrategyResult or None to continue."""
        price = ctx.current_price

        # 손실 중에는 팔지 않고 추가매수만 확인한다
        if ctx.pnl_pct < 0:
            return self._check_add_buy(ctx)

        if ctx.pnl_pct >= self._day_take_profit_pct:
            # 60분봉 60MA 상승 중이면 홀드 (더 갈 수 있음)
            hourly_ma60 = hourly.get("ma60")
            hourly_close = hourly.get("close", 0)
            if hourly_ma60 and hourly_close > hourly_ma60 * 1.005:
                return _hold(
                    price,
                    f"익절 대기 +{ctx.pnl_pct:.1f}%, 60m 60MA 상승 중 홀드",
                )
            return _sell(
                price, ctx.position_qty,
                f"당일 익절 +{ctx.pnl_pct:.1f}% (목표 {self._day_take_profit_pct}%)",
                trigger="day_take_profit",
            )

        if ctx.pnl_pct >= self._swing_take_profit_pct:
            return _sell(
                price, 1,
                f"스윙 익절 +{ctx.pnl_pct:.1f}% 1주",
                trigger="swing_take_profit",
            )

        daily_ma5 = daily.get("ma5")
        daily_ma20 = daily.get("ma20")
        if daily_ma5 and daily_ma20 and daily_ma5 < daily_ma20:
            sell_qty = max(1, int(ctx.position_qty * self._dead_cross_sell_pct / 100))
            return _sell(
                price, sell_qty,
                f"데드크로스 {sell_qty}주 익절 ({self._dead_cross_sell_pct:.0f}%)",
                trigger="dead_cross",
            )

        return None


    def _check_add_buy(self, ctx: StrategyContext) -> StrategyResult:
        """손실 중: -7% → 1차, -15% → 2차 물타기."""
        price = ctx.current_price

        if ctx.add_buy_count >= self._max_add_buys:
            return _hold(price, "추가매수 한도 도달")

        if ctx.current_price > ctx.available_cash:
            return _hold(price, "자금 부족 (추가매수)")

        if ctx.add_buy_count == 0 and ctx.pnl_pct <= self._add_buy_level_1_pct:
            return _buy(
                price, 1,
                f"1차 물타기 @ {ctx.pnl_pct:.1f}% (임계 {self._add_buy_level_1_pct}%)",
                trigger="add_buy_1",
            )

        if ctx.add_buy_count == 1 and ctx.pnl_pct <= self._add_buy_level_2_pct:
            return _buy(
                price, 1,
                f"2차 물타기 @ {ctx.pnl_pct:.1f}% (임계 {self._add_buy_level_2_pct}%)",
                trigger="add_buy_2",
            )

        return _hold(price, f"손실 {ctx.pnl_pct:.1f}%, 물타기 미도달")
