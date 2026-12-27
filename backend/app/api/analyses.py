from __future__ import annotations

import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import get_db
from app.db.crud.strategies import get_strategy
from app.db.crud.strategy_analyses import (
    create_analysis,
    get_analyses,
    get_analysis_count,
    get_latest_analysis,
)
from app.schemas.strategy_analysis import (
    StrategyAnalysisListResponse,
    StrategyAnalysisResponse,
)

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/{strategy_id}/analyses/run", response_model=StrategyAnalysisResponse)
async def run_analysis(
    strategy_id: int,
    background_tasks: BackgroundTasks,
    ticker: str = Query(..., description="종목코드"),
    db: AsyncSession = Depends(get_db),
):
    strategy = await get_strategy(db, strategy_id)
    if strategy is None:
        raise HTTPException(status_code=404, detail="Strategy not found")

    analysis = await create_analysis(
        db,
        strategy_id=strategy_id,
        analysis_type="comprehensive",
        timeframe="ALL",
        ticker=ticker,
        status="PENDING",
    )
    await db.commit()

    from app.strategy.analysis_runner import run_comprehensive_analysis

    background_tasks.add_task(run_comprehensive_analysis, analysis.id)

    return StrategyAnalysisResponse.model_validate(analysis)


@router.get("/{strategy_id}/analyses", response_model=StrategyAnalysisListResponse)
async def list_analyses(
    strategy_id: int,
    limit: int = Query(50, le=200),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    strategy = await get_strategy(db, strategy_id)
    if strategy is None:
        raise HTTPException(status_code=404, detail="Strategy not found")

    items = await get_analyses(db, strategy_id=strategy_id, limit=limit, offset=offset)
    total = await get_analysis_count(db, strategy_id=strategy_id)
    return StrategyAnalysisListResponse(
        total=total,
        items=[StrategyAnalysisResponse.model_validate(a) for a in items],
    )


@router.get("/{strategy_id}/analyses/latest", response_model=StrategyAnalysisResponse)
async def latest_analysis(
    strategy_id: int,
    db: AsyncSession = Depends(get_db),
):
    strategy = await get_strategy(db, strategy_id)
    if strategy is None:
        raise HTTPException(status_code=404, detail="Strategy not found")

    analysis = await get_latest_analysis(db, strategy_id)
    if analysis is None:
        raise HTTPException(status_code=404, detail="No analysis found")
    return StrategyAnalysisResponse.model_validate(analysis)
