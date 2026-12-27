from __future__ import annotations

from sqlalchemy import select, func, cast, Date
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.trade import Trade


async def get_trades(
    db: AsyncSession, mode: str = "MOCK", limit: int = 100,
    stock_id: int | None = None,
) -> list[Trade]:
    stmt = (
        select(Trade)
        .where(Trade.mode == mode)
        .order_by(Trade.executed_at.desc())
        .limit(limit)
    )
    if stock_id is not None:
        stmt = stmt.where(Trade.stock_id == stock_id)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def create_trade(db: AsyncSession, **kwargs) -> Trade:
    trade = Trade(**kwargs)
    db.add(trade)
    await db.flush()
    return trade


async def get_trade_summary(db: AsyncSession, mode: str = "MOCK", stock_id: int | None = None) -> dict:
    stmt = select(
        func.count(Trade.id).label("total_trades"),
        func.sum(Trade.realized_pnl).label("total_pnl"),
        func.sum(Trade.commission).label("total_commission"),
        func.sum(Trade.tax).label("total_tax"),
    ).where(Trade.mode == mode)
    if stock_id is not None:
        stmt = stmt.where(Trade.stock_id == stock_id)
    result = await db.execute(stmt)
    row = result.one()
    return {
        "total_trades": row.total_trades or 0,
        "total_pnl": float(row.total_pnl or 0),
        "total_commission": float(row.total_commission or 0),
        "total_tax": float(row.total_tax or 0),
    }


async def get_daily_pnl(db: AsyncSession, mode: str = "MOCK", limit: int = 90, stock_id: int | None = None) -> list[dict]:
    """Get daily P&L aggregated from trades, ordered by date descending."""
    trade_date = cast(Trade.executed_at, Date).label("trade_date")
    stmt = (
        select(
            trade_date,
            func.count(Trade.id).label("trades"),
            func.sum(Trade.realized_pnl).label("pnl"),
            func.sum(Trade.commission).label("commission"),
            func.sum(Trade.tax).label("tax"),
            func.sum(
                func.abs(Trade.price * Trade.quantity)
            ).label("volume"),
        )
        .where(Trade.mode == mode)
    )
    if stock_id is not None:
        stmt = stmt.where(Trade.stock_id == stock_id)
    stmt = (stmt
        .group_by(trade_date)
        .order_by(trade_date.desc())
        .limit(limit)
    )
    result = await db.execute(stmt)
    rows = result.all()
    return [
        {
            "date": str(r.trade_date),
            "trades": r.trades or 0,
            "pnl": float(r.pnl or 0),
            "commission": float(r.commission or 0),
            "tax": float(r.tax or 0),
            "volume": float(r.volume or 0),
        }
        for r in rows
    ]
