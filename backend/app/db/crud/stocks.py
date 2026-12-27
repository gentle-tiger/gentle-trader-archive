from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.db.models.stock import Stock


async def get_stocks(db: AsyncSession, active_only: bool = True) -> list[Stock]:
    stmt = select(Stock)
    if active_only:
        stmt = stmt.where(Stock.is_active == True)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def get_stock_by_ticker(db: AsyncSession, ticker: str) -> Stock | None:
    stmt = select(Stock).where(Stock.ticker == ticker)
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def get_stocks_by_category(
    db: AsyncSession, category: str | None = None, active_only: bool = True,
) -> list[Stock]:
    stmt = select(Stock)
    if active_only:
        stmt = stmt.where(Stock.is_active == True)
    if category:
        stmt = stmt.where(Stock.category == category)
    else:
        stmt = stmt.where(Stock.category.isnot(None))
    stmt = stmt.order_by(Stock.category, Stock.name)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def get_trading_stocks(db: AsyncSession) -> list[Stock]:
    """Return stocks with trading_enabled=true."""
    stmt = select(Stock).where(
        Stock.is_active == True, Stock.trading_enabled == True
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def update_trading_enabled(
    db: AsyncSession, stock_id: int, enabled: bool,
) -> Stock | None:
    stmt = select(Stock).where(Stock.id == stock_id)
    result = await db.execute(stmt)
    stock = result.scalar_one_or_none()
    if stock is None:
        return None
    stock.trading_enabled = enabled
    await db.flush()
    return stock


async def create_stock(
    db: AsyncSession, ticker: str, name: str, market: str = "KRX",
    category: str | None = None,
) -> Stock:
    stock = Stock(ticker=ticker, name=name, market=market, category=category)
    db.add(stock)
    await db.flush()
    return stock


async def upsert_stocks(db: AsyncSession, stocks: list[dict]) -> int:
    """Upsert stocks by ticker. Returns number of rows affected."""
    if not stocks:
        return 0
    stmt = pg_insert(Stock).values(stocks)
    stmt = stmt.on_conflict_do_update(
        index_elements=["ticker"],
        set_={
            "name": stmt.excluded.name,
            "market": stmt.excluded.market,
            "category": stmt.excluded.category,
            "is_active": stmt.excluded.is_active,
        },
    )
    result = await db.execute(stmt)
    await db.flush()
    return result.rowcount
