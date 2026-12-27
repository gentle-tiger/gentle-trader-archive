from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import get_db
from app.db.crud import stocks as stock_crud
from app.db.crud import orders as order_crud
from app.schemas.order import OrderCreate, OrderResponse
from app.config import get_settings

router = APIRouter()


@router.get("", response_model=list[OrderResponse])
async def list_orders(
    mode: str | None = Query(None),
    status: str | None = Query(None),
    ticker: str | None = Query(None),
    limit: int = Query(100, le=500),
    db: AsyncSession = Depends(get_db),
):
    m = mode or get_settings().trading_mode.value
    stock_id = None
    if ticker:
        stock = await stock_crud.get_stock_by_ticker(db, ticker)
        stock_id = stock.id if stock else None
    return await order_crud.get_orders(db, mode=m, status=status, stock_id=stock_id, limit=limit)


@router.post("", response_model=OrderResponse, status_code=201)
async def create_order(body: OrderCreate, db: AsyncSession = Depends(get_db)):
    stock = await stock_crud.get_stock_by_ticker(db, body.ticker)
    if not stock:
        from fastapi import HTTPException
        raise HTTPException(404, f"Stock {body.ticker} not found")

    settings = get_settings()
    order = await order_crud.create_order(
        db,
        stock_id=stock.id,
        mode=settings.trading_mode.value,
        order_type=body.order_type,
        price=body.price,
        quantity=body.quantity,
        idempotency_key=str(uuid.uuid4()),
    )
    return order


@router.delete("/{order_id}", response_model=OrderResponse)
async def cancel_order(order_id: int, db: AsyncSession = Depends(get_db)):
    order = await order_crud.cancel_order(db, order_id)
    if not order:
        from fastapi import HTTPException
        raise HTTPException(404, "Order not found")
    return order
