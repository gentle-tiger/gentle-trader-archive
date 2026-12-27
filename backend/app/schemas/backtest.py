from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class BacktestCreate(BaseModel):
    name: str
    ticker: str
    timeframe: str = "1d"
    start_date: str  # YYYY-MM-DD
    end_date: str
    initial_capital: float = 10_000_000
    ma_short: int = 5
    ma_long: int = 20
    take_profit_pct: float = 3.0
    stop_loss_pct: float = -5.0
    commission_rate: float = 0.00015
    tax_rate: float = 0.0018


class BacktestResponse(BaseModel):
    id: int
    name: str
    params: dict
    results: dict | None = None
    status: str
    error_message: str | None = None
    created_at: datetime
    completed_at: datetime | None = None

    model_config = {"from_attributes": True}
