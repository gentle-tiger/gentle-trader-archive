from __future__ import annotations

from pydantic import BaseModel


class TradingStatusResponse(BaseModel):
    is_running: bool
    mode: str
    uptime_seconds: float | None = None
    last_signal: str | None = None
    current_price: float | None = None


class TradingModeRequest(BaseModel):
    mode: str
