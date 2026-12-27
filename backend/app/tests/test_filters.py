import pandas as pd

from app.strategy.filters import is_sideways, sideways_filter, multi_timeframe_filter, get_trend


def test_is_sideways_below_threshold():
    assert is_sideways(0.03, threshold=0.04) is True


def test_is_sideways_above_threshold():
    assert is_sideways(0.05, threshold=0.04) is False


def test_is_sideways_nan():
    assert is_sideways(float("nan"), threshold=0.04) is False


def test_sideways_filter_vectorized():
    df = pd.DataFrame({
        "bb_width": [0.01, 0.02, 0.05, 0.03, float("nan"), 0.06, 0.01],
    })
    result = sideways_filter(df, threshold=0.04)
    assert "is_sideways" in result.columns
    assert "sideways_streak" in result.columns
    expected = [True, True, False, True, False, False, True]
    assert list(result["is_sideways"]) == expected


def test_sideways_streak_counts():
    df = pd.DataFrame({
        "bb_width": [0.01, 0.02, 0.05, 0.03, 0.03, 0.06],
    })
    result = sideways_filter(df, threshold=0.04)
    assert list(result["sideways_streak"]) == [1, 2, 0, 1, 2, 0]


def test_multi_timeframe_filter_suppresses_sell_in_uptrend():
    assert multi_timeframe_filter("DEAD_CROSS", "UP") == "NONE"


def test_multi_timeframe_filter_suppresses_buy_in_downtrend():
    assert multi_timeframe_filter("GOLDEN_CROSS", "DOWN") == "NONE"


def test_multi_timeframe_filter_passes_through():
    assert multi_timeframe_filter("GOLDEN_CROSS", "UP") == "GOLDEN_CROSS"
    assert multi_timeframe_filter("DEAD_CROSS", "DOWN") == "DEAD_CROSS"
    assert multi_timeframe_filter("TAKE_PROFIT", "UP") == "TAKE_PROFIT"


def test_get_trend_up():
    df = pd.DataFrame({"ma_short": [110.0], "ma_long": [100.0]})
    assert get_trend(df) == "UP"


def test_get_trend_down():
    df = pd.DataFrame({"ma_short": [90.0], "ma_long": [100.0]})
    assert get_trend(df) == "DOWN"


def test_get_trend_empty():
    assert get_trend(pd.DataFrame()) == "NEUTRAL"


def test_get_trend_nan():
    df = pd.DataFrame({"ma_short": [float("nan")], "ma_long": [100.0]})
    assert get_trend(df) == "NEUTRAL"
