from __future__ import annotations


from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.strategy_analysis import StrategyAnalysis


async def get_analyses(
    db: AsyncSession,
    *,
    strategy_id: int,
    limit: int = 50,
    offset: int = 0,
) -> list[StrategyAnalysis]:
    stmt = (
        select(StrategyAnalysis)
        .where(StrategyAnalysis.strategy_id == strategy_id)
        .order_by(StrategyAnalysis.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def get_analysis_count(db: AsyncSession, *, strategy_id: int) -> int:
    stmt = select(func.count(StrategyAnalysis.id)).where(
        StrategyAnalysis.strategy_id == strategy_id
    )
    result = await db.execute(stmt)
    return result.scalar() or 0


async def get_latest_analysis(
    db: AsyncSession, strategy_id: int
) -> StrategyAnalysis | None:
    stmt = (
        select(StrategyAnalysis)
        .where(StrategyAnalysis.strategy_id == strategy_id)
        .order_by(StrategyAnalysis.created_at.desc())
        .limit(1)
    )
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def create_analysis(db: AsyncSession, **kwargs) -> StrategyAnalysis:
    analysis = StrategyAnalysis(**kwargs)
    db.add(analysis)
    await db.flush()
    await db.refresh(analysis)
    return analysis


async def update_analysis(
    db: AsyncSession, analysis_id: int, **kwargs
) -> StrategyAnalysis | None:
    stmt = select(StrategyAnalysis).where(StrategyAnalysis.id == analysis_id)
    result = await db.execute(stmt)
    analysis = result.scalar_one_or_none()
    if analysis is None:
        return None
    for key, value in kwargs.items():
        setattr(analysis, key, value)
    await db.flush()
    return analysis
