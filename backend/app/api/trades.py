from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import get_db
from app.db.crud import trades as crud
from app.db.crud.stocks import get_stock_by_ticker
from app.schemas.trade import TradeResponse, TradeSummaryResponse, DailyPnlResponse
from app.config import get_settings

router = APIRouter()


async def _resolve_stock_id(db: AsyncSession, ticker: str | None) -> int | None:
    if not ticker:
        return None
    stock = await get_stock_by_ticker(db, ticker)
    return stock.id if stock else None


@router.get("", response_model=list[TradeResponse])
async def list_trades(
    mode: str | None = Query(None),
    ticker: str | None = Query(None),
    limit: int = Query(100, le=500),
    db: AsyncSession = Depends(get_db),
):
    m = mode or get_settings().trading_mode.value
    stock_id = await _resolve_stock_id(db, ticker)
    return await crud.get_trades(db, mode=m, limit=limit, stock_id=stock_id)


@router.get("/summary", response_model=TradeSummaryResponse)
async def trade_summary(
    mode: str | None = Query(None),
    ticker: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    m = mode or get_settings().trading_mode.value
    stock_id = await _resolve_stock_id(db, ticker)
    return await crud.get_trade_summary(db, mode=m, stock_id=stock_id)


@router.get("/daily-pnl", response_model=DailyPnlResponse)
async def daily_pnl(
    mode: str | None = Query(None),
    ticker: str | None = Query(None),
    limit: int = Query(90, le=365),
    db: AsyncSession = Depends(get_db),
):
    m = mode or get_settings().trading_mode.value
    stock_id = await _resolve_stock_id(db, ticker)
    daily = await crud.get_daily_pnl(db, mode=m, limit=limit, stock_id=stock_id)
    summary = await crud.get_trade_summary(db, mode=m, stock_id=stock_id)
    net = summary["total_pnl"] - summary["total_commission"] - summary["total_tax"]
    return DailyPnlResponse(
        daily=daily,
        cumulative_pnl=summary["total_pnl"],
        cumulative_commission=summary["total_commission"],
        cumulative_tax=summary["total_tax"],
        net_profit=net,
    )
