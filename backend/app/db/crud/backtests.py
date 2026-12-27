from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.backtest import Backtest, BacktestStatus


async def get_backtests(db: AsyncSession, limit: int = 50) -> list[Backtest]:
    stmt = select(Backtest).order_by(Backtest.created_at.desc()).limit(limit)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def get_backtest(db: AsyncSession, backtest_id: int) -> Backtest | None:
    stmt = select(Backtest).where(Backtest.id == backtest_id)
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def create_backtest(db: AsyncSession, name: str, params: dict) -> Backtest:
    bt = Backtest(name=name, params=params)
    db.add(bt)
    await db.flush()
    return bt


async def update_backtest(
    db: AsyncSession,
    backtest_id: int,
    status: str,
    results: dict | None = None,
    error_message: str | None = None,
) -> Backtest | None:
    bt = await get_backtest(db, backtest_id)
    if bt:
        bt.status = status
        if results:
            bt.results = results
        if error_message:
            bt.error_message = error_message
        if status in (BacktestStatus.COMPLETED.value, BacktestStatus.FAILED.value):
            bt.completed_at = datetime.now()
        await db.flush()
    return bt


async def delete_backtest(db: AsyncSession, backtest_id: int) -> bool:
    bt = await get_backtest(db, backtest_id)
    if bt:
        await db.delete(bt)
        await db.flush()
        return True
    return False
