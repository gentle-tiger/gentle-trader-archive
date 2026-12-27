from __future__ import annotations

import logging
from datetime import date

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import get_db
from app.config import get_settings
from app.db.crud.strategy_insights import (
    create_insight,
    get_insight_by_id,
    get_insight_count,
    get_insight_summary,
    get_insights,
    update_insight,
)
from app.schemas.strategy_insight import (
    InsightSummaryResponse,
    StrategyInsightCreate,
    StrategyInsightListResponse,
    StrategyInsightResponse,
)

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("", response_model=StrategyInsightListResponse)
async def list_insights(
    mode: str | None = Query(None),
    insight_type: str | None = Query(None, alias="type"),
    exclude_type: str | None = Query(None),
    ticker: str | None = Query(None),
    validation_status: str | None = Query(None, alias="status"),
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    limit: int = Query(50, le=200),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    items = await get_insights(
        db,
        mode=mode,
        insight_type=insight_type,
        exclude_type=exclude_type,
        ticker=ticker,
        validation_status=validation_status,
        date_from=date_from,
        date_to=date_to,
        limit=limit,
        offset=offset,
    )
    total = await get_insight_count(
        db,
        mode=mode,
        insight_type=insight_type,
        exclude_type=exclude_type,
        ticker=ticker,
        validation_status=validation_status,
        date_from=date_from,
        date_to=date_to,
    )
    return StrategyInsightListResponse(
        total=total,
        items=[StrategyInsightResponse.model_validate(i) for i in items],
    )


@router.get("/summary", response_model=InsightSummaryResponse)
async def insight_summary(
    mode: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    data = await get_insight_summary(db, mode=mode)
    return InsightSummaryResponse(**data)


@router.get("/{insight_id}", response_model=StrategyInsightResponse)
async def get_insight(
    insight_id: int,
    db: AsyncSession = Depends(get_db),
):
    insight = await get_insight_by_id(db, insight_id)
    if insight is None:
        raise HTTPException(status_code=404, detail="Insight not found")
    return StrategyInsightResponse.model_validate(insight)


@router.post("", response_model=StrategyInsightResponse, status_code=201)
async def create_insight_endpoint(
    body: StrategyInsightCreate,
    db: AsyncSession = Depends(get_db),
):
    """Create a single insight entry (전략 피드백 수동 추가)."""
    mode = get_settings().trading_mode.value
    insight = await create_insight(
        db,
        ticker=body.ticker,
        mode=mode,
        trade_date=body.trade_date,
        insight_type=body.insight_type,
        title=body.title,
        description=body.description,
        hypothesis=body.hypothesis,
        expected_outcome=body.expected_outcome,
        gap_amount=body.gap_amount,
        confidence=body.confidence,
        validation_status=body.validation_status,
        validate_after=body.validate_after,
    )
    await db.commit()
    return StrategyInsightResponse.model_validate(insight)


@router.patch("/{insight_id}", response_model=StrategyInsightResponse)
async def update_insight_endpoint(
    insight_id: int,
    body: dict,
    db: AsyncSession = Depends(get_db),
):
    """Update an insight (validation_status 등 변경)."""
    allowed = {"validation_status", "confidence", "description", "hypothesis", "title", "validation_result", "ai_review", "ai_review_at", "conclusion", "conclusion_at"}
    updates = {k: v for k, v in body.items() if k in allowed}
    if not updates:
        raise HTTPException(status_code=400, detail="No valid fields to update")
    insight = await update_insight(db, insight_id, **updates)
    if insight is None:
        raise HTTPException(status_code=404, detail="Insight not found")
    await db.commit()
    return StrategyInsightResponse.model_validate(insight)


@router.post("/generate")
async def trigger_generation(
    background_tasks: BackgroundTasks,
    trade_date: date | None = Query(None),
):
    from app.strategy.insight_runner import run_daily_insight_generation

    target_date = trade_date or date.today()
    background_tasks.add_task(run_daily_insight_generation, target_date)
    return {"status": "started", "trade_date": str(target_date)}


@router.post("/validate")
async def trigger_validation(background_tasks: BackgroundTasks):
    from app.strategy.insight_runner import run_insight_validation

    background_tasks.add_task(run_insight_validation)
    return {"status": "started"}
