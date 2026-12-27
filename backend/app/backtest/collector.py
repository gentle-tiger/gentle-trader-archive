from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.crud import stocks as stock_crud
from app.db.crud import candles as candle_crud
from app.kis.base_client import KISBaseClient
from app.kis.rest.auth import KISAuth
from app.kis.rest.market import KISMarket

logger = logging.getLogger(__name__)

# KIS 과거 데이터 조회는 초당 1건 정도로 제한한다
_KIS_REQUEST_DELAY = 0.5
# KIS는 한 번에 봉을 100개까지만 준다
_KIS_MAX_CANDLES_PER_PAGE = 100


class DataCollector:
    """Collects historical candle data from KIS API and stores in DB."""

    def __init__(self):
        self._client = KISBaseClient()
        self._auth = KISAuth(self._client)
        self._market = KISMarket(self._client)

    async def collect_daily(
        self,
        db: AsyncSession,
        ticker: str,
        years: int = 3,
    ) -> int:
        """Collect daily candles for the given number of years."""
        await self._auth.get_access_token()

        stock = await stock_crud.get_stock_by_ticker(db, ticker)
        if not stock:
            stock = await stock_crud.create_stock(db, ticker, ticker)

        total_saved = 0
        end_date = datetime.now()
        start_date = end_date - timedelta(days=365 * years)

        cursor = end_date
        consecutive_errors = 0
        max_consecutive_errors = 3

        while cursor > start_date:
            chunk_start = max(cursor - timedelta(days=_KIS_MAX_CANDLES_PER_PAGE), start_date)
            try:
                raw = await self._market.get_daily_candles(
                    ticker,
                    end_date=cursor.strftime("%Y%m%d"),
                    start_date=chunk_start.strftime("%Y%m%d"),
                )
                consecutive_errors = 0

                if not raw:
                    logger.info(
                        "No more candles returned for %s at cursor %s, stopping.",
                        ticker,
                        cursor.strftime("%Y-%m-%d"),
                    )
                    break

                candles = [
                    {
                        "stock_id": stock.id,
                        "timeframe": "D",
                        "open_time": c["open_time"],
                        "open": c["open"],
                        "high": c["high"],
                        "low": c["low"],
                        "close": c["close"],
                        "volume": c["volume"],
                    }
                    for c in raw
                ]

                saved = await candle_crud.upsert_candles(db, candles)
                total_saved += saved
                logger.info(
                    "Collected %d daily candles for %s (%s ~ %s)",
                    saved,
                    ticker,
                    chunk_start.strftime("%Y-%m-%d"),
                    cursor.strftime("%Y-%m-%d"),
                )

                dates = [c["open_time"] for c in raw]
                earliest = min(dates)
                if earliest >= cursor:
                    logger.warning(
                        "Pagination stuck at %s for %s, stopping.",
                        cursor.strftime("%Y-%m-%d"),
                        ticker,
                    )
                    break
                cursor = earliest - timedelta(days=1)

                await asyncio.sleep(_KIS_REQUEST_DELAY)

            except Exception:
                consecutive_errors += 1
                logger.exception(
                    "Error collecting daily candles (attempt %d/%d)",
                    consecutive_errors,
                    max_consecutive_errors,
                )
                if consecutive_errors >= max_consecutive_errors:
                    logger.error(
                        "Max consecutive errors reached for %s, stopping.", ticker
                    )
                    break
                await asyncio.sleep(_KIS_REQUEST_DELAY * consecutive_errors * 2)

        logger.info("Total collected: %d daily candles for %s", total_saved, ticker)
        return total_saved

    async def collect_minute(
        self,
        db: AsyncSession,
        ticker: str,
        time_unit: str = "1",
    ) -> int:
        """Collect intraday minute candles (today only from KIS)."""
        await self._auth.get_access_token()

        stock = await stock_crud.get_stock_by_ticker(db, ticker)
        if not stock:
            stock = await stock_crud.create_stock(db, ticker, ticker)

        timeframe = f"{time_unit}m"
        try:
            raw = await self._market.get_minute_candles(ticker, time_unit)
            candles = [
                {
                    "stock_id": stock.id,
                    "timeframe": timeframe,
                    "open_time": c["open_time"],
                    "open": c["open"],
                    "high": c["high"],
                    "low": c["low"],
                    "close": c["close"],
                    "volume": c["volume"],
                }
                for c in raw
            ]
            saved = await candle_crud.upsert_candles(db, candles)
            logger.info("Collected %d %s candles for %s", saved, timeframe, ticker)
            return saved
        except Exception:
            logger.exception("Error collecting minute candles")
            return 0

    async def close(self):
        await self._client.close()
