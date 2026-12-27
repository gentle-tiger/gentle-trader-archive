import pandas as pd

from app.strategy.indicators import moving_average, bollinger_bands, bb_width, add_indicators


def _make_df(prices: list[float]) -> pd.DataFrame:
    return pd.DataFrame({
        "open_time": pd.date_range("2024-01-01", periods=len(prices), freq="D"),
        "open": prices,
        "high": [p * 1.01 for p in prices],
        "low": [p * 0.99 for p in prices],
        "close": prices,
        "volume": [1000] * len(prices),
    })


def test_moving_average_basic():
    series = pd.Series([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], dtype=float)
    ma = moving_average(series, 3)
    assert pd.isna(ma.iloc[0])
    assert pd.isna(ma.iloc[1])
    assert ma.iloc[2] == 2.0  # (1+2+3)/3
    assert ma.iloc[9] == 9.0  # (8+9+10)/3


def test_bollinger_bands():
    prices = list(range(1, 31))
    series = pd.Series(prices, dtype=float)
    upper, middle, lower = bollinger_bands(series, period=5, std_dev=2.0)
    assert not pd.isna(middle.iloc[4])
    assert middle.iloc[4] == 3.0  # (1+2+3+4+5)/5
    assert upper.iloc[4] > middle.iloc[4]
    assert lower.iloc[4] < middle.iloc[4]


def test_bb_width():
    prices = [100.0] * 20 + [110.0, 90.0, 105.0, 95.0, 100.0]
    series = pd.Series(prices, dtype=float)
    width = bb_width(series, period=20, std_dev=2.0)
    assert pd.isna(width.iloc[18])
    assert abs(width.iloc[19]) < 0.001


def test_add_indicators():
    prices = [100 + i * 0.5 for i in range(50)]
    df = _make_df(prices)
    result = add_indicators(df, ma_short=5, ma_long=20)
    assert "ma_short" in result.columns
    assert "ma_long" in result.columns
    assert "bb_upper" in result.columns
    assert "bb_middle" in result.columns
    assert "bb_lower" in result.columns
    assert "bb_width" in result.columns
    assert not pd.isna(result["ma_short"].iloc[-1])
    assert not pd.isna(result["ma_long"].iloc[-1])
