from __future__ import annotations

from datetime import datetime

from sqlalchemy import Float, String, Boolean, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Stock(Base):
    __tablename__ = "stocks"

    id: Mapped[int] = mapped_column(primary_key=True)
    ticker: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    market: Mapped[str] = mapped_column(String(10), nullable=False, default="KRX")
    category: Mapped[str | None] = mapped_column(String(30), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    trading_enabled: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true"
    )
    allocation_pct: Mapped[float] = mapped_column(
        Float, default=0, server_default="0"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    candles = relationship("Candle", back_populates="stock", lazy="selectin")
    positions = relationship("Position", back_populates="stock", lazy="selectin")
    orders = relationship("Order", back_populates="stock", lazy="selectin")
    strategies = relationship("Strategy", back_populates="stock", lazy="selectin")
