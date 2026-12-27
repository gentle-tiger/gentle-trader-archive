"""MTF Cascade Strategy."""
from __future__ import annotations

import logging
from enum import Enum

from app.strategy.base_strategy import (
    BaseStrategy,
    StrategyContext,
    StrategyResult,
    StrategySignal,
)

logger = logging.getLogger(__name__)


class CascadeMode(str, Enum):
    AGGRESSIVE = "AGGRESSIVE"
    DEFENSIVE = "DEFENSIVE"
    STANDBY = "STANDBY"


class MtfCascadeStrategy(BaseStrategy):
    """Multi-Timeframe Cascade strategy implementation."""

    def __init__(
        self,
        take_profit_pct: float = 2.0,
        max_add_buys: int = 0,
        add_buy_drop_pct: float = -3.0,
        aggressive_ratio: float = 0.3,
        defensive_ratio: float = 0.15,
        max_position: int = 1,
        reference_ma: str = "ma20",
    ):
        self._take_profit_pct = take_profit_pct
        self._max_add_buys = max_add_buys
        self._add_buy_drop_pct = add_buy_drop_pct
        self._aggressive_ratio = aggressive_ratio
        self._defensive_ratio = defensive_ratio
        self._max_position = max_position
        # reference_ma: "ma20" (default) or "ma60": used for mode determination
        self._ref_ma = reference_ma

    def name(self) -> str:
        return "MTF Cascade"


    def _determine_mode(self, mtf_status: dict) -> CascadeMode:
        daily = mtf_status.get("daily", {})
        weekly = mtf_status.get("weekly", {})

        ma_key = f"above_{self._ref_ma}"
        daily_above = daily.get(ma_key, daily.get("above_ma20", False))
        weekly_above = weekly.get(ma_key, weekly.get("above_ma20", False))

        if daily_above and weekly_above:
            return CascadeMode.AGGRESSIVE
        if daily_above:
            return CascadeMode.DEFENSIVE
        return CascadeMode.STANDBY

    @staticmethod
    def _check_intraday_recovery(ctx: StrategyContext) -> tuple[bool, str]:
        """Check 5m/1m candles show recovery for entry timing."""
        mtf = ctx.mtf_status or {}
        m5 = mtf.get("5m", {})
        m1 = mtf.get("1m", {})

        if m5.get("above_ma5", False):
            return True, "5분봉 MA5 반등"
        if m1.get("above_ma5", False):
            return True, "1분봉 MA5 반등"
        if not m5.get("ma5") and not m1.get("ma5"):
            return True, "장중 데이터 미수신"
        return False, ""


    def _hold(self, price: int, reason: str, mode: str = "") -> StrategyResult:
        return StrategyResult(
            signal=StrategySignal.HOLD,
            quantity=0,
            price=price,
            reason=f"[{mode}] {reason}" if mode else reason,
        )

    async def evaluate(self, ctx: StrategyContext) -> StrategyResult:
        if not ctx.mtf_status:
            return self._hold(ctx.current_price, "MTF 데이터 없음")

        mode = self._determine_mode(ctx.mtf_status)
        m = mode.value
        daily = ctx.mtf_status.get("daily", {})
        hourly = ctx.mtf_status.get("60m", {})

        if ctx.position_qty > 0:
            if ctx.pnl_pct >= self._take_profit_pct:
                return StrategyResult(
                    signal=StrategySignal.SELL,
                    quantity=ctx.position_qty,
                    price=ctx.current_price,
                    reason=(
                        f"[{m}] 익절 +{ctx.pnl_pct:.1f}% "
                        f"(목표 {self._take_profit_pct}%)"
                    ),
                    metadata={"mode": m, "trigger": "take_profit"},
                )

            if mode == CascadeMode.STANDBY:
                return StrategyResult(
                    signal=StrategySignal.SELL,
                    quantity=ctx.position_qty,
                    price=ctx.current_price,
                    reason=f"[STANDBY] 일봉 {self._ref_ma.upper()} 이탈 → 전량 매도",
                    metadata={"mode": m, "trigger": "standby_exit"},
                )

            daily_ma5 = daily.get("ma5")
            daily_ma20 = daily.get("ma20")
            if (
                daily_ma5 is not None
                and daily_ma20 is not None
                and daily_ma5 < daily_ma20
            ):
                return StrategyResult(
                    signal=StrategySignal.SELL,
                    quantity=ctx.position_qty,
                    price=ctx.current_price,
                    reason=f"[{m}] 데드크로스 (MA5 < MA20) → 전량 매도",
                    metadata={"mode": m, "trigger": "dead_cross"},
                )

            return self._hold(
                ctx.current_price,
                f"익절 대기 +{ctx.pnl_pct:.1f}% (목표 {self._take_profit_pct}%)",
                m,
            )

        if mode == CascadeMode.STANDBY:
            return self._hold(ctx.current_price, "STANDBY 모드, 신규 매수 금지", m)

        if ctx.position_qty >= self._max_position:
            return self._hold(ctx.current_price, "최대 포지션 도달", m)

        daily_ma5 = daily.get("ma5")
        daily_ma20 = daily.get("ma20")
        if daily_ma5 is None or daily_ma20 is None or daily_ma5 <= daily_ma20:
            return self._hold(ctx.current_price, "일봉 MA5 <= MA20, 상승추세 미확인", m)

        if ctx.position_qty > 0:
            if ctx.add_buy_count >= self._max_add_buys:
                return self._hold(ctx.current_price, "추가매수 한도 도달", m)
            threshold = self._add_buy_drop_pct * (ctx.add_buy_count + 1)
            if ctx.pnl_pct > threshold:
                return self._hold(
                    ctx.current_price,
                    f"추가매수 미도달 ({ctx.pnl_pct:.1f}% > {threshold:.1f}%)",
                    m,
                )
            recovering, detail = self._check_intraday_recovery(ctx)
            if not recovering:
                return self._hold(ctx.current_price, "추가매수 반등 대기 (1m/5m)", m)
            return StrategyResult(
                signal=StrategySignal.BUY,
                quantity=1,
                price=ctx.current_price,
                reason=(
                    f"[{m}] 추가매수 #{ctx.add_buy_count + 1} "
                    f"(손실 {ctx.pnl_pct:.1f}%, 임계 {threshold:.1f}%)"
                    f", {detail}"
                ),
                metadata={"mode": m, "trigger": "add_buy"},
            )

        hourly_ma_key = f"above_{self._ref_ma}"
        hourly_above = hourly.get(hourly_ma_key, hourly.get("above_ma20", True))
        if hourly_above:
            return self._hold(ctx.current_price, f"60m {self._ref_ma.upper()} 위, 딥 대기", m)

        recovering, detail = self._check_intraday_recovery(ctx)
        if not recovering:
            return StrategyResult(
                signal=StrategySignal.HOLD,
                quantity=0,
                price=ctx.current_price,
                reason=(
                    f"[{m}] 60m {self._ref_ma.upper()} 이탈 감지, "
                    f"단기 반등 대기 중 (1m/5m)"
                ),
                metadata={"mode": m, "trigger": "waiting_recovery"},
            )

        return StrategyResult(
            signal=StrategySignal.BUY,
            quantity=1,
            price=ctx.current_price,
            reason=(
                f"[{m}] 60m {self._ref_ma.upper()} 이탈 매수 1주, {detail}"
            ),
            metadata={"mode": m, "trigger": "60m_dip"},
        )
