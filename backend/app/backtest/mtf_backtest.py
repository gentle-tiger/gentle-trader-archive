"""Multi-timeframe backtest analysis."""
from __future__ import annotations

import logging

import pandas as pd

from app.strategy.indicators import add_indicators
from app.strategy.mtf_analyzer import MtfAnalyzer, MtfEvent, TIMEFRAMES

logger = logging.getLogger(__name__)

_RESAMPLE_MAP = {
    "5m": "5min",
    "10m": "10min",
    "15m": "15min",
    "30m": "30min",
    "60m": "60min",
}


def resample_to_timeframe(df_5m: pd.DataFrame, target_tf: str) -> pd.DataFrame:
    """Resample 5-minute OHLCV data to a higher timeframe."""
    offset = _RESAMPLE_MAP.get(target_tf)
    if offset is None:
        raise ValueError(f"Unknown timeframe: {target_tf}")

    if target_tf == "5m":
        return df_5m.copy()

    resampled = df_5m.resample(offset).agg({
        "open": "first",
        "high": "max",
        "low": "min",
        "close": "last",
        "volume": "sum",
    }).dropna(subset=["open"])

    return resampled


def run_mtf_backtest_analysis(
    df_5m: pd.DataFrame,
    ticker: str = "000660",
    ma_short: int = 5,
    ma_long: int = 20,
    mode: str = "MOCK",
) -> list[MtfEvent]:
    """Run multi-timeframe MA analysis on historical 5-minute data."""
    if df_5m is None or df_5m.empty:
        return []

    df = df_5m.copy()
    df["open_time"] = pd.to_datetime(df["open_time"])
    df = df.sort_values("open_time").reset_index(drop=True)
    df.index = pd.DatetimeIndex(df["open_time"])

    tf_full: dict[str, pd.DataFrame] = {}
    for tf in TIMEFRAMES:
        resampled = resample_to_timeframe(df[["open", "high", "low", "close", "volume"]], tf)
        tf_full[tf] = add_indicators(resampled, ma_short, ma_long)

    analyzer = MtfAnalyzer(ticker=ticker, mode=mode, source="BACKTEST")
    all_events: list[MtfEvent] = []

    for ts in df.index:
        event_time = ts.to_pydatetime() if hasattr(ts, "to_pydatetime") else ts

        tf_slices: dict[str, pd.DataFrame] = {}
        for tf, tf_df in tf_full.items():
            mask = tf_df.index <= ts
            subset = tf_df.loc[mask]
            if not subset.empty and pd.notna(subset.iloc[-1].get("ma_short")):
                tf_slices[tf] = subset

        if len(tf_slices) < 2:
            continue

        events = analyzer.analyze_candle_set(tf_slices, event_time=event_time)
        all_events.extend(events)

    logger.info(
        "MTF backtest for %s: %d events from %d 5m candles",
        ticker, len(all_events), len(df),
    )
    return all_events
