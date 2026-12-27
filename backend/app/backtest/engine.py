from __future__ import annotations

import logging
from dataclasses import dataclass, field

import pandas as pd

from app.strategy.indicators import add_indicators
from app.strategy.signals import detect_cross, generate_signal, SignalType

logger = logging.getLogger(__name__)


@dataclass
class BacktestTrade:
    date: str
    type: str
    price: float
    quantity: int
    commission: float
    tax: float
    pnl: float = 0.0


@dataclass
class BacktestResult:
    initial_capital: float
    final_capital: float
    total_return_pct: float
    max_drawdown_pct: float
    total_trades: int
    win_trades: int
    lose_trades: int
    win_rate: float
    sharpe_ratio: float
    trades: list[BacktestTrade] = field(default_factory=list)
    equity_curve: list[float] = field(default_factory=list)


class BacktestEngine:
    """Simulates trading strategy on historical candle data."""

    def __init__(
        self,
        initial_capital: float = 10_000_000,
        ma_short: int = 5,
        ma_long: int = 20,
        take_profit_pct: float = 3.0,
        stop_loss_pct: float = -5.0,
        commission_rate: float = 0.00015,
        tax_rate: float = 0.0018,
        max_add_buys: int = 3,
    ):
        self.initial_capital = initial_capital
        self.ma_short = ma_short
        self.ma_long = ma_long
        self.take_profit_pct = take_profit_pct
        self.stop_loss_pct = stop_loss_pct
        self.commission_rate = commission_rate
        self.tax_rate = tax_rate
        self.max_add_buys = max_add_buys

    def _empty_result(self) -> BacktestResult:
        """Return a neutral result when backtest cannot be run."""
        return BacktestResult(
            initial_capital=self.initial_capital,
            final_capital=self.initial_capital,
            total_return_pct=0.0,
            max_drawdown_pct=0.0,
            total_trades=0,
            win_trades=0,
            lose_trades=0,
            win_rate=0.0,
            sharpe_ratio=0.0,
        )

    MIN_CANDLES = 30

    def run(self, df: pd.DataFrame) -> BacktestResult:
        """Run backtest on candle DataFrame with OHLCV columns."""
        if df is None or df.empty:
            return self._empty_result()

        required_cols = {"open_time", "open", "high", "low", "close", "volume"}
        missing = required_cols - set(df.columns)
        if missing:
            logger.error("Missing required columns: %s", missing)
            return self._empty_result()

        if len(df) < max(self.MIN_CANDLES, self.ma_long + 1):
            logger.warning(
                "Insufficient candles: %d (need at least %d)",
                len(df),
                max(self.MIN_CANDLES, self.ma_long + 1),
            )
            return self._empty_result()

        df = df.copy()
        df["open_time"] = pd.to_datetime(df["open_time"])
        df = df.sort_values("open_time").reset_index(drop=True)
        df.index = pd.DatetimeIndex(df["open_time"])

        df = add_indicators(df, self.ma_short, self.ma_long)
        df = detect_cross(df)

        cash = self.initial_capital
        position_qty = 0
        avg_price = 0.0
        add_buy_count = 0
        trades: list[BacktestTrade] = []
        equity_curve: list[float] = []

        for i, row in df.iterrows():
            price = row["close"]

            if pd.isna(row.get("ma_short")) or pd.isna(row.get("ma_long")):
                equity_curve.append(cash + position_qty * price)
                continue

            signal = generate_signal(
                row,
                position_qty=position_qty,
                avg_price=avg_price,
                add_buy_count=add_buy_count,
                take_profit_pct=self.take_profit_pct,
                stop_loss_pct=self.stop_loss_pct,
                max_add_buys=self.max_add_buys,
            )

            date_str = str(row.get("open_time", ""))[:10]

            if signal == SignalType.GOLDEN_CROSS and position_qty == 0:
                buy_amount = cash * 0.2
                qty = int(buy_amount // price)
                if qty > 0:
                    cost = qty * price
                    comm = cost * self.commission_rate
                    cash -= cost + comm
                    position_qty = qty
                    avg_price = price
                    add_buy_count = 0
                    trades.append(BacktestTrade(date_str, "BUY", price, qty, comm, 0))

            elif signal == SignalType.ADD_BUY and position_qty > 0:
                ratios = [0.2, 0.3, 0.5]
                ratio = ratios[min(add_buy_count, len(ratios) - 1)]
                buy_amount = cash * ratio
                qty = int(buy_amount // price)
                if qty > 0:
                    cost = qty * price
                    comm = cost * self.commission_rate
                    cash -= cost + comm
                    total_cost = position_qty * avg_price + qty * price
                    position_qty += qty
                    avg_price = total_cost / position_qty
                    add_buy_count += 1
                    trades.append(BacktestTrade(date_str, "BUY", price, qty, comm, 0))

            elif signal in (
                SignalType.TAKE_PROFIT,
                SignalType.DEAD_CROSS,
                SignalType.STOP_LOSS,
            ) and position_qty > 0:
                revenue = position_qty * price
                comm = revenue * self.commission_rate
                tax = revenue * self.tax_rate
                pnl = revenue - (position_qty * avg_price) - comm - tax
                cash += revenue - comm - tax
                trades.append(
                    BacktestTrade(date_str, "SELL", price, position_qty, comm, tax, pnl)
                )
                position_qty = 0
                avg_price = 0.0
                add_buy_count = 0

            equity = cash + position_qty * price
            equity_curve.append(equity)

        if position_qty > 0 and len(df) > 0:
            last_price = df.iloc[-1]["close"]
            revenue = position_qty * last_price
            comm = revenue * self.commission_rate
            tax = revenue * self.tax_rate
            pnl = revenue - (position_qty * avg_price) - comm - tax
            cash += revenue - comm - tax
            trades.append(
                BacktestTrade(str(df.iloc[-1].get("open_time", ""))[:10], "SELL", last_price, position_qty, comm, tax, pnl)
            )

        final_capital = cash
        total_return = (final_capital - self.initial_capital) / self.initial_capital * 100

        from app.backtest.metrics import calculate_mdd, calculate_sharpe, calculate_win_rate

        mdd = calculate_mdd(equity_curve) if equity_curve else 0
        sell_trades = [t for t in trades if t.type == "SELL"]
        win_rate, wins, losses = calculate_win_rate(sell_trades)
        sharpe = calculate_sharpe(equity_curve, self.initial_capital)

        return BacktestResult(
            initial_capital=self.initial_capital,
            final_capital=round(final_capital, 0),
            total_return_pct=round(total_return, 2),
            max_drawdown_pct=round(mdd, 2),
            total_trades=len(sell_trades),
            win_trades=wins,
            lose_trades=losses,
            win_rate=round(win_rate, 2),
            sharpe_ratio=round(sharpe, 2),
            trades=trades,
            equity_curve=equity_curve,
        )
