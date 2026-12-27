from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, String, Text, Integer, Float, Boolean, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ApiLog(Base):
    """Log every KIS API call with request/response summary."""

    __tablename__ = "api_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    method: Mapped[str] = mapped_column(String(10), nullable=False)
    path: Mapped[str] = mapped_column(String(300), nullable=False)
    tr_id: Mapped[str | None] = mapped_column(String(30), nullable=True)
    status_code: Mapped[int] = mapped_column(Integer, nullable=False)
    success: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    duration_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    category: Mapped[str] = mapped_column(
        String(20), nullable=False, default="etc", server_default="etc"
    )
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    error_msg: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
