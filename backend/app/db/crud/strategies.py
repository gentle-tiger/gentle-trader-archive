from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.strategy import Strategy


async def get_strategies(
    db: AsyncSession,
    *,
    mode: str | None = None,
    status: str | None = None,
    stock_id: int | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[Strategy]:
    stmt = (
        select(Strategy)
        .order_by(Strategy.priority.asc(), Strategy.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    if mode:
        stmt = stmt.where(Strategy.mode == mode)
    if status:
        stmt = stmt.where(Strategy.status == status)
    if stock_id is not None:
        stmt = stmt.where(Strategy.stock_id == stock_id)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def get_strategy_count(
    db: AsyncSession,
    *,
    mode: str | None = None,
    status: str | None = None,
) -> int:
    stmt = select(func.count(Strategy.id))
    if mode:
        stmt = stmt.where(Strategy.mode == mode)
    if status:
        stmt = stmt.where(Strategy.status == status)
    result = await db.execute(stmt)
    return result.scalar() or 0


async def get_strategy(db: AsyncSession, strategy_id: int) -> Strategy | None:
    result = await db.execute(select(Strategy).where(Strategy.id == strategy_id))
    return result.scalar_one_or_none()


async def create_strategy(db: AsyncSession, **kwargs) -> Strategy:
    strategy = Strategy(**kwargs)
    db.add(strategy)
    await db.flush()
    await db.refresh(strategy)
    return strategy


async def update_strategy(
    db: AsyncSession, strategy_id: int, **kwargs
) -> Strategy | None:
    strategy = await get_strategy(db, strategy_id)
    if strategy is None:
        return None
    now = datetime.now(timezone.utc)
    for key, value in kwargs.items():
        if value is not None:
            setattr(strategy, key, value)
    strategy.updated_at = now
    await db.flush()
    await db.refresh(strategy)
    return strategy


async def activate_strategy(db: AsyncSession, strategy_id: int) -> Strategy | None:
    strategy = await get_strategy(db, strategy_id)
    if strategy is None:
        return None
    now = datetime.now(timezone.utc)
    strategy.status = "ACTIVE"
    strategy.activated_at = now
    strategy.updated_at = now
    await db.flush()
    await db.refresh(strategy)
    return strategy


async def pause_strategy(db: AsyncSession, strategy_id: int) -> Strategy | None:
    strategy = await get_strategy(db, strategy_id)
    if strategy is None:
        return None
    strategy.status = "PAUSED"
    strategy.updated_at = datetime.now(timezone.utc)
    await db.flush()
    await db.refresh(strategy)
    return strategy


async def delete_strategy(db: AsyncSession, strategy_id: int) -> bool:
    result = await db.execute(
        delete(Strategy).where(Strategy.id == strategy_id)
    )
    await db.flush()
    return result.rowcount > 0
