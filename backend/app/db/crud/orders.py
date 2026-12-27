from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.order import Order, OrderStatus


async def get_orders(
    db: AsyncSession,
    mode: str = "MOCK",
    status: str | None = None,
    stock_id: int | None = None,
    limit: int = 100,
) -> list[Order]:
    stmt = select(Order).where(Order.mode == mode).order_by(Order.created_at.desc()).limit(limit)
    if status:
        stmt = stmt.where(Order.status == status)
    if stock_id is not None:
        stmt = stmt.where(Order.stock_id == stock_id)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def get_pending_orders(db: AsyncSession, mode: str = "MOCK") -> list[Order]:
    return await get_orders(db, mode=mode, status=OrderStatus.PENDING.value)


async def get_open_orders(db: AsyncSession, mode: str = "MOCK") -> list[Order]:
    """Get all PENDING + PARTIAL orders (open orders needing fill confirmation)."""
    stmt = (
        select(Order)
        .where(
            Order.mode == mode,
            Order.status.in_([OrderStatus.PENDING.value, OrderStatus.PARTIAL.value]),
        )
        .order_by(Order.created_at.asc())
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def get_order_by_id(db: AsyncSession, order_id: int) -> Order | None:
    stmt = select(Order).where(Order.id == order_id)
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def create_order(db: AsyncSession, **kwargs) -> Order:
    order = Order(**kwargs)
    db.add(order)
    await db.flush()
    return order


async def update_order_status(
    db: AsyncSession, order_id: int, status: str, kis_order_no: str | None = None, filled_quantity: int | None = None
) -> Order | None:
    stmt = select(Order).where(Order.id == order_id)
    result = await db.execute(stmt)
    order = result.scalar_one_or_none()
    if order:
        order.status = status
        if kis_order_no:
            order.kis_order_no = kis_order_no
        if filled_quantity is not None:
            order.filled_quantity = filled_quantity
        await db.flush()
    return order


async def cancel_order(db: AsyncSession, order_id: int) -> Order | None:
    return await update_order_status(db, order_id, OrderStatus.CANCELLED.value)
