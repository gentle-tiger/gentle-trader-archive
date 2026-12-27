from __future__ import annotations

import pandas as pd


def is_sideways(bb_width_value: float, threshold: float = 0.04) -> bool:
    """Check if market is in sideways (squeeze) based on Bollinger Band width."""
    if pd.isna(bb_width_value):
        return False
    return bb_width_value < threshold


def sideways_filter(df: pd.DataFrame, threshold: float = 0.04) -> pd.DataFrame:
    """Mark sideways periods using vectorized pandas operations."""
    df = df.copy()

    bb_width = df["bb_width"]
    df["is_sideways"] = bb_width.notna() & (bb_width < threshold)

    not_sideways = ~df["is_sideways"]
    group_id = not_sideways.cumsum()
    df["sideways_streak"] = df.groupby(group_id)["is_sideways"].cumsum().astype(int)

    return df


def multi_timeframe_filter(
    signal: str,
    higher_tf_trend: str,
) -> str:
    """Filter signals using higher timeframe trend."""
    if higher_tf_trend == "UP" and signal == "DEAD_CROSS":
        return "NONE"
    if higher_tf_trend == "DOWN" and signal == "GOLDEN_CROSS":
        return "NONE"
    return signal


def get_trend(df: pd.DataFrame) -> str:
    """Determine trend from last row: UP if ma_short > ma_long, else DOWN."""
    if df.empty:
        return "NEUTRAL"
    last = df.iloc[-1]
    if pd.isna(last.get("ma_short")) or pd.isna(last.get("ma_long")):
        return "NEUTRAL"
    return "UP" if last["ma_short"] > last["ma_long"] else "DOWN"
