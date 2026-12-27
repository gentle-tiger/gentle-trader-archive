from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Float, Index, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class TfBreakdownEvent(Base):
    """Multi-timeframe MA breakdown/bounce event record."""

    __tablename__ = "tf_breakdown_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    ticker: Mapped[str] = mapped_column(String(20), nullable=False)
    mode: Mapped[str] = mapped_column(String(10), nullable=False)
    source: Mapped[str] = mapped_column(String(10), nullable=False)
    trigger_tf: Mapped[str] = mapped_column(String(10), nullable=False)
    event_type: Mapped[str] = mapped_column(String(30), nullable=False)
    event_subtype: Mapped[str | None] = mapped_column(String(30), nullable=True)
    price: Mapped[float] = mapped_column(Float, nullable=False)
    ma_short_val: Mapped[float | None] = mapped_column(Float, nullable=True)
    ma_long_val: Mapped[float | None] = mapped_column(Float, nullable=True)
    price_vs_ma_short_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    price_vs_ma_long_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    tf_status_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    bounce_tf: Mapped[str | None] = mapped_column(String(10), nullable=True)
    break_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    hold_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    memo: Mapped[str | None] = mapped_column(Text, nullable=True)
    event_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    __table_args__ = (
        Index("ix_tfbe_mode_created", "mode", "created_at"),
        Index("ix_tfbe_ticker_created", "ticker", "created_at"),
    )
