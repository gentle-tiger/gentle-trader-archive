from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel


class StrategyInsightResponse(BaseModel):
    id: int
    ticker: str
    mode: str
    trade_date: date
    insight_type: str
    title: str
    description: str | None
    day_summary: dict[str, Any] | None
    actual_trades: list[dict[str, Any]] | None
    ideal_scenario: dict[str, Any] | None
    gap_amount: float | None
    hypothesis: str | None
    expected_outcome: dict[str, Any] | None
    validation_status: str
    validation_result: dict[str, Any] | None
    validated_at: datetime | None
    validate_after: date | None
    ai_review: str | None
    ai_review_at: datetime | None
    conclusion: str | None
    conclusion_at: datetime | None
    confidence: int
    created_at: datetime

    model_config = {"from_attributes": True}


class StrategyInsightCreate(BaseModel):
    ticker: str
    trade_date: date
    insight_type: str
    title: str
    description: str | None = None
    hypothesis: str | None = None
    expected_outcome: dict[str, Any] | None = None
    gap_amount: float | None = None
    confidence: int = 50
    validation_status: str = "PENDING"
    validate_after: date | None = None


class StrategyInsightListResponse(BaseModel):
    total: int
    items: list[StrategyInsightResponse]


class InsightSummaryResponse(BaseModel):
    total: int
    validated: int
    invalidated: int
    observing: int
    reverted: int
    pending: int
    hit_rate: float
    avg_gap: float
    type_distribution: dict[str, int]
