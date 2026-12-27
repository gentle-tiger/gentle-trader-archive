from __future__ import annotations

from datetime import date

from sqlalchemy import cast, Date, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.strategy_eval_log import StrategyEvalLog


async def create_eval_log(db: AsyncSession, **kwargs) -> StrategyEvalLog:
    log = StrategyEvalLog(**kwargs)
    db.add(log)
    await db.flush()
    return log


async def get_eval_logs_for_date(
    db: AsyncSession,
    target_date: date,
    mode: str | None = None,
    signal: str | None = None,
    ticker: str | None = None,
    limit: int = 5000,
) -> list[StrategyEvalLog]:
    stmt = (
        select(StrategyEvalLog)
        .where(cast(StrategyEvalLog.evaluated_at, Date) == target_date)
    )
    if mode:
        stmt = stmt.where(StrategyEvalLog.mode == mode)
    if signal:
        stmt = stmt.where(StrategyEvalLog.signal == signal)
    if ticker:
        stmt = stmt.where(StrategyEvalLog.ticker == ticker)
    stmt = stmt.order_by(StrategyEvalLog.evaluated_at.asc()).limit(limit)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def get_eval_summary_for_date(
    db: AsyncSession, target_date: date, mode: str | None = None,
    ticker: str | None = None,
) -> dict:
    base = (
        select(
            StrategyEvalLog.signal,
            func.count(StrategyEvalLog.id).label("cnt"),
        )
        .where(cast(StrategyEvalLog.evaluated_at, Date) == target_date)
        .group_by(StrategyEvalLog.signal)
    )
    if mode:
        base = base.where(StrategyEvalLog.mode == mode)
    if ticker:
        base = base.where(StrategyEvalLog.ticker == ticker)
    result = await db.execute(base)
    rows = result.all()
    summary = {row.signal: row.cnt for row in rows}

    price_stmt = (
        select(
            func.min(StrategyEvalLog.price).label("low"),
            func.max(StrategyEvalLog.price).label("high"),
            func.count(StrategyEvalLog.id).label("total"),
        )
        .where(cast(StrategyEvalLog.evaluated_at, Date) == target_date)
    )
    if mode:
        price_stmt = price_stmt.where(StrategyEvalLog.mode == mode)
    if ticker:
        price_stmt = price_stmt.where(StrategyEvalLog.ticker == ticker)
    price_row = (await db.execute(price_stmt)).one()

    return {
        "signal_counts": summary,
        "total_evals": price_row.total or 0,
        "price_low": price_row.low or 0,
        "price_high": price_row.high or 0,
    }
