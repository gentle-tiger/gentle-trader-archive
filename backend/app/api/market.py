from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Query

from app.api.client_manager import kis_clients
from app.api.utils import kis_api_handler, retry_async

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/price/{ticker}")
@kis_api_handler("KIS API 연결 실패")
async def get_price(ticker: str) -> dict[str, Any]:
    """Get current price from KIS API."""
    await kis_clients.auth.get_access_token()
    return await retry_async(lambda: kis_clients.market.get_current_price(ticker))


@router.get("/candles/{ticker}")
@kis_api_handler("캔들 데이터 로드 실패")
async def get_candles(
    ticker: str,
    period: str = Query("D", description="D=일봉, W=주봉, M=월봉"),
    start_date: str = Query("", description="YYYYMMDD"),
    end_date: str = Query("", description="YYYYMMDD"),
) -> list[dict]:
    """Get daily/weekly/monthly candles from KIS API."""
    await kis_clients.auth.get_access_token()
    candles = await retry_async(
        lambda: kis_clients.market.get_daily_candles(
            ticker, end_date=end_date, start_date=start_date, period=period,
        )
    )
    for c in candles:
        if hasattr(c["open_time"], "isoformat"):
            c["open_time"] = c["open_time"].strftime("%Y-%m-%d")
    return candles


@router.get("/minute-candles/{ticker}")
@kis_api_handler("분봉 데이터 로드 실패")
async def get_minute_candles(
    ticker: str,
    time_unit: str = Query("1", description="1, 5, 15, 30, 60"),
) -> list[dict]:
    """Get intraday minute candles from KIS API."""
    await kis_clients.auth.get_access_token()
    candles = await retry_async(
        lambda: kis_clients.market.get_minute_candles(ticker, time_unit=time_unit)
    )
    for c in candles:
        if hasattr(c["open_time"], "isoformat"):
            c["open_time"] = c["open_time"].strftime("%Y-%m-%dT%H:%M:%S")
    return candles
