from __future__ import annotations

from datetime import date

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.daily_limit import DailyLimit


async def get_daily_limit(
    db: AsyncSession, mode: str, trade_date: date
) -> DailyLimit | None:
    stmt = select(DailyLimit).where(
        and_(DailyLimit.mode == mode, DailyLimit.trade_date == trade_date)
    )
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def add_buy_amount(
    db: AsyncSession, mode: str, trade_date: date, amount: float, max_amount: float = 500000.0
) -> DailyLimit:
    limit = await get_daily_limit(db, mode, trade_date)
    if limit:
        limit.total_buy_amount += amount
    else:
        limit = DailyLimit(
            mode=mode,
            trade_date=trade_date,
            total_buy_amount=amount,
            max_buy_amount=max_amount,
        )
        db.add(limit)
    await db.flush()
    return limit


async def can_buy(
    db: AsyncSession, mode: str, trade_date: date, amount: float
) -> bool:
    """Check if buy amount is within daily limit."""
    limit = await get_daily_limit(db, mode, trade_date)
    if not limit:
        # but since we don't know the max here, allow (caller should set
        return True
    remaining = limit.max_buy_amount - limit.total_buy_amount
    if remaining >= amount:
        return True
    if limit.total_buy_amount == 0 and remaining > 0:
        return True
    return False
