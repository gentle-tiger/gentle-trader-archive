from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class StrategyEvalLog(Base):
    """Persisted log of every strategy evaluation (every 10s cycle)."""

    __tablename__ = "strategy_eval_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    stock_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("stocks.id"), nullable=True
    )
    ticker: Mapped[str] = mapped_column(String(20), nullable=False, default="000660")
    mode: Mapped[str] = mapped_column(String(10), nullable=False)
    strategy_name: Mapped[str] = mapped_column(String(100), nullable=False)
    signal: Mapped[str] = mapped_column(String(10), nullable=False)
    reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    price: Mapped[int] = mapped_column(Integer, nullable=False)
    position_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    pnl_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    available_cash: Mapped[float | None] = mapped_column(Float, nullable=True)
    volume_surge: Mapped[bool | None] = mapped_column(nullable=True, default=False)
    mtf_summary: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    metadata_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(String(50), nullable=True)
    evaluated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
