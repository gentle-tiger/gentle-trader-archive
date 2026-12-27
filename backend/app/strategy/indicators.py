from __future__ import annotations

import pandas as pd


def moving_average(series: pd.Series, period: int) -> pd.Series:
    """Simple Moving Average."""
    return series.rolling(window=period, min_periods=period).mean()


def bollinger_bands(
    series: pd.Series, period: int = 20, std_dev: float = 2.0
) -> tuple[pd.Series, pd.Series, pd.Series]:
    """Bollinger Bands: (upper, middle, lower)."""
    middle = moving_average(series, period)
    std = series.rolling(window=period, min_periods=period).std()
    upper = middle + std_dev * std
    lower = middle - std_dev * std
    return upper, middle, lower


def bb_width(
    series: pd.Series, period: int = 20, std_dev: float = 2.0
) -> pd.Series:
    """Bollinger Band Width (normalized)."""
    upper, middle, lower = bollinger_bands(series, period, std_dev)
    return (upper - lower) / middle


def rsi(series: pd.Series, period: int = 14) -> pd.Series:
    """Relative Strength Index."""
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period).mean()
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))


def add_indicators(
    df: pd.DataFrame,
    ma_short: int = 5,
    ma_long: int = 20,
    extra_ma_periods: list[int] | None = None,
    include_rsi: bool = False,
    rsi_period: int = 14,
) -> pd.DataFrame:
    """Add all technical indicators to a candle DataFrame."""
    df = df.copy()
    df["ma_short"] = moving_average(df["close"], ma_short)
    df["ma_long"] = moving_average(df["close"], ma_long)
    upper, middle, lower = bollinger_bands(df["close"])
    df["bb_upper"] = upper
    df["bb_middle"] = middle
    df["bb_lower"] = lower
    df["bb_width"] = bb_width(df["close"])
    for p in extra_ma_periods or []:
        df[f"ma{p}"] = moving_average(df["close"], p)
    if include_rsi:
        df["rsi"] = rsi(df["close"], rsi_period)
    return df
