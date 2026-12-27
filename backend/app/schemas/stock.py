from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class StockCreate(BaseModel):
    ticker: str
    name: str
    market: str = "KRX"
    category: str | None = None


class StockResponse(BaseModel):
    id: int
    ticker: str
    name: str
    market: str
    category: str | None = None
    is_active: bool
    trading_enabled: bool
    allocation_pct: float
    created_at: datetime

    model_config = {"from_attributes": True}
