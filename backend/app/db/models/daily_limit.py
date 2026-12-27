from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Date, DateTime, Float, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class DailyLimit(Base):
    __tablename__ = "daily_limits"
    __table_args__ = (
        UniqueConstraint("mode", "trade_date", name="uq_daily_limit"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    mode: Mapped[str] = mapped_column(String(10), nullable=False, default="MOCK")
    trade_date: Mapped[date] = mapped_column(Date, nullable=False)
    total_buy_amount: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    max_buy_amount: Mapped[float] = mapped_column(Float, nullable=False, default=500000.0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
