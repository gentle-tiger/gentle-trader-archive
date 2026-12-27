from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class CandleResponse(BaseModel):
    id: int
    stock_id: int
    timeframe: str
    open_time: datetime
    open: float
    high: float
    low: float
    close: float
    volume: int
    foreign_net_buy: int | None = None

    model_config = {"from_attributes": True}


class CandleCollectRequest(BaseModel):
    ticker: str
    timeframe: str = "1d"
    count: int = 100
