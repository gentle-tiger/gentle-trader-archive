from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class TfBreakdownEventResponse(BaseModel):
    id: int
    ticker: str
    mode: str
    source: str
    trigger_tf: str
    event_type: str
    event_subtype: str | None
    price: float
    ma_short_val: float | None
    ma_long_val: float | None
    price_vs_ma_short_pct: float | None
    price_vs_ma_long_pct: float | None
    tf_status_json: dict | None
    bounce_tf: str | None
    break_count: int
    hold_count: int
    memo: str | None
    event_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class TfBreakdownEventListResponse(BaseModel):
    total: int
    items: list[TfBreakdownEventResponse]
