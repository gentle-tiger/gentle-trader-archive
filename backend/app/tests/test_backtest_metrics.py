from app.backtest.metrics import calculate_mdd, calculate_sharpe, calculate_cagr


def test_calculate_mdd():
    equity = [100, 105, 110, 100, 90, 80, 85, 95, 100, 110]
    mdd = calculate_mdd(equity)
    assert mdd < -27
    assert mdd > -28


def test_calculate_mdd_no_drawdown():
    equity = [100, 101, 102, 103, 104]
    mdd = calculate_mdd(equity)
    assert mdd == 0.0


def test_calculate_sharpe():
    equity = [100 + i for i in range(252)]
    sharpe = calculate_sharpe(equity, 100)
    assert sharpe > 0


def test_calculate_cagr():
    cagr = calculate_cagr(1000, 2000, 365)  # doubled in 1 year
    assert abs(cagr - 100.0) < 1.0

    cagr_0 = calculate_cagr(0, 2000, 365)
    assert cagr_0 == 0.0
