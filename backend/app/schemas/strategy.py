from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, computed_field


class StrategyCreate(BaseModel):
    name: str
    description: str = ""
    mode: str
    strategy_type: str
    params: dict[str, Any] | None = None
    stock_id: int | None = None


class StrategyUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    params: dict[str, Any] | None = None


class StrategyResponse(BaseModel):
    id: int
    stock_id: int | None = None
    name: str
    description: str
    mode: str
    status: str
    strategy_type: str
    params: dict[str, Any] | None
    activated_at: datetime | None
    created_at: datetime
    updated_at: datetime

    @computed_field  # type: ignore[prop-decorator]
    @property
    def days_active(self) -> int | None:
        if self.activated_at is None:
            return None
        now = datetime.now(timezone.utc)
        activated = self.activated_at.replace(tzinfo=timezone.utc) if self.activated_at.tzinfo is None else self.activated_at
        delta = now - activated
        return max(delta.days, 0)

    model_config = {"from_attributes": True}


class StrategyListResponse(BaseModel):
    total: int
    items: list[StrategyResponse]
