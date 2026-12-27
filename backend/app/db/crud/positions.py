from __future__ import annotations

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.position import Position


async def get_positions(db: AsyncSession, mode: str = "MOCK") -> list[Position]:
    stmt = select(Position).where(Position.mode == mode)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def get_position(
    db: AsyncSession, stock_id: int, mode: str = "MOCK"
) -> Position | None:
    stmt = select(Position).where(
        and_(Position.stock_id == stock_id, Position.mode == mode)
    )
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def upsert_position(
    db: AsyncSession,
    stock_id: int,
    mode: str,
    quantity: int,
    avg_price: float,
    add_buy_count: int = 0,
    unrealized_pnl: float = 0.0,
    strategy_id: int | None = None,
) -> Position:
    pos = await get_position(db, stock_id, mode)
    if pos:
        pos.quantity = quantity
        pos.avg_price = avg_price
        pos.add_buy_count = add_buy_count
        pos.unrealized_pnl = unrealized_pnl
        if strategy_id is not None:
            pos.strategy_id = strategy_id
    else:
        pos = Position(
            stock_id=stock_id,
            mode=mode,
            quantity=quantity,
            avg_price=avg_price,
            add_buy_count=add_buy_count,
            unrealized_pnl=unrealized_pnl,
            strategy_id=strategy_id,
        )
        db.add(pos)
    await db.flush()
    return pos
