from fastapi import APIRouter

from app.api import stocks, candles, positions, orders, trades, backtests, settings, trading, logs, health, market, api_logs, balance, tf_breakdown, strategies, analyses, insights, review, sector, system_check

router = APIRouter(prefix="/api/v1")

router.include_router(market.router, prefix="/market", tags=["market"])
router.include_router(stocks.router, prefix="/stocks", tags=["stocks"])
router.include_router(candles.router, prefix="/candles", tags=["candles"])
router.include_router(positions.router, prefix="/positions", tags=["positions"])
router.include_router(orders.router, prefix="/orders", tags=["orders"])
router.include_router(trades.router, prefix="/trades", tags=["trades"])
router.include_router(backtests.router, prefix="/backtests", tags=["backtests"])
router.include_router(settings.router, prefix="/settings", tags=["settings"])
router.include_router(trading.router, prefix="/trading", tags=["trading"])
router.include_router(logs.router, prefix="/logs", tags=["logs"])
router.include_router(api_logs.router, prefix="/api-logs", tags=["api-logs"])
router.include_router(balance.router, prefix="/balance", tags=["balance"])
router.include_router(tf_breakdown.router, prefix="/tf-breakdown", tags=["tf-breakdown"])
router.include_router(strategies.router, prefix="/strategies", tags=["strategies"])
router.include_router(analyses.router, prefix="/strategies", tags=["analyses"])
router.include_router(insights.router, prefix="/insights", tags=["insights"])
router.include_router(review.router, prefix="/review", tags=["review"])
router.include_router(sector.router, prefix="/sector", tags=["sector"])
router.include_router(system_check.router, tags=["system-check"])
router.include_router(health.router, tags=["health"])
