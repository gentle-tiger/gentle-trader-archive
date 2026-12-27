from __future__ import annotations

import math

import numpy as np


def calculate_mdd(equity_curve: list[float]) -> float:
    """Calculate Maximum Drawdown (%) from equity curve."""
    if not equity_curve:
        return 0.0
    arr = np.array(equity_curve)
    peak = np.maximum.accumulate(arr)
    drawdown = (arr - peak) / peak * 100
    return float(np.min(drawdown))


def calculate_sharpe(
    equity_curve: list[float],
    initial_capital: float,
    risk_free_rate: float = 0.035,
    periods_per_year: int = 252,
) -> float:
    """Calculate annualized Sharpe ratio from equity curve."""
    if len(equity_curve) < 2:
        return 0.0

    arr = np.array(equity_curve)
    returns = np.diff(arr) / arr[:-1]

    if len(returns) == 0 or np.std(returns) == 0:
        return 0.0

    daily_rf = risk_free_rate / periods_per_year
    excess = returns - daily_rf
    sharpe = np.mean(excess) / np.std(excess) * math.sqrt(periods_per_year)
    return float(sharpe)


def calculate_win_rate(
    sell_trades: list,
) -> tuple[float, int, int]:
    """Calculate win rate from sell trades (trades with pnl attribute)."""
    if not sell_trades:
        return 0.0, 0, 0
    wins = sum(1 for t in sell_trades if t.pnl > 0)
    losses = len(sell_trades) - wins
    rate = wins / len(sell_trades) * 100
    return rate, wins, losses


def calculate_cagr(
    initial: float, final: float, days: int
) -> float:
    """Calculate Compound Annual Growth Rate."""
    if initial <= 0 or days <= 0:
        return 0.0
    years = days / 365.25
    return (pow(final / initial, 1 / years) - 1) * 100
