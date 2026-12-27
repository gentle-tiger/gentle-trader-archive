"""Semiconductor sector dashboard API."""
from __future__ import annotations

import asyncio
import logging
from collections import defaultdict
from datetime import datetime, timedelta, date
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.client_manager import kis_clients
from app.db.base import get_db, async_session_factory
from app.db.crud import stocks as stock_crud
from app.db.crud import candles as candle_crud

logger = logging.getLogger(__name__)

router = APIRouter()

SECTOR_STOCKS: list[dict[str, str]] = [
    {"ticker": "005930", "name": "삼성전자", "market": "KOSPI", "category": "fabrication"},
    {"ticker": "000660", "name": "SK하이닉스", "market": "KOSPI", "category": "fabrication"},
    {"ticker": "000990", "name": "DB하이텍", "market": "KOSPI", "category": "fabrication"},
    {"ticker": "200710", "name": "에이디테크놀로지", "market": "KOSDAQ", "category": "fabrication"},
    {"ticker": "033640", "name": "네패스", "market": "KOSDAQ", "category": "fabrication"},
    {"ticker": "036930", "name": "주성엔지니어링", "market": "KOSDAQ", "category": "equipment"},
    {"ticker": "240810", "name": "원익IPS", "market": "KOSDAQ", "category": "equipment"},
    {"ticker": "095610", "name": "테스", "market": "KOSDAQ", "category": "equipment"},
    {"ticker": "403870", "name": "HPSP", "market": "KOSDAQ", "category": "equipment"},
    {"ticker": "319660", "name": "피에스케이", "market": "KOSDAQ", "category": "equipment"},
    {"ticker": "031980", "name": "피에스케이홀딩스", "market": "KOSDAQ", "category": "equipment"},
    {"ticker": "042700", "name": "한미반도체", "market": "KOSPI", "category": "equipment"},
    {"ticker": "039030", "name": "이오테크닉스", "market": "KOSDAQ", "category": "equipment"},
    {"ticker": "089030", "name": "테크윙", "market": "KOSDAQ", "category": "equipment"},
    {"ticker": "053610", "name": "프로텍", "market": "KOSDAQ", "category": "equipment"},
    {"ticker": "039440", "name": "에스티아이", "market": "KOSDAQ", "category": "equipment"},
    {"ticker": "322310", "name": "오로스테크놀로지", "market": "KOSDAQ", "category": "equipment"},
    {"ticker": "003160", "name": "디아이", "market": "KOSPI", "category": "equipment"},
    {"ticker": "317530", "name": "케이엔제이", "market": "KOSDAQ", "category": "equipment"},
    {"ticker": "217190", "name": "제너셈", "market": "KOSDAQ", "category": "equipment"},
    {"ticker": "086390", "name": "유니테스트", "market": "KOSDAQ", "category": "equipment"},
    {"ticker": "092870", "name": "엑시콘", "market": "KOSDAQ", "category": "equipment"},
    {"ticker": "348210", "name": "넥스틴", "market": "KOSDAQ", "category": "equipment"},
    {"ticker": "064290", "name": "인텍플러스", "market": "KOSDAQ", "category": "equipment"},
    {"ticker": "140860", "name": "파크시스템스", "market": "KOSDAQ", "category": "equipment"},
    {"ticker": "036810", "name": "에프에스티", "market": "KOSDAQ", "category": "equipment"},
    {"ticker": "030530", "name": "원익홀딩스", "market": "KOSDAQ", "category": "equipment"},
    {"ticker": "083450", "name": "GST", "market": "KOSDAQ", "category": "equipment"},
    {"ticker": "357780", "name": "솔브레인", "market": "KOSDAQ", "category": "materials"},
    {"ticker": "036830", "name": "솔브레인홀딩스", "market": "KOSDAQ", "category": "materials"},
    {"ticker": "005290", "name": "동진쎄미켐", "market": "KOSDAQ", "category": "materials"},
    {"ticker": "251970", "name": "와이씨켐", "market": "KOSDAQ", "category": "materials"},
    {"ticker": "101490", "name": "에스앤에스텍", "market": "KOSDAQ", "category": "materials"},
    {"ticker": "166090", "name": "하나머티리얼즈", "market": "KOSDAQ", "category": "materials"},
    {"ticker": "064760", "name": "티씨케이", "market": "KOSDAQ", "category": "materials"},
    {"ticker": "183300", "name": "코미코", "market": "KOSDAQ", "category": "materials"},
    {"ticker": "059090", "name": "미코", "market": "KOSDAQ", "category": "materials"},
    {"ticker": "101160", "name": "월덱스", "market": "KOSDAQ", "category": "materials"},
    {"ticker": "036200", "name": "유니셈", "market": "KOSDAQ", "category": "materials"},
    {"ticker": "014680", "name": "한솔케미칼", "market": "KOSPI", "category": "materials"},
    {"ticker": "092070", "name": "디엔에프", "market": "KOSDAQ", "category": "materials"},
    {"ticker": "074600", "name": "원익QnC", "market": "KOSDAQ", "category": "materials"},
    {"ticker": "089010", "name": "켐트로닉스", "market": "KOSDAQ", "category": "materials"},
    {"ticker": "170920", "name": "엘티씨", "market": "KOSDAQ", "category": "materials"},
    {"ticker": "281740", "name": "레이크머티리얼즈", "market": "KOSDAQ", "category": "materials"},
    {"ticker": "067310", "name": "하나마이크론", "market": "KOSDAQ", "category": "components"},
    {"ticker": "058470", "name": "리노공업", "market": "KOSDAQ", "category": "components"},
    {"ticker": "095340", "name": "ISC", "market": "KOSDAQ", "category": "components"},
    {"ticker": "222800", "name": "심텍", "market": "KOSDAQ", "category": "components"},
    {"ticker": "356860", "name": "티엘비", "market": "KOSDAQ", "category": "components"},
    {"ticker": "007660", "name": "이수페타시스", "market": "KOSPI", "category": "components"},
    {"ticker": "078350", "name": "한양디지텍", "market": "KOSDAQ", "category": "components"},
    {"ticker": "131370", "name": "네오셈", "market": "KOSDAQ", "category": "components"},
    {"ticker": "052670", "name": "티에프이", "market": "KOSDAQ", "category": "components"},
    {"ticker": "036540", "name": "SFA반도체", "market": "KOSDAQ", "category": "components"},
    {"ticker": "382800", "name": "큐알티", "market": "KOSDAQ", "category": "components"},
    {"ticker": "091160", "name": "KODEX 반도체", "market": "ETF", "category": "etf"},
    {"ticker": "000150", "name": "두산", "market": "KOSPI", "category": "indirect"},
    {"ticker": "009150", "name": "삼성전기", "market": "KOSPI", "category": "indirect"},
    {"ticker": "402340", "name": "SK스퀘어", "market": "KOSPI", "category": "indirect"},
]

CATEGORY_LABELS = {
    "fabrication": "반도체 제조/설계",
    "equipment": "반도체 장비",
    "materials": "반도체 소재",
    "components": "반도체 부품/후공정",
    "etf": "ETF",
    "indirect": "간접 관련",
}

CATEGORY_ORDER = list(CATEGORY_LABELS.keys())

_price_cache: dict[str, dict] = {}
_price_cache_time: float = 0
PRICE_CACHE_TTL = 10


@router.post("/seed", status_code=201)
async def seed_sector_stocks(db: AsyncSession = Depends(get_db)):
    """Seed all semiconductor sector stocks into the DB."""
    rows = [
        {
            "ticker": s["ticker"],
            "name": s["name"],
            "market": s["market"],
            "category": s["category"],
            "is_active": True,
        }
        for s in SECTOR_STOCKS
    ]
    count = await stock_crud.upsert_stocks(db, rows)
    return {"status": "ok", "upserted": count, "total": len(rows)}


@router.get("/stocks")
async def list_sector_stocks(
    category: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """List all semiconductor sector stocks grouped by category."""
    stocks = await stock_crud.get_stocks_by_category(db, category)
    grouped: dict[str, list] = defaultdict(list)
    for s in stocks:
        grouped[s.category or "unknown"].append({
            "id": s.id,
            "ticker": s.ticker,
            "name": s.name,
            "market": s.market,
            "category": s.category,
        })
    result = []
    for cat in CATEGORY_ORDER:
        if cat in grouped:
            result.append({
                "category": cat,
                "label": CATEGORY_LABELS.get(cat, cat),
                "stocks": grouped[cat],
            })
    for cat, items in grouped.items():
        if cat not in CATEGORY_ORDER:
            result.append({"category": cat, "label": cat, "stocks": items})
    return result


@router.get("/prices")
async def get_sector_prices(db: AsyncSession = Depends(get_db)):
    """Batch fetch current prices for all sector stocks."""
    import time

    global _price_cache, _price_cache_time

    now = time.time()
    if _price_cache and (now - _price_cache_time) < PRICE_CACHE_TTL:
        return {"prices": _price_cache, "cached": True}

    stocks = await stock_crud.get_stocks_by_category(db)
    tickers = [s.ticker for s in stocks]

    try:
        await kis_clients.auth.get_access_token()
    except Exception as e:
        logger.error("Failed to get access token for sector prices: %s", e)
        if _price_cache:
            return {"prices": _price_cache, "cached": True, "error": str(e)}
        return {"prices": {}, "cached": False, "error": str(e)}

    sem = asyncio.Semaphore(15)

    async def fetch_one(ticker: str) -> tuple[str, dict]:
        async with sem:
            try:
                data = await kis_clients.market.get_current_price(ticker)
                return ticker, data
            except Exception as e:
                logger.debug("Price fetch failed for %s: %s", ticker, e)
                return ticker, {
                    "ticker": ticker,
                    "price": 0,
                    "change": 0,
                    "change_pct": 0.0,
                    "volume": 0,
                    "high": 0,
                    "low": 0,
                    "open": 0,
                }

    results = await asyncio.gather(*[fetch_one(t) for t in tickers])
    price_map = {ticker: data for ticker, data in results}

    _price_cache = price_map
    _price_cache_time = now

    return {"prices": price_map, "cached": False}


@router.get("/candles/batch")
async def get_sector_candles_batch(
    timeframe: str = Query("D", description="D=일봉, W=주봉, M=월봉"),
    limit: int = Query(200, le=1000),
    db: AsyncSession = Depends(get_db),
):
    """Batch-fetch candles for ALL sector stocks in a single DB query."""
    import time as _time

    t0 = _time.monotonic()
    stocks = await stock_crud.get_stocks_by_category(db)
    if not stocks:
        return {}

    stock_map = {s.id: s.ticker for s in stocks}
    stock_ids = list(stock_map.keys())

    candles = await candle_crud.get_candles_batch(db, stock_ids, timeframe, limit)

    grouped: dict[str, dict[str, Any]] = defaultdict(dict)
    for c in candles:
        ticker = stock_map.get(c.stock_id)
        if not ticker:
            continue
        key = c.open_time.strftime("%Y-%m-%d")
        existing = grouped[ticker].get(key)
        if existing is None or c.open_time > existing.open_time:
            grouped[ticker][key] = c

    result: dict[str, list] = {}
    for ticker, date_map in grouped.items():
        sorted_candles = sorted(date_map.values(), key=lambda c: c.open_time)
        result[ticker] = [
            {
                "open_time": c.open_time.strftime("%Y-%m-%d"),
                "open": c.open,
                "high": c.high,
                "low": c.low,
                "close": c.close,
                "volume": c.volume,
            }
            for c in sorted_candles
        ]

    elapsed = (_time.monotonic() - t0) * 1000
    logger.info(
        "Batch candles: %d stocks, tf=%s, %d total candles in %.0fms",
        len(result), timeframe, sum(len(v) for v in result.values()), elapsed,
    )
    return result


@router.get("/candles/{ticker}")
async def get_sector_candles(
    ticker: str,
    timeframe: str = Query("D", description="D=일봉, W=주봉, M=월봉"),
    limit: int = Query(200, le=1000),
    db: AsyncSession = Depends(get_db),
):
    """Get candle data for a sector stock (D/W/M all stored in DB)."""
    stock = await stock_crud.get_stock_by_ticker(db, ticker)
    if not stock:
        return []

    candles = await candle_crud.get_candles(db, stock.id, timeframe, limit=limit)
    candles.sort(key=lambda c: c.open_time)

    seen: dict[str, object] = {}
    for c in candles:
        key = c.open_time.strftime("%Y-%m-%d")
        if key not in seen or c.open_time > seen[key].open_time:
            seen[key] = c
    deduped = sorted(seen.values(), key=lambda c: c.open_time)

    return [
        {
            "open_time": c.open_time.strftime("%Y-%m-%d"),
            "open": c.open,
            "high": c.high,
            "low": c.low,
            "close": c.close,
            "volume": c.volume,
        }
        for c in deduped
    ]


MA_PERIODS = [5, 10, 20, 60, 120]
MA_CLOSE_THRESHOLD = 5.0


@router.get("/signals")
async def get_sector_signals(db: AsyncSession = Depends(get_db)):
    """Compute signal panel data: multi-MA proximity and support strength."""
    import time as _time

    t0 = _time.monotonic()
    stocks = await stock_crud.get_stocks_by_category(db)
    if not stocks:
        return {"ma_proximity": [], "support_strength": []}

    stock_map = {s.id: s for s in stocks}
    stock_ids = list(stock_map.keys())

    all_candles = await candle_crud.get_candles_batch(db, stock_ids, "D", 200)

    candles_by_stock: dict[int, list] = defaultdict(list)
    for c in all_candles:
        candles_by_stock[c.stock_id].append(c)

    ma_proximity_list = []
    support_rankings = []

    for stock_id, candles in candles_by_stock.items():
        stock = stock_map.get(stock_id)
        if not stock or len(candles) < 5:
            continue

        candles.sort(key=lambda c: c.open_time)
        closes = [c.close for c in candles]
        current_price = closes[-1]

        ma_gaps = []
        for period in MA_PERIODS:
            if len(closes) < period:
                continue
            ma_val = sum(closes[-period:]) / period
            gap_pct = ((current_price - ma_val) / ma_val) * 100
            ma_gaps.append({
                "period": period,
                "ma": round(ma_val, 0),
                "gap_pct": round(gap_pct, 2),
            })

        if not ma_gaps:
            continue

        close_count = sum(1 for g in ma_gaps if abs(g["gap_pct"]) <= MA_CLOSE_THRESHOLD)
        min_abs_gap = min(abs(g["gap_pct"]) for g in ma_gaps)

        ma_proximity_list.append({
            "ticker": stock.ticker,
            "name": stock.name,
            "category": stock.category,
            "price": current_price,
            "ma_gaps": ma_gaps,
            "close_count": close_count,
            "min_gap": round(min_abs_gap, 2),
        })

        if len(candles) >= 60:
            recent = candles[-60:]
            support_score = _calc_support_strength(recent)
            if support_score["score"] > 0:
                support_rankings.append({
                    "ticker": stock.ticker,
                    "name": stock.name,
                    "category": stock.category,
                    "score": support_score["score"],
                    "support_price": support_score["support_price"],
                    "test_count": support_score["test_count"],
                    "avg_bounce_pct": support_score["avg_bounce_pct"],
                })

    ma_proximity_list.sort(key=lambda x: (-x["close_count"], x["min_gap"]))

    support_rankings.sort(key=lambda x: x["score"], reverse=True)

    elapsed = (_time.monotonic() - t0) * 1000
    logger.info("Signals computed in %.0fms for %d stocks", elapsed, len(stocks))

    return {
        "ma_proximity": ma_proximity_list[:20],
        "support_strength": support_rankings[:20],
    }


def _calc_support_strength(candles: list) -> dict:
    """Calculate support strength score for a stock based on recent candles."""
    if len(candles) < 10:
        return {"score": 0, "support_price": 0, "test_count": 0, "avg_bounce_pct": 0}

    lows = [c.low for c in candles]
    closes = [c.close for c in candles]

    min_low = min(lows)
    max_low = max(lows)
    if max_low == 0:
        return {"score": 0, "support_price": 0, "test_count": 0, "avg_bounce_pct": 0}

    bin_size = max(min_low * 0.02, 1)
    bins: dict[int, list[int]] = defaultdict(list)

    for i, low in enumerate(lows):
        bin_idx = int(low / bin_size)
        bins[bin_idx].append(i)

    threshold = min_low + (max_low - min_low) * 0.2
    best_bin = -1
    best_count = 0
    for bin_idx, indices in bins.items():
        bin_price = bin_idx * bin_size
        if bin_price <= threshold and len(indices) > best_count:
            best_count = len(indices)
            best_bin = bin_idx

    if best_count < 2:
        return {"score": 0, "support_price": 0, "test_count": 0, "avg_bounce_pct": 0}

    support_price = best_bin * bin_size
    test_indices = bins[best_bin]

    bounces = []
    for idx in test_indices:
        if idx + 3 < len(candles):
            bounce_high = max(closes[idx + 1: idx + 4])
            bounce_pct = ((bounce_high - lows[idx]) / lows[idx]) * 100 if lows[idx] > 0 else 0
            bounces.append(bounce_pct)

    avg_bounce = sum(bounces) / len(bounces) if bounces else 0
    score = round(best_count * avg_bounce, 1)

    return {
        "score": score,
        "support_price": round(support_price, 0),
        "test_count": best_count,
        "avg_bounce_pct": round(avg_bounce, 2),
    }


@router.post("/collect", status_code=202)
async def collect_sector_candles(
    background_tasks: BackgroundTasks,
    days: int = Query(365, description="Number of days to fetch"),
):
    """Trigger background collection of daily candles for all sector stocks."""
    background_tasks.add_task(_collect_candles_task, days)
    return {"status": "accepted", "message": f"Collecting {days} days of candles for all sector stocks"}


async def _collect_candles_task(days: int = 365):
    """Background task: fetch D/W/M candles for all sector stocks from KIS API."""
    logger.info("Starting sector candle collection (%d days, D/W/M)", days)

    try:
        await kis_clients.auth.get_access_token()
    except Exception as e:
        logger.error("Cannot collect candles, auth failed: %s", e)
        return

    now = datetime.now()
    end_date = now.strftime("%Y%m%d")

    daily_ranges: list[tuple[str, str]] = []
    chunk_days = 130
    for offset in range(0, days, chunk_days):
        end_dt = now - timedelta(days=offset)
        start_dt = now - timedelta(days=min(offset + chunk_days, days))
        daily_ranges.append((start_dt.strftime("%Y%m%d"), end_dt.strftime("%Y%m%d")))

    wm_start = (now - timedelta(days=days)).strftime("%Y%m%d")

    async with async_session_factory() as db:
        stocks = await stock_crud.get_stocks_by_category(db)
        total = len(stocks)
        success = 0
        failed = 0

        for i, stock in enumerate(stocks):
            total_candles = 0
            try:
                for start_date, end_dt_str in daily_ranges:
                    candles = await kis_clients.market.get_daily_candles(
                        stock.ticker, start_date=start_date,
                        end_date=end_dt_str, period="D",
                    )
                    if candles:
                        rows = [
                            {"stock_id": stock.id, "timeframe": "D",
                             "open_time": c["open_time"], "open": c["open"],
                             "high": c["high"], "low": c["low"],
                             "close": c["close"], "volume": c["volume"]}
                            for c in candles
                        ]
                        await candle_crud.upsert_candles(db, rows)
                        total_candles += len(candles)
                    await asyncio.sleep(0.1)

                w_candles = await kis_clients.market.get_daily_candles(
                    stock.ticker, start_date=wm_start, end_date=end_date, period="W",
                )
                if w_candles:
                    rows = [
                        {"stock_id": stock.id, "timeframe": "W",
                         "open_time": c["open_time"], "open": c["open"],
                         "high": c["high"], "low": c["low"],
                         "close": c["close"], "volume": c["volume"]}
                        for c in w_candles
                    ]
                    await candle_crud.upsert_candles(db, rows)
                    total_candles += len(w_candles)
                await asyncio.sleep(0.1)

                m_candles = await kis_clients.market.get_daily_candles(
                    stock.ticker, start_date=wm_start, end_date=end_date, period="M",
                )
                if m_candles:
                    rows = [
                        {"stock_id": stock.id, "timeframe": "M",
                         "open_time": c["open_time"], "open": c["open"],
                         "high": c["high"], "low": c["low"],
                         "close": c["close"], "volume": c["volume"]}
                        for c in m_candles
                    ]
                    await candle_crud.upsert_candles(db, rows)
                    total_candles += len(m_candles)
                await asyncio.sleep(0.1)

                await db.commit()
                success += 1
                logger.info(
                    "[%d/%d] %s (%s): %d candles (D+W+M)",
                    i + 1, total, stock.name, stock.ticker, total_candles,
                )
            except Exception as e:
                failed += 1
                logger.error("[%d/%d] %s failed: %s", i + 1, total, stock.name, e)
                await asyncio.sleep(0.5)

        logger.info(
            "Sector candle collection done: %d success, %d failed, %d total",
            success, failed, total,
        )


async def auto_collect_sector_candles():
    """Check if sector candles are stale and collect if needed."""
    try:
        async with async_session_factory() as db:
            stocks = await stock_crud.get_stocks_by_category(db)
            if not stocks:
                return

            sample = stocks[0]
            candles = await candle_crud.get_candles(db, sample.id, "D", limit=1)
            if candles:
                newest = candles[0].open_time.date()
                today = date.today()
                if newest >= today - timedelta(days=1):
                    logger.info("Sector candles are fresh (newest=%s), skip collection", newest)
                    return

        logger.info("Sector candles are stale, triggering background collection")
        await _collect_candles_task(days=400)
    except Exception:
        logger.exception("auto_collect_sector_candles failed")
