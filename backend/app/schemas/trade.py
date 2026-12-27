from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class TradeResponse(BaseModel):
    id: int
    order_id: int
    stock_id: int
    mode: str
    trade_type: str
    price: float
    quantity: int
    commission: float
    tax: float
    realized_pnl: float
    strategy_name: str | None = None
    reason: str | None = None
    executed_at: datetime

    model_config = {"from_attributes": True}


class TradeSummaryResponse(BaseModel):
    total_trades: int
    total_pnl: float
    total_commission: float
    total_tax: float


class DailyPnlItem(BaseModel):
    date: str
    trades: int
    pnl: float
    commission: float
    tax: float
    volume: float


class DailyPnlResponse(BaseModel):
    daily: list[DailyPnlItem]
    cumulative_pnl: float
    cumulative_commission: float
    cumulative_tax: float
    net_profit: float
