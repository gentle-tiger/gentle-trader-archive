from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class PositionResponse(BaseModel):
    id: int
    stock_id: int
    mode: str
    quantity: int
    avg_price: float
    add_buy_count: int
    unrealized_pnl: float
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
