from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class LogResponse(BaseModel):
    id: int
    level: str
    module: str
    message: str
    extra: dict | None = None
    created_at: datetime

    model_config = {"from_attributes": True}
