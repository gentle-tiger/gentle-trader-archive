"""Multi-timeframe MA breakdown/bounce analyzer."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime

import pandas as pd

logger = logging.getLogger(__name__)

TIMEFRAMES = ["5m", "10m", "15m", "30m", "60m"]

STATUS_BREAK = "BREAK"
STATUS_HOLD = "HOLD"
STATUS_RECOVER = "RECOVER"

EVENT_MA_BREAK_DOWN = "MA_BREAK_DOWN"
EVENT_MA_BOUNCE = "MA_BOUNCE"
EVENT_GOLDEN_CROSS = "GOLDEN_CROSS"
EVENT_DEAD_CROSS = "DEAD_CROSS"

SUBTYPE_SUPPORT_HOLD = "SUPPORT_HOLD"
SUBTYPE_SUPPORT_FAIL = "SUPPORT_FAIL"
SUBTYPE_PARTIAL_BREAK = "PARTIAL_BREAK"
SUBTYPE_RECOVERY = "RECOVERY"


@dataclass
class TfSnapshot:
    """Single timeframe status at a point in time."""
    tf: str
    close: float
    ma_short: float | None
    ma_long: float | None
    status: str


@dataclass
class MtfEvent:
    """Event record ready for DB insertion."""
    ticker: str
    mode: str
    source: str
    trigger_tf: str
    event_type: str
    event_subtype: str | None
    price: float
    ma_short_val: float | None
    ma_long_val: float | None
    price_vs_ma_short_pct: float | None
    price_vs_ma_long_pct: float | None
    tf_status_json: dict
    bounce_tf: str | None
    break_count: int
    hold_count: int
    memo: str
    event_at: datetime | None

    def to_dict(self) -> dict:
        return {
            "ticker": self.ticker,
            "mode": self.mode,
            "source": self.source,
            "trigger_tf": self.trigger_tf,
            "event_type": self.event_type,
            "event_subtype": self.event_subtype,
            "price": self.price,
            "ma_short_val": self.ma_short_val,
            "ma_long_val": self.ma_long_val,
            "price_vs_ma_short_pct": self.price_vs_ma_short_pct,
            "price_vs_ma_long_pct": self.price_vs_ma_long_pct,
            "tf_status_json": self.tf_status_json,
            "bounce_tf": self.bounce_tf,
            "break_count": self.break_count,
            "hold_count": self.hold_count,
            "memo": self.memo,
            "event_at": self.event_at,
        }


def _calc_pct(price: float, ma_val: float | None) -> float | None:
    if ma_val is None or ma_val == 0:
        return None
    return round((price - ma_val) / ma_val * 100, 3)


def _get_tf_status(close: float, ma_short: float | None, ma_long: float | None) -> str:
    """Determine status based on price vs MA20 (long)."""
    if ma_long is None:
        return STATUS_HOLD
    if close < ma_long:
        return STATUS_BREAK
    return STATUS_HOLD


def _detect_cross(
    prev_ma_short: float | None,
    prev_ma_long: float | None,
    cur_ma_short: float | None,
    cur_ma_long: float | None,
) -> str | None:
    """Detect golden/dead cross between two consecutive bars."""
    if any(v is None for v in (prev_ma_short, prev_ma_long, cur_ma_short, cur_ma_long)):
        return None
    if prev_ma_short <= prev_ma_long and cur_ma_short > cur_ma_long:
        return EVENT_GOLDEN_CROSS
    if prev_ma_short >= prev_ma_long and cur_ma_short < cur_ma_long:
        return EVENT_DEAD_CROSS
    return None


def _format_price(v: float) -> str:
    """Format price as comma-separated integer string."""
    return f"{int(v):,}"


class MtfAnalyzer:
    """Stateful multi-timeframe analyzer."""

    def __init__(
        self,
        ticker: str,
        mode: str = "MOCK",
        source: str = "BACKTEST",
        min_divergence_pct: float = 0.5,
        cooldown_seconds: int = 60,
    ):
        self.ticker = ticker
        self.mode = mode
        self.source = source
        self._min_divergence_pct = min_divergence_pct  # 이평선과의 차이가 이 값(%)보다 작으면 무시
        self._cooldown_seconds = cooldown_seconds       # 같은 신호는 이 시간(초) 안에 다시 내지 않는다
        self._prev: dict[str, dict] = {}
        self._last_event_time: dict[str, datetime] = {}

    def analyze_candle_set(
        self,
        tf_dataframes: dict[str, pd.DataFrame],
        event_time: datetime | None = None,
    ) -> list[MtfEvent]:
        """Analyze latest candle from each TF DataFrame."""
        snapshots: dict[str, TfSnapshot] = {}
        events: list[MtfEvent] = []

        for tf in TIMEFRAMES:
            df = tf_dataframes.get(tf)
            if df is None or df.empty:
                continue
            row = df.iloc[-1]
            close = float(row["close"])
            ma_short = float(row["ma_short"]) if pd.notna(row.get("ma_short")) else None
            ma_long = float(row["ma_long"]) if pd.notna(row.get("ma_long")) else None
            status = _get_tf_status(close, ma_short, ma_long)
            snapshots[tf] = TfSnapshot(
                tf=tf, close=close, ma_short=ma_short, ma_long=ma_long, status=status
            )

        if not snapshots:
            return []

        for tf, snap in snapshots.items():
            prev = self._prev.get(tf)
            if prev is None:
                self._prev[tf] = {
                    "above_ma": snap.status != STATUS_BREAK,
                    "ma_short": snap.ma_short,
                    "ma_long": snap.ma_long,
                }
                continue

            was_above = prev["above_ma"]
            is_above = snap.status != STATUS_BREAK

            cross = _detect_cross(
                prev.get("ma_short"), prev.get("ma_long"),
                snap.ma_short, snap.ma_long,
            )

            transition = None
            if was_above and not is_above:
                transition = EVENT_MA_BREAK_DOWN
            elif not was_above and is_above:
                transition = EVENT_MA_BOUNCE

            self._prev[tf] = {
                "above_ma": is_above,
                "ma_short": snap.ma_short,
                "ma_long": snap.ma_long,
            }

            event_type = transition or cross
            if event_type is None:
                continue

            if event_type in (EVENT_MA_BREAK_DOWN, EVENT_MA_BOUNCE):
                divergence = _calc_pct(snap.close, snap.ma_long)
                if divergence is not None and abs(divergence) < self._min_divergence_pct:
                    continue

            cooldown_key = f"{tf}:{event_type}"
            if event_time and cooldown_key in self._last_event_time:
                elapsed = (event_time - self._last_event_time[cooldown_key]).total_seconds()
                if elapsed < self._cooldown_seconds:
                    continue
            if event_time:
                self._last_event_time[cooldown_key] = event_time

            tf_status_json = {}
            for s_tf, s_snap in snapshots.items():
                tf_status_json[s_tf] = {
                    "status": s_snap.status,
                    "ma_short": s_snap.ma_short,
                    "ma_long": s_snap.ma_long,
                    "close": s_snap.close,
                }

            break_count = sum(1 for s in snapshots.values() if s.status == STATUS_BREAK)
            hold_count = sum(1 for s in snapshots.values() if s.status != STATUS_BREAK)

            event_subtype = None
            bounce_tf = None
            if event_type == EVENT_MA_BREAK_DOWN:
                if hold_count > break_count:
                    event_subtype = SUBTYPE_PARTIAL_BREAK
                else:
                    event_subtype = SUBTYPE_SUPPORT_FAIL
            elif event_type == EVENT_MA_BOUNCE:
                event_subtype = SUBTYPE_RECOVERY if break_count == 0 else SUBTYPE_SUPPORT_HOLD
                bounce_tf = tf

            if event_type == EVENT_MA_BREAK_DOWN and bounce_tf is None:
                tf_idx = TIMEFRAMES.index(tf)
                for higher_tf in TIMEFRAMES[tf_idx + 1:]:
                    if higher_tf in snapshots and snapshots[higher_tf].status != STATUS_BREAK:
                        bounce_tf = higher_tf
                        break

            price = snap.close
            memo = self._build_memo(
                trigger_tf=tf,
                event_type=event_type,
                snapshots=snapshots,
                price=price,
                ma_short=snap.ma_short,
                ma_long=snap.ma_long,
                break_count=break_count,
                hold_count=hold_count,
                bounce_tf=bounce_tf,
            )

            events.append(MtfEvent(
                ticker=self.ticker,
                mode=self.mode,
                source=self.source,
                trigger_tf=tf,
                event_type=event_type,
                event_subtype=event_subtype,
                price=price,
                ma_short_val=snap.ma_short,
                ma_long_val=snap.ma_long,
                price_vs_ma_short_pct=_calc_pct(price, snap.ma_short),
                price_vs_ma_long_pct=_calc_pct(price, snap.ma_long),
                tf_status_json=tf_status_json,
                bounce_tf=bounce_tf,
                break_count=break_count,
                hold_count=hold_count,
                memo=memo,
                event_at=event_time,
            ))

        return events

    @staticmethod
    def _build_memo(
        trigger_tf: str,
        event_type: str,
        snapshots: dict[str, TfSnapshot],
        price: float,
        ma_short: float | None,
        ma_long: float | None,
        break_count: int,
        hold_count: int,
        bounce_tf: str | None,
    ) -> str:
        type_label = {
            EVENT_MA_BREAK_DOWN: "MA이탈",
            EVENT_MA_BOUNCE: "MA반등",
            EVENT_GOLDEN_CROSS: "골든크로스",
            EVENT_DEAD_CROSS: "데드크로스",
        }.get(event_type, event_type)

        parts = [f"{trigger_tf}{type_label}"]
        for tf in TIMEFRAMES:
            if tf in snapshots:
                s = snapshots[tf]
                label = "이탈" if s.status == STATUS_BREAK else "지지"
                parts.append(f"{tf}:{label}")
        parts.append(f"현재가{_format_price(price)}")
        if ma_short is not None:
            parts.append(f"MA5:{_format_price(ma_short)}")
        if ma_long is not None:
            parts.append(f"MA20:{_format_price(ma_long)}")
        parts.append(f"이탈{break_count}/지지{hold_count}")
        if bounce_tf:
            parts.append(f"반등점:{bounce_tf}")
        return " | ".join(parts)
