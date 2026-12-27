from __future__ import annotations

from enum import Enum

import pandas as pd

from app.strategy.filters import multi_timeframe_filter, get_trend


class SignalType(str, Enum):
    GOLDEN_CROSS = "GOLDEN_CROSS"
    DEAD_CROSS = "DEAD_CROSS"
    ADD_BUY = "ADD_BUY"
    TAKE_PROFIT = "TAKE_PROFIT"
    STOP_LOSS = "STOP_LOSS"
    NONE = "NONE"


def detect_cross(df: pd.DataFrame) -> pd.DataFrame:
    """Detect golden cross / dead cross points."""
    df = df.copy()
    prev_short = df["ma_short"].shift(1)
    prev_long = df["ma_long"].shift(1)

    golden = (prev_short <= prev_long) & (df["ma_short"] > df["ma_long"])
    dead = (prev_short >= prev_long) & (df["ma_short"] < df["ma_long"])

    df["cross_signal"] = SignalType.NONE.value
    df.loc[golden, "cross_signal"] = SignalType.GOLDEN_CROSS.value
    df.loc[dead, "cross_signal"] = SignalType.DEAD_CROSS.value
    return df


def check_take_profit(
    current_price: float,
    avg_price: float,
    take_profit_pct: float = 3.0,
) -> bool:
    """Check if current price reached take-profit threshold."""
    if avg_price <= 0:
        return False
    pnl_pct = (current_price - avg_price) / avg_price * 100
    return pnl_pct >= take_profit_pct


def check_stop_loss(
    current_price: float,
    avg_price: float,
    stop_loss_pct: float | None = None,
) -> bool:
    """Check if current price reached stop-loss threshold."""
    if stop_loss_pct is None or avg_price <= 0:
        return False
    pnl_pct = (current_price - avg_price) / avg_price * 100
    return pnl_pct <= stop_loss_pct


def check_add_buy(
    current_price: float,
    avg_price: float,
    add_buy_count: int,
    max_add_buys: int = 3,
    drop_pct_per_step: float = -3.0,
) -> bool:
    """Check if price dropped enough for additional buy."""
    if add_buy_count >= max_add_buys or avg_price <= 0:
        return False
    pnl_pct = (current_price - avg_price) / avg_price * 100
    threshold = drop_pct_per_step * (add_buy_count + 1)
    return pnl_pct <= threshold


def generate_signal(
    row: pd.Series,
    position_qty: int = 0,
    avg_price: float = 0.0,
    add_buy_count: int = 0,
    take_profit_pct: float = 3.0,
    stop_loss_pct: float | None = None,
    max_add_buys: int = 3,
) -> SignalType:
    """Generate trading signal for a single candle row."""
    price = row["close"]
    cross = row.get("cross_signal", SignalType.NONE.value)

    if position_qty == 0:
        if cross == SignalType.GOLDEN_CROSS.value:
            return SignalType.GOLDEN_CROSS
        return SignalType.NONE

    if check_take_profit(price, avg_price, take_profit_pct):
        return SignalType.TAKE_PROFIT

    if check_stop_loss(price, avg_price, stop_loss_pct):
        return SignalType.STOP_LOSS

    if cross == SignalType.DEAD_CROSS.value:
        return SignalType.DEAD_CROSS

    if check_add_buy(price, avg_price, add_buy_count, max_add_buys):
        return SignalType.ADD_BUY

    return SignalType.NONE


def multi_timeframe_aware_signal(
    row: pd.Series,
    higher_tf_df: pd.DataFrame,
    position_qty: int = 0,
    avg_price: float = 0.0,
    add_buy_count: int = 0,
    take_profit_pct: float = 3.0,
    stop_loss_pct: float | None = None,
    max_add_buys: int = 3,
    bb_squeeze_threshold: float = 0.04,
) -> SignalType:
    """Generate a trading signal that combines cross detection, sideways filter, and higher-timeframe trend filter."""
    base_signal = generate_signal(
        row,
        position_qty=position_qty,
        avg_price=avg_price,
        add_buy_count=add_buy_count,
        take_profit_pct=take_profit_pct,
        stop_loss_pct=stop_loss_pct,
        max_add_buys=max_add_buys,
    )

    # 익절과 손절은 다른 필터보다 먼저 적용한다
    if base_signal in (SignalType.TAKE_PROFIT, SignalType.STOP_LOSS):
        return base_signal

    bb_width_val = row.get("bb_width")
    if bb_width_val is not None and not pd.isna(bb_width_val):
        if bb_width_val < bb_squeeze_threshold and base_signal in (
            SignalType.GOLDEN_CROSS,
            SignalType.ADD_BUY,
        ):
            return SignalType.NONE

    if base_signal != SignalType.NONE:
        higher_trend = get_trend(higher_tf_df)
        filtered = multi_timeframe_filter(base_signal.value, higher_trend)
        return SignalType(filtered)

    return base_signal
