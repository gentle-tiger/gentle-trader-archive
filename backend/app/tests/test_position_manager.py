from app.strategy.position_manager import PositionManager


def test_initial_buy_amount():
    pm = PositionManager(add_buy_ratios=[20.0, 30.0, 50.0], cash_reserve_pct=30.0)
    assert pm.initial_buy_amount(1_000_000) == 140_000


def test_initial_buy_amount_empty_ratios():
    pm = PositionManager(add_buy_ratios=[], cash_reserve_pct=30.0)
    assert pm.initial_buy_amount(1_000_000) == 0.0


def test_additional_buy_amount():
    pm = PositionManager(add_buy_ratios=[20.0, 30.0, 50.0], cash_reserve_pct=30.0)
    assert pm.additional_buy_amount(1_000_000, 0) == 140_000
    assert pm.additional_buy_amount(1_000_000, 1) == 210_000
    assert pm.additional_buy_amount(1_000_000, 2) == 350_000
    assert pm.additional_buy_amount(1_000_000, 3) == 0.0


def test_additional_buy_respects_max_add_buys():
    pm = PositionManager(add_buy_ratios=[20.0, 30.0, 50.0], max_add_buys=2)
    assert pm.additional_buy_amount(1_000_000, 2) == 0.0


def test_calculate_quantity():
    pm = PositionManager()
    assert pm.calculate_quantity(100_000, 50_000) == 2
    assert pm.calculate_quantity(100_000, 30_000) == 3
    assert pm.calculate_quantity(100_000, 0) == 0


def test_calculate_avg_price():
    pm = PositionManager()
    avg = pm.calculate_avg_price(10, 100.0, 5, 90.0)
    assert abs(avg - 96.667) < 0.01


def test_calculate_avg_price_zero_qty():
    pm = PositionManager()
    assert pm.calculate_avg_price(0, 0.0, 0, 100.0) == 0.0


def test_take_profit_price_default():
    pm = PositionManager(take_profit_pct=3.0)
    assert pm.take_profit_price(100.0) == 103.0


def test_take_profit_price_override():
    pm = PositionManager(take_profit_pct=3.0)
    assert pm.take_profit_price(100.0, pct=5.0) == 105.0
