from __future__ import annotations

import logging

import pandas as pd
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.base import get_db
from app.db.crud import candles as candle_crud
from app.db.crud import stocks as stock_crud
from app.db.crud.tf_breakdown_events import (
    bulk_create_tf_breakdown_events,
    get_tf_breakdown_event_count,
    get_tf_breakdown_events,
)
from app.schemas.tf_breakdown_event import (
    TfBreakdownEventListResponse,
    TfBreakdownEventResponse,
)

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("", response_model=TfBreakdownEventListResponse)
async def list_tf_breakdown_events(
    mode: str | None = Query(None, description="MOCK or REAL"),
    source: str | None = Query(None, description="LIVE or BACKTEST"),
    ticker: str | None = Query(None, description="Filter by stock ticker"),
    event_type: str | None = Query(None, description="MA_BREAK_DOWN, MA_BOUNCE, etc."),
    limit: int = Query(100, le=500),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    items = await get_tf_breakdown_events(
        db, mode=mode, source=source, ticker=ticker, event_type=event_type, limit=limit, offset=offset
    )
    total = await get_tf_breakdown_event_count(db, mode=mode, source=source, ticker=ticker)
    return TfBreakdownEventListResponse(
        total=total,
        items=[TfBreakdownEventResponse.model_validate(e) for e in items],
    )


@router.post("/run-backtest")
async def run_mtf_backtest(
    ticker: str = Query(..., description="종목코드"),
    limit: int = Query(500, le=2000, description="Number of 5m candles to use"),
    ma_short: int = Query(5),
    ma_long: int = Query(20),
    db: AsyncSession = Depends(get_db),
):
    """Run MTF breakdown analysis on existing 5-minute candle data from DB."""
    from app.backtest.mtf_backtest import run_mtf_backtest_analysis

    stock = await stock_crud.get_stock_by_ticker(db, ticker)
    if not stock:
        return {"error": f"Stock {ticker} not found", "events_created": 0}

    candles = await candle_crud.get_candles(
        db, stock_id=stock.id, timeframe="5m", limit=limit
    )
    if not candles:
        return {"error": "No 5m candle data available", "events_created": 0}

    df = pd.DataFrame([
        {
            "open_time": c.open_time,
            "open": c.open,
            "high": c.high,
            "low": c.low,
            "close": c.close,
            "volume": c.volume,
        }
        for c in candles
    ])

    settings = get_settings()
    mode = settings.trading_mode.value

    events = run_mtf_backtest_analysis(
        df, ticker=ticker, ma_short=ma_short, ma_long=ma_long, mode=mode
    )

    if events:
        event_dicts = [e.to_dict() for e in events]
        await bulk_create_tf_breakdown_events(db, event_dicts)
        await db.commit()

    return {
        "events_created": len(events),
        "candles_used": len(df),
        "ticker": ticker,
        "mode": mode,
    }
