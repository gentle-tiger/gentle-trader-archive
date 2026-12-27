from __future__ import annotations

import logging
from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import get_db, async_session_factory
from app.db.crud import stocks as stock_crud
from app.db.crud import candles as candle_crud
from app.schemas.candle import CandleResponse, CandleCollectRequest

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/{ticker}/{timeframe}", response_model=list[CandleResponse])
async def get_candles(
    ticker: str,
    timeframe: str,
    start: datetime | None = Query(None),
    end: datetime | None = Query(None),
    limit: int = Query(500, le=50000),
    db: AsyncSession = Depends(get_db),
):
    stock = await stock_crud.get_stock_by_ticker(db, ticker)
    if not stock:
        return []
    candles = await candle_crud.get_candles(db, stock.id, timeframe, start, end, limit)

    # 같은 날짜의 봉이 여러 개면 가장 늦은 것만 남긴다
    if timeframe in ("D", "W", "M"):
        seen: dict[str, object] = {}
        for c in candles:
            date_key = c.open_time.strftime("%Y-%m-%d")
            if date_key not in seen or c.open_time > seen[date_key].open_time:
                seen[date_key] = c
        candles = sorted(seen.values(), key=lambda c: c.open_time, reverse=True)

    return candles


async def _collect_candles_background(ticker: str, timeframe: str, count: int):
    """Background task: fetch candles from KIS API and save to DB."""
    try:
        from app.kis.base_client import KISBaseClient
        from app.kis.rest.auth import KISAuth
        from app.kis.rest.market import KISMarket

        client = KISBaseClient()
        auth = KISAuth(client)
        market = KISMarket(client)

        await auth.ensure_token()

        async with async_session_factory() as db:
            stock = await stock_crud.get_stock_by_ticker(db, ticker)
            if not stock:
                logger.error("Collect candles: stock %s not found", ticker)
                return

            tf_map = {
                "1d": ("D", "get_daily_candles"),
                "D": ("D", "get_daily_candles"),
                "W": ("W", "get_daily_candles"),
                "M": ("M", "get_daily_candles"),
                "1m": ("1", "get_minute_candles"),
                "5m": ("5", "get_minute_candles"),
                "30m": ("30", "get_minute_candles"),
                "60m": ("60", "get_minute_candles"),
            }

            if timeframe not in tf_map:
                logger.error("Unsupported timeframe: %s", timeframe)
                return

            param, method_name = tf_map[timeframe]

            if method_name == "get_daily_candles":
                candles = await market.get_daily_candles(ticker, period=param)
            else:
                candles = await market.get_minute_candles(ticker, time_unit=param)

            if not candles:
                logger.warning("No candles returned for %s/%s", ticker, timeframe)
                return

            db_tf = timeframe
            if timeframe == "1d":
                db_tf = "D"

            rows = []
            for c in candles[:count]:
                open_time = c.get("open_time")
                if not open_time:
                    continue
                if isinstance(open_time, str):
                    try:
                        if len(open_time) == 6:
                            today = datetime.now().date()
                            open_dt = datetime.combine(
                                today,
                                datetime.strptime(open_time, "%H%M%S").time(),
                            )
                        elif len(open_time) == 8:
                            open_dt = datetime.strptime(open_time, "%Y%m%d")
                        else:
                            open_dt = datetime.fromisoformat(open_time)
                    except (ValueError, TypeError):
                        continue
                else:
                    open_dt = open_time

                rows.append({
                    "stock_id": stock.id,
                    "timeframe": db_tf,
                    "open_time": open_dt,
                    "open": c["open"],
                    "high": c["high"],
                    "low": c["low"],
                    "close": c["close"],
                    "volume": c.get("volume", 0),
                })

            if rows:
                await candle_crud.upsert_candles(db, rows)
                await db.commit()
                logger.info(
                    "Collected %d candles for %s/%s", len(rows), ticker, db_tf,
                )

    except Exception:
        logger.exception("Background candle collection failed for %s/%s", ticker, timeframe)


@router.post("/collect", status_code=202)
async def collect_candles(
    body: CandleCollectRequest,
    background_tasks: BackgroundTasks,
):
    """Trigger async candle data collection from KIS API."""
    background_tasks.add_task(
        _collect_candles_background, body.ticker, body.timeframe, body.count,
    )
    return {"status": "accepted", "ticker": body.ticker, "timeframe": body.timeframe}
