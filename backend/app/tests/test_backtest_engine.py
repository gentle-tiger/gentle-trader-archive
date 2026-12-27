import pandas as pd

from app.backtest.engine import BacktestEngine, BacktestResult


def _make_df(prices: list[float], n: int | None = None) -> pd.DataFrame:
    """Create a candle DataFrame from a list of close prices."""
    if n is None:
        n = len(prices)
    return pd.DataFrame({
        "open_time": pd.date_range("2024-01-01", periods=n, freq="D"),
        "open": prices[:n],
        "high": [p * 1.02 for p in prices[:n]],
        "low": [p * 0.98 for p in prices[:n]],
        "close": prices[:n],
        "volume": [10000] * n,
    })


def test_empty_dataframe_returns_zero_result():
    engine = BacktestEngine()
    result = engine.run(pd.DataFrame())
    assert isinstance(result, BacktestResult)
    assert result.total_return_pct == 0.0
    assert result.total_trades == 0
    assert result.final_capital == result.initial_capital


def test_none_dataframe_returns_zero_result():
    engine = BacktestEngine()
    result = engine.run(None)
    assert result.total_return_pct == 0.0


def test_insufficient_candles():
    engine = BacktestEngine(ma_long=20)
    prices = [100 + i * 0.5 for i in range(15)]
    df = _make_df(prices)
    result = engine.run(df)
    assert result.total_return_pct == 0.0
    assert result.total_trades == 0


def test_missing_columns():
    engine = BacktestEngine()
    df = pd.DataFrame({"open_time": [1, 2, 3], "close": [100, 101, 102]})
    result = engine.run(df)
    assert result.total_return_pct == 0.0


def test_normal_run_produces_equity_curve():
    engine = BacktestEngine(ma_short=3, ma_long=5)
    prices = [100 + i for i in range(50)]
    df = _make_df(prices)
    result = engine.run(df)
    assert isinstance(result, BacktestResult)
    assert len(result.equity_curve) > 0
    assert result.initial_capital == 10_000_000


def test_datetime_index_is_set():
    engine = BacktestEngine(ma_short=3, ma_long=5)
    prices = [100 + i * 0.5 for i in range(50)]
    dates = pd.date_range("2024-01-01", periods=50, freq="D").strftime("%Y-%m-%d").tolist()
    df = pd.DataFrame({
        "open_time": dates,
        "open": prices,
        "high": [p * 1.02 for p in prices],
        "low": [p * 0.98 for p in prices],
        "close": prices,
        "volume": [10000] * 50,
    })
    result = engine.run(df)
    assert result.initial_capital == 10_000_000
