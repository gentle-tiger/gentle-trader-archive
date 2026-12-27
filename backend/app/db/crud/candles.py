from __future__ import annotations

from datetime import datetime

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.db.models.candle import Candle


async def get_candles(
    db: AsyncSession,
    stock_id: int,
    timeframe: str,
    start: datetime | None = None,
    end: datetime | None = None,
    limit: int = 500,
) -> list[Candle]:
    stmt = (
        select(Candle)
        .where(and_(Candle.stock_id == stock_id, Candle.timeframe == timeframe))
        .order_by(Candle.open_time.desc())
        .limit(limit)
    )
    if start:
        stmt = stmt.where(Candle.open_time >= start)
    if end:
        stmt = stmt.where(Candle.open_time <= end)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def get_candles_batch(
    db: AsyncSession,
    stock_ids: list[int],
    timeframe: str,
    limit_per_stock: int = 200,
) -> list[Candle]:
    """Fetch candles for multiple stocks in a single query."""
    from sqlalchemy import func as sa_func

    row_num = (
        sa_func.row_number()
        .over(partition_by=Candle.stock_id, order_by=Candle.open_time.desc())
        .label("rn")
    )
    subq = (
        select(Candle, row_num)
        .where(and_(Candle.stock_id.in_(stock_ids), Candle.timeframe == timeframe))
        .subquery()
    )
    stmt = select(Candle).join(
        subq,
        and_(Candle.id == subq.c.id, subq.c.rn <= limit_per_stock),
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def upsert_candles(db: AsyncSession, candles: list[dict]) -> int:
    if not candles:
        return 0
    stmt = pg_insert(Candle).values(candles)
    stmt = stmt.on_conflict_do_update(
        constraint="uq_candle",
        set_={
            "open": stmt.excluded.open,
            "high": stmt.excluded.high,
            "low": stmt.excluded.low,
            "close": stmt.excluded.close,
            "volume": stmt.excluded.volume,
            "foreign_net_buy": stmt.excluded.foreign_net_buy,
        },
    )
    result = await db.execute(stmt)
    await db.flush()
    return result.rowcount
