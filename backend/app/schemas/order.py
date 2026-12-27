from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class OrderCreate(BaseModel):
    ticker: str
    order_type: str
    price: float
    quantity: int


class OrderResponse(BaseModel):
    id: int
    stock_id: int
    mode: str
    order_type: str
    price: float
    quantity: int
    filled_quantity: int
    status: str
    kis_order_no: str | None = None
    idempotency_key: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
