from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import get_db
from app.db.crud.strategies import (
    activate_strategy,
    create_strategy,
    delete_strategy,
    get_strategies,
    get_strategy,
    get_strategy_count,
    pause_strategy,
    update_strategy,
)
from app.db.crud.stocks import get_stock_by_ticker
from app.schemas.strategy import (
    StrategyCreate,
    StrategyListResponse,
    StrategyResponse,
    StrategyUpdate,
)
from app.strategy.param_models import validate_strategy_params, PARAM_MODELS

logger = logging.getLogger(__name__)
router = APIRouter()


def _validate_params_or_422(strategy_type: str, params: dict[str, Any] | None):
    """Validate strategy params; raise HTTP 422 on validation error."""
    if strategy_type not in PARAM_MODELS:
        return params or {}
    try:
        return validate_strategy_params(strategy_type, params or {})
    except ValidationError as e:
        raise HTTPException(status_code=422, detail=e.errors())


@router.get("", response_model=StrategyListResponse)
async def list_strategies(
    mode: str | None = Query(None, description="REAL or MOCK"),
    status: str | None = Query(None, description="NEW, ACTIVE, or PAUSED"),
    limit: int = Query(100, le=500),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    items = await get_strategies(db, mode=mode, status=status, limit=limit, offset=offset)
    total = await get_strategy_count(db, mode=mode, status=status)
    return StrategyListResponse(
        total=total,
        items=[StrategyResponse.model_validate(s) for s in items],
    )


@router.post("", response_model=StrategyResponse, status_code=201)
async def create_strategy_endpoint(
    body: StrategyCreate,
    db: AsyncSession = Depends(get_db),
):
    validated_params = _validate_params_or_422(body.strategy_type, body.params)
    strategy = await create_strategy(
        db,
        name=body.name,
        description=body.description,
        mode=body.mode,
        strategy_type=body.strategy_type,
        params=validated_params,
        stock_id=body.stock_id,
    )
    return StrategyResponse.model_validate(strategy)


STRATEGY_TYPE_LABELS: dict[str, str] = {
    "dca_scalping": "DCA Scalping",
    "mtf_cascade": "MTF Cascade",
    "conviction_scalper": "Conviction Scalper",
}


@router.get("/types")
async def list_strategy_types():
    """사용 가능한 전략 타입 + 기본 파라미터 반환."""
    types = []
    for stype, model_cls in PARAM_MODELS.items():
        types.append({
            "strategy_type": stype,
            "label": STRATEGY_TYPE_LABELS.get(stype, stype),
            "default_params": model_cls().model_dump(),
        })
    return {"types": types}


@router.get("/{strategy_id}", response_model=StrategyResponse)
async def get_strategy_endpoint(
    strategy_id: int,
    db: AsyncSession = Depends(get_db),
):
    strategy = await get_strategy(db, strategy_id)
    if strategy is None:
        raise HTTPException(status_code=404, detail="Strategy not found")
    return StrategyResponse.model_validate(strategy)


@router.put("/{strategy_id}", response_model=StrategyResponse)
async def update_strategy_endpoint(
    strategy_id: int,
    body: StrategyUpdate,
    db: AsyncSession = Depends(get_db),
):
    kwargs = body.model_dump(exclude_none=True)
    if not kwargs:
        raise HTTPException(status_code=400, detail="No fields to update")

    if "params" in kwargs:
        existing = await get_strategy(db, strategy_id)
        if existing is None:
            raise HTTPException(status_code=404, detail="Strategy not found")
        kwargs["params"] = _validate_params_or_422(existing.strategy_type, kwargs["params"])

    strategy = await update_strategy(db, strategy_id, **kwargs)
    if strategy is None:
        raise HTTPException(status_code=404, detail="Strategy not found")
    return StrategyResponse.model_validate(strategy)


@router.post("/{strategy_id}/activate", response_model=StrategyResponse)
async def activate_strategy_endpoint(
    strategy_id: int,
    db: AsyncSession = Depends(get_db),
):
    strategy = await activate_strategy(db, strategy_id)
    if strategy is None:
        raise HTTPException(status_code=404, detail="Strategy not found")
    return StrategyResponse.model_validate(strategy)


@router.post("/{strategy_id}/pause", response_model=StrategyResponse)
async def pause_strategy_endpoint(
    strategy_id: int,
    db: AsyncSession = Depends(get_db),
):
    strategy = await pause_strategy(db, strategy_id)
    if strategy is None:
        raise HTTPException(status_code=404, detail="Strategy not found")
    return StrategyResponse.model_validate(strategy)


@router.delete("/{strategy_id}")
async def delete_strategy_endpoint(
    strategy_id: int,
    db: AsyncSession = Depends(get_db),
):
    deleted = await delete_strategy(db, strategy_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Strategy not found")
    return {"ok": True}


@router.get("/by-stock/{ticker}", response_model=list[StrategyResponse])
async def get_strategies_by_stock(
    ticker: str,
    db: AsyncSession = Depends(get_db),
):
    """Get all strategies for a specific stock ticker."""
    stock = await get_stock_by_ticker(db, ticker)
    if not stock:
        raise HTTPException(status_code=404, detail=f"Stock {ticker} not found")
    items = await get_strategies(db, stock_id=stock.id, limit=50)
    return [StrategyResponse.model_validate(s) for s in items]


@router.put("/by-stock/{ticker}/{strategy_id}/params", response_model=StrategyResponse)
async def update_strategy_params_by_stock(
    ticker: str,
    strategy_id: int,
    params: dict[str, Any],
    db: AsyncSession = Depends(get_db),
):
    """Update strategy params for a specific stock: validates params."""
    stock = await get_stock_by_ticker(db, ticker)
    if not stock:
        raise HTTPException(status_code=404, detail=f"Stock {ticker} not found")

    existing = await get_strategy(db, strategy_id)
    if existing is None:
        raise HTTPException(status_code=404, detail="Strategy not found")
    if existing.stock_id != stock.id:
        raise HTTPException(status_code=400, detail="Strategy does not belong to this stock")

    validated = _validate_params_or_422(existing.strategy_type, params)
    strategy = await update_strategy(db, strategy_id, params=validated)
    return StrategyResponse.model_validate(strategy)
