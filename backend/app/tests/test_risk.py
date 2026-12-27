from app.strategy.risk import RiskManager


def test_check_cash_reserve():
    rm = RiskManager(cash_reserve_pct=30.0)
    assert rm.check_cash_reserve(400_000, 1_000_000) is True
    assert rm.check_cash_reserve(200_000, 1_000_000) is False
    assert rm.check_cash_reserve(300_000, 1_000_000) is True


def test_check_duplicate_order():
    rm = RiskManager()
    key1 = "BUY-000660-100000-10-abc"
    assert rm.check_duplicate_order(key1) is True
    assert rm.check_duplicate_order(key1) is False  # duplicate
    key2 = "BUY-000660-100000-10-def"
    assert rm.check_duplicate_order(key2) is True
