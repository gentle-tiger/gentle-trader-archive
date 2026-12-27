import pandas as pd

from app.strategy.indicators import add_indicators
from app.strategy.signals import (
    SignalType,
    detect_cross,
    check_take_profit,
    check_stop_loss,
    check_add_buy,
    generate_signal,
    multi_timeframe_aware_signal,
)


def test_check_take_profit():
    assert check_take_profit(103.0, 100.0, 3.0) is True
    assert check_take_profit(102.9, 100.0, 3.0) is False
    assert check_take_profit(100.0, 0.0, 3.0) is False


def test_check_stop_loss():
    assert check_stop_loss(95.0, 100.0, -5.0) is True
    assert check_stop_loss(95.1, 100.0, -5.0) is False


def test_check_add_buy():
    assert check_add_buy(97.0, 100.0, 0, max_add_buys=3, drop_pct_per_step=-3.0) is True
    assert check_add_buy(97.1, 100.0, 0, max_add_buys=3, drop_pct_per_step=-3.0) is False
    assert check_add_buy(94.0, 100.0, 1, max_add_buys=3, drop_pct_per_step=-3.0) is True
    assert check_add_buy(90.0, 100.0, 3, max_add_buys=3) is False


def test_detect_cross():
    data = {
        "open_time": pd.date_range("2024-01-01", periods=10, freq="D"),
        "close": [100, 101, 102, 103, 104, 103, 102, 101, 100, 99],
        "open": [100] * 10,
        "high": [105] * 10,
        "low": [95] * 10,
        "volume": [1000] * 10,
    }
    df = pd.DataFrame(data)
    df = add_indicators(df, ma_short=2, ma_long=3)
    result = detect_cross(df)
    assert "cross_signal" in result.columns
    signals = result["cross_signal"].unique()
    assert SignalType.NONE.value in signals


def test_generate_signal_no_position():
    row = pd.Series({
        "close": 100.0,
        "cross_signal": SignalType.GOLDEN_CROSS.value,
        "ma_short": 101.0,
        "ma_long": 100.0,
    })
    sig = generate_signal(row, position_qty=0)
    assert sig == SignalType.GOLDEN_CROSS


def test_generate_signal_take_profit():
    row = pd.Series({
        "close": 103.5,
        "cross_signal": SignalType.NONE.value,
    })
    sig = generate_signal(row, position_qty=10, avg_price=100.0, take_profit_pct=3.0)
    assert sig == SignalType.TAKE_PROFIT


def test_generate_signal_dead_cross():
    row = pd.Series({
        "close": 100.0,
        "cross_signal": SignalType.DEAD_CROSS.value,
    })
    sig = generate_signal(row, position_qty=10, avg_price=100.0)
    assert sig == SignalType.DEAD_CROSS


def _make_higher_tf_df(trend: str) -> pd.DataFrame:
    """Create a minimal higher-timeframe DataFrame with a clear trend."""
    if trend == "UP":
        return pd.DataFrame({"ma_short": [110.0], "ma_long": [100.0]})
    elif trend == "DOWN":
        return pd.DataFrame({"ma_short": [90.0], "ma_long": [100.0]})
    else:
        return pd.DataFrame()


def test_mtf_signal_suppresses_buy_in_downtrend():
    """Golden cross on lower TF should be suppressed when higher TF is DOWN."""
    row = pd.Series({
        "close": 100.0,
        "cross_signal": SignalType.GOLDEN_CROSS.value,
        "bb_width": 0.10,  # not sideways
        "ma_short": 101.0,
        "ma_long": 100.0,
    })
    higher_df = _make_higher_tf_df("DOWN")
    sig = multi_timeframe_aware_signal(row, higher_df, position_qty=0)
    assert sig == SignalType.NONE


def test_mtf_signal_allows_buy_in_uptrend():
    """Golden cross on lower TF should proceed when higher TF is UP."""
    row = pd.Series({
        "close": 100.0,
        "cross_signal": SignalType.GOLDEN_CROSS.value,
        "bb_width": 0.10,
        "ma_short": 101.0,
        "ma_long": 100.0,
    })
    higher_df = _make_higher_tf_df("UP")
    sig = multi_timeframe_aware_signal(row, higher_df, position_qty=0)
    assert sig == SignalType.GOLDEN_CROSS


def test_mtf_signal_suppresses_buy_during_squeeze():
    """Golden cross should be suppressed during BB squeeze (sideways)."""
    row = pd.Series({
        "close": 100.0,
        "cross_signal": SignalType.GOLDEN_CROSS.value,
        "bb_width": 0.02,  # below default 0.04 threshold
        "ma_short": 101.0,
        "ma_long": 100.0,
    })
    higher_df = _make_higher_tf_df("UP")
    sig = multi_timeframe_aware_signal(row, higher_df, position_qty=0)
    assert sig == SignalType.NONE


def test_mtf_signal_take_profit_always_fires():
    """Take-profit signal should bypass both filters."""
    row = pd.Series({
        "close": 104.0,
        "cross_signal": SignalType.NONE.value,
        "bb_width": 0.02,  # squeeze active
    })
    higher_df = _make_higher_tf_df("DOWN")
    sig = multi_timeframe_aware_signal(
        row, higher_df, position_qty=10, avg_price=100.0, take_profit_pct=3.0
    )
    assert sig == SignalType.TAKE_PROFIT


def test_mtf_signal_stop_loss_always_fires():
    """Stop-loss signal should bypass both filters."""
    row = pd.Series({
        "close": 94.0,
        "cross_signal": SignalType.NONE.value,
        "bb_width": 0.02,
    })
    higher_df = _make_higher_tf_df("UP")
    sig = multi_timeframe_aware_signal(
        row, higher_df, position_qty=10, avg_price=100.0, stop_loss_pct=-5.0
    )
    assert sig == SignalType.STOP_LOSS
