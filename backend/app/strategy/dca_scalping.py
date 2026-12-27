"""DCA Scalping Strategy."""
from __future__ import annotations

import logging

from app.strategy.base_strategy import (
    BaseStrategy,
    StrategyContext,
    StrategyResult,
    StrategySignal,
)

logger = logging.getLogger(__name__)


class DcaScalpingStrategy(BaseStrategy):
    """DCA (Dollar-Cost Averaging) scalping strategy."""

    def __init__(
        self,
        take_profit_pct: float = 1.5,
        dip_buy_pct: float = -0.7,
        max_dca_count: int = 1,
        hold_on_surge: bool = True,
        buy_qty: int = 1,
        max_position: int = 1,
    ):
        self._take_profit_pct = take_profit_pct
        self._dip_buy_pct = dip_buy_pct
        self._max_dca_count = max_dca_count
        self._hold_on_surge = hold_on_surge
        self._buy_qty = buy_qty
        self._max_position = max_position

    def name(self) -> str:
        return "DCA Scalping"

    def _check_intraday_recovery(self, ctx: StrategyContext) -> tuple[bool, str]:
        """Check if 5m/1m candles show recovery signal for entry timing."""
        mtf = ctx.mtf_status or {}
        m5 = mtf.get("5m", {})
        m1 = mtf.get("1m", {})

        m5_above_ma5 = m5.get("above_ma5", False)
        m1_above_ma5 = m1.get("above_ma5", False)

        if m5_above_ma5:
            return True, "5분봉 MA5 위 반등"

        if m1_above_ma5:
            return True, "1분봉 MA5 위 반등"

        # 분봉이 없으면 진입을 막지 않는다
        if not m5.get("ma5") and not m1.get("ma5"):
            return True, "장중 데이터 미수신"

        return False, ""

    def _hold(self, price: int, reason: str) -> StrategyResult:
        return StrategyResult(
            signal=StrategySignal.HOLD,
            quantity=0,
            price=price,
            reason=f"[DCA] {reason}",
        )

    async def evaluate(self, ctx: StrategyContext) -> StrategyResult:
        if ctx.position_qty > 0:
            if ctx.pnl_pct >= self._take_profit_pct:
                # 거래량이 터지는 동안은 익절을 미룬다
                if self._hold_on_surge and ctx.tick_volume_surge:
                    return StrategyResult(
                        signal=StrategySignal.HOLD,
                        quantity=0,
                        price=ctx.current_price,
                        reason=(
                            f"[DCA] 익절 대기 (+{ctx.pnl_pct:.1f}%)"
                            ", 거래량 폭증 홀드"
                        ),
                        metadata={"trigger": "surge_hold"},
                    )
                return StrategyResult(
                    signal=StrategySignal.SELL,
                    quantity=ctx.position_qty,
                    price=ctx.current_price,
                    reason=(
                        f"[DCA] 익절 +{ctx.pnl_pct:.1f}% "
                        f"(목표 {self._take_profit_pct}%, "
                        f"{ctx.position_qty}주 전량)"
                    ),
                    metadata={"trigger": "take_profit"},
                )
            return self._hold(
                ctx.current_price,
                f"익절 대기 +{ctx.pnl_pct:.1f}% (목표 {self._take_profit_pct}%)",
            )

        if ctx.position_qty >= self._max_position:
            return self._hold(ctx.current_price, "최대 포지션 도달")

        if ctx.current_price > ctx.available_cash:
            return self._hold(ctx.current_price, "자금 부족")

        if ctx.position_qty == 0:
            daily = (ctx.mtf_status or {}).get("daily", {})
            daily_ma5 = daily.get("ma5")
            prev_close = daily.get("prev_close")
            today_open = daily.get("today_open")

            # 5일선은 갭상승 날 따라 올라가 매수 조건이 안 맞는다. 고정값을 먼저 쓴다
            if prev_close is not None and today_open is not None:
                dip_ref = min(prev_close, today_open)
                dip_ref_label = (
                    f"min(전일종가{int(prev_close):,}, 시가{int(today_open):,})"
                    f"={int(dip_ref):,}"
                )
            elif daily_ma5 is not None:
                dip_ref = daily_ma5
                dip_ref_label = f"MA5({int(daily_ma5):,})"
            else:
                dip_ref = None
                dip_ref_label = ""

            if dip_ref is not None:
                dip_threshold = dip_ref * (1 + self._dip_buy_pct / 100)
                if ctx.current_price > dip_threshold:
                    return self._hold(
                        ctx.current_price,
                        f"{dip_ref_label} 기준 딥 미도달 "
                        f"(현재 {ctx.current_price:,} > "
                        f"임계 {int(dip_threshold):,})",
                    )

            recovering, detail = self._check_intraday_recovery(ctx)
            if not recovering:
                return StrategyResult(
                    signal=StrategySignal.HOLD,
                    quantity=0,
                    price=ctx.current_price,
                    reason=(
                        "[DCA] 딥 도달, 단기 반등 미확인 (1m/5m)"
                    ),
                    metadata={"trigger": "waiting_recovery"},
                )

            return StrategyResult(
                signal=StrategySignal.BUY,
                quantity=self._buy_qty,
                price=ctx.current_price,
                reason=(
                    f"[DCA] 신규 진입 {self._buy_qty}주 @ {ctx.current_price:,}원"
                    + (f" ({dip_ref_label} 이하)" if dip_ref_label else "")
                    + f", {detail}"
                ),
                metadata={"trigger": "initial_entry"},
            )

        if ctx.add_buy_count >= self._max_dca_count:
            return self._hold(ctx.current_price, "물타기 한도 도달")

        threshold = self._dip_buy_pct * (ctx.add_buy_count + 1)
        if ctx.pnl_pct > threshold:
            return self._hold(
                ctx.current_price,
                f"물타기 미도달 ({ctx.pnl_pct:.1f}% > {threshold:.1f}%)",
            )

        recovering, detail = self._check_intraday_recovery(ctx)
        if not recovering:
            return StrategyResult(
                signal=StrategySignal.HOLD,
                quantity=0,
                price=ctx.current_price,
                reason=(
                    f"[DCA] 물타기 조건 충족 ({ctx.pnl_pct:.1f}%) "
                    f"but 단기 반등 미확인"
                ),
                metadata={"trigger": "dca_waiting_recovery"},
            )

        return StrategyResult(
            signal=StrategySignal.BUY,
            quantity=self._buy_qty,
            price=ctx.current_price,
            reason=(
                f"[DCA] 물타기 #{ctx.add_buy_count + 1} "
                f"@ {ctx.current_price:,}원 "
                f"(손실 {ctx.pnl_pct:.1f}%, 임계 {threshold:.1f}%)"
                f", {detail}"
            ),
            metadata={"trigger": "dca_buy"},
        )
