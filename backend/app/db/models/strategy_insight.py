from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Date, DateTime, Float, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class StrategyInsight(Base):
    """Daily strategy insight: tracks what was missed, what worked, and hypotheses."""

    __tablename__ = "strategy_insights"

    id: Mapped[int] = mapped_column(primary_key=True)
    stock_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("stocks.id"), nullable=True
    )
    ticker: Mapped[str] = mapped_column(String(20), nullable=False, default="000660")
    mode: Mapped[str] = mapped_column(String(10), nullable=False)
    trade_date: Mapped[date] = mapped_column(Date, nullable=False)

    insight_type: Mapped[str] = mapped_column(
        String(20), nullable=False
    )  # MISSED_BUY, EARLY_EXIT, LATE_ENTRY, GOOD_CALL, PARAM_TUNE

    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    day_summary: Mapped[dict | None] = mapped_column(
        JSONB, nullable=True
    )  # {open, high, low, close, volume, range_pct}

    actual_trades: Mapped[list | None] = mapped_column(
        JSONB, nullable=True
    )

    ideal_scenario: Mapped[dict | None] = mapped_column(
        JSONB, nullable=True
    )  # {entry_price, exit_price, qty, pnl, reasoning}

    gap_amount: Mapped[float | None] = mapped_column(Float, nullable=True)

    hypothesis: Mapped[str | None] = mapped_column(Text, nullable=True)
    expected_outcome: Mapped[dict | None] = mapped_column(
        JSONB, nullable=True
    )  # {param_name, old_value, new_value, expected_pnl_diff}

    validation_status: Mapped[str] = mapped_column(
        String(15), nullable=False, default="PENDING"
    )  # PENDING / OBSERVING / VALIDATED / INVALIDATED / REVERTED
    validation_result: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    validated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    validate_after: Mapped[date | None] = mapped_column(Date, nullable=True)

    ai_review: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_review_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    conclusion: Mapped[str | None] = mapped_column(Text, nullable=True)
    conclusion_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    confidence: Mapped[int] = mapped_column(Integer, nullable=False, default=50)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    __table_args__ = (
        Index("ix_si_trade_date", "trade_date"),
        Index("ix_si_mode_type", "mode", "insight_type"),
        Index("ix_si_validation", "validation_status", "validate_after"),
    )
