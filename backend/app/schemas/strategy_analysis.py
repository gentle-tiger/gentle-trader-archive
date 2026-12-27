from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel


class StrategyAnalysisResponse(BaseModel):
    id: int
    strategy_id: int
    analysis_type: str
    timeframe: str
    ticker: str
    data: dict[str, Any] | None
    summary: str | None
    status: str
    error_message: str | None
    created_at: datetime
    completed_at: datetime | None

    model_config = {"from_attributes": True}


class StrategyAnalysisListResponse(BaseModel):
    total: int
    items: list[StrategyAnalysisResponse]
