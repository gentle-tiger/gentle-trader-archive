from __future__ import annotations

import logging
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from itertools import product

import pandas as pd

from app.backtest.engine import BacktestEngine

logger = logging.getLogger(__name__)


@dataclass
class OptimizationResult:
    ma_short: int
    ma_long: int
    total_return_pct: float
    max_drawdown_pct: float
    win_rate: float
    sharpe_ratio: float
    total_trades: int


def _run_single(args: tuple) -> dict:
    """Worker function for process pool."""
    df_dict, ma_short, ma_long, kwargs = args
    df = pd.DataFrame(df_dict)
    if "open_time" in df.columns:
        df["open_time"] = pd.to_datetime(df["open_time"])
    engine = BacktestEngine(ma_short=ma_short, ma_long=ma_long, **kwargs)
    result = engine.run(df)
    return {
        "ma_short": ma_short,
        "ma_long": ma_long,
        "total_return_pct": result.total_return_pct,
        "max_drawdown_pct": result.max_drawdown_pct,
        "win_rate": result.win_rate,
        "sharpe_ratio": result.sharpe_ratio,
        "total_trades": result.total_trades,
    }


def grid_search(
    df: pd.DataFrame,
    short_range: list[int] | None = None,
    long_range: list[int] | None = None,
    max_workers: int = 4,
    **kwargs,
) -> list[OptimizationResult]:
    """Run grid search over MA parameter combinations."""
    if df is None or df.empty:
        logger.warning("Grid search called with empty DataFrame")
        return []

    short_range = short_range or [3, 5, 7, 10]
    long_range = long_range or [15, 20, 30, 50, 60]

    combos = [
        (ma_s, ma_l)
        for ma_s, ma_l in product(short_range, long_range)
        if ma_s < ma_l and ma_l < len(df)
    ]

    if not combos:
        logger.warning(
            "No valid MA combinations for data length %d", len(df)
        )
        return []

    df_for_dict = df.copy()
    if "open_time" in df_for_dict.columns:
        df_for_dict["open_time"] = pd.to_datetime(df_for_dict["open_time"]).astype(str)
    df_dict = df_for_dict.to_dict(orient="list")
    tasks = [(df_dict, ma_s, ma_l, kwargs) for ma_s, ma_l in combos]

    results: list[OptimizationResult] = []

    try:
        with ProcessPoolExecutor(max_workers=max_workers) as executor:
            for raw in executor.map(_run_single, tasks):
                results.append(OptimizationResult(**raw))
    except Exception:
        logger.exception("Process pool failed, falling back to sequential execution")
        for task in tasks:
            try:
                raw = _run_single(task)
                results.append(OptimizationResult(**raw))
            except Exception:
                logger.exception(
                    "Single run failed for MA %d/%d", task[1], task[2]
                )

    results.sort(key=lambda r: r.sharpe_ratio, reverse=True)
    if results:
        logger.info(
            "Grid search done: %d combos, best sharpe=%.2f (MA %d/%d)",
            len(results),
            results[0].sharpe_ratio,
            results[0].ma_short,
            results[0].ma_long,
        )
    else:
        logger.info("Grid search done: 0 valid results")
    return results
