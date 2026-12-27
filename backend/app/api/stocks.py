from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.base import get_db
from app.db.crud import stocks as crud
from app.db.crud.strategies import (
    activate_strategy,
    create_strategy,
    get_strategies,
    pause_strategy,
)
from app.db.models.stock import Stock
from app.schemas.stock import StockCreate, StockResponse
from app.strategy.param_models import get_default_params, PARAM_MODELS

logger = logging.getLogger(__name__)
router = APIRouter()

STRATEGY_TYPE_LABELS: dict[str, str] = {
    "dca_scalping": "DCA Scalping",
    "mtf_cascade": "MTF Cascade",
    "conviction_scalper": "Conviction Scalper",
}


@router.get("", response_model=list[StockResponse])
async def list_stocks(db: AsyncSession = Depends(get_db)):
    return await crud.get_stocks(db)


@router.get("/trading", response_model=list[StockResponse])
async def list_trading_stocks(db: AsyncSession = Depends(get_db)):
    """Return only stocks with trading_enabled=true."""
    return await crud.get_trading_stocks(db)


@router.get("/with-strategies")
async def list_stocks_with_strategies(db: AsyncSession = Depends(get_db)):
    """전략이 1개 이상 있는 종목 + 해당 전략 목록 반환."""
    result = await db.execute(
        select(Stock)
        .options(selectinload(Stock.strategies))
        .order_by(Stock.id)
    )
    all_stocks = list(result.scalars().unique().all())
    items = []
    for s in all_stocks:
        strats = [st for st in s.strategies if st is not None]
        if not strats:
            continue
        items.append({
            "stock": {
                "id": s.id,
                "ticker": s.ticker,
                "name": s.name,
                "trading_enabled": s.trading_enabled,
                "allocation_pct": s.allocation_pct,
            },
            "strategies": [
                {
                    "id": st.id,
                    "stock_id": st.stock_id,
                    "name": st.name,
                    "description": st.description,
                    "mode": st.mode,
                    "status": st.status,
                    "strategy_type": st.strategy_type,
                    "params": st.params,
                    "activated_at": st.activated_at.isoformat() if st.activated_at else None,
                    "days_active": None,
                    "created_at": st.created_at.isoformat(),
                    "updated_at": st.updated_at.isoformat(),
                }
                for st in strats
            ],
        })
    return {"items": items}


@router.post("", response_model=StockResponse, status_code=201)
async def create_stock(body: StockCreate, db: AsyncSession = Depends(get_db)):
    return await crud.create_stock(db, body.ticker, body.name, body.market)


class TradingToggle(BaseModel):
    trading_enabled: bool


class AllocationUpdate(BaseModel):
    allocation_pct: float


class StockRegisterBody(BaseModel):
    strategy_type: str
    mode: str = "REAL"


@router.patch("/{stock_id}/trading", response_model=StockResponse)
async def toggle_trading(
    stock_id: int,
    body: TradingToggle,
    db: AsyncSession = Depends(get_db),
):
    from app.trading.engine import trading_engine

    stock = await crud.update_trading_enabled(db, stock_id, body.trading_enabled)
    if stock is None:
        raise HTTPException(status_code=404, detail="Stock not found")

    if body.trading_enabled:
        paused_strats = await get_strategies(db, stock_id=stock_id, status="PAUSED")
        for strat in paused_strats:
            await activate_strategy(db, strat.id)
            logger.info("Auto-activated strategy %d (%s) for stock %d", strat.id, strat.name, stock_id)

        if trading_engine.is_running:
            await trading_engine.add_stock(stock_id)
    else:
        active_strats = await get_strategies(db, stock_id=stock_id, status="ACTIVE")
        for strat in active_strats:
            await pause_strategy(db, strat.id)
            logger.info("Auto-paused strategy %d (%s) for stock %d", strat.id, strat.name, stock_id)

        if trading_engine.is_running:
            await trading_engine.remove_stock(stock_id)

    return stock


@router.post("/{stock_id}/register")
async def register_stock(
    stock_id: int,
    body: StockRegisterBody,
    db: AsyncSession = Depends(get_db),
):
    """종목 첫 등록: trading_enabled=true + 전략 생성(기본 파라미터) + 활성화."""
    result = await db.execute(select(Stock).where(Stock.id == stock_id))
    stock = result.scalar_one_or_none()
    if stock is None:
        raise HTTPException(status_code=404, detail="Stock not found")

    if body.strategy_type not in PARAM_MODELS:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown strategy_type: {body.strategy_type}. Available: {list(PARAM_MODELS.keys())}",
        )

    stock.trading_enabled = True
    await db.flush()

    label = STRATEGY_TYPE_LABELS.get(body.strategy_type, body.strategy_type)
    strategy_name = f"{stock.name} {label}"
    default_params = get_default_params(body.strategy_type)

    strategy = await create_strategy(
        db,
        name=strategy_name,
        description="",
        mode=body.mode,
        strategy_type=body.strategy_type,
        params=default_params,
        stock_id=stock.id,
    )

    await activate_strategy(db, strategy.id)

    from app.trading.engine import trading_engine
    if trading_engine.is_running:
        await db.commit()  # 엔진이 새 값을 읽을 수 있게 먼저 커밋한다
        await trading_engine.add_stock(stock.id)

    return {
        "ok": True,
        "stock_id": stock.id,
        "strategy_id": strategy.id,
        "strategy_name": strategy_name,
    }


@router.patch("/{stock_id}/allocation", response_model=StockResponse)
async def update_allocation(
    stock_id: int,
    body: AllocationUpdate,
    db: AsyncSession = Depends(get_db),
):
    """Update the allocation percentage for a stock."""
    from sqlalchemy import select
    from app.db.models.stock import Stock
    from app.trading.engine import trading_engine

    result = await db.execute(select(Stock).where(Stock.id == stock_id))
    stock = result.scalar_one_or_none()
    if stock is None:
        raise HTTPException(status_code=404, detail="Stock not found")
    stock.allocation_pct = body.allocation_pct
    await db.flush()

    if trading_engine.is_running:
        await trading_engine.reload_allocation(stock_id, body.allocation_pct)

    return stock
