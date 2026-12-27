"""Background runner for insight generation and validation."""
from __future__ import annotations

import logging
from datetime import date

from app.config import get_settings
from app.db.base import async_session_factory
from app.db.crud import stocks as stock_crud
from app.db.crud.strategy_insights import bulk_create_insights
from app.strategy.insight_generator import InsightGenerator
from app.strategy.insight_validator import InsightValidator
from app.ws.manager import ws_manager

logger = logging.getLogger(__name__)


async def _get_trading_tickers() -> list[str]:
    """Load all trading-enabled stock tickers from DB."""
    async with async_session_factory() as db:
        stocks = await stock_crud.get_trading_stocks(db)
    return [s.ticker for s in stocks]


async def run_daily_insight_generation(trade_date: date | None = None) -> int:
    """Generate insights for a given trade date. Returns count created."""
    if trade_date is None:
        trade_date = date.today()

    mode = get_settings().trading_mode.value
    logger.info("Generating insights for %s (mode=%s)", trade_date, mode)

    tickers = await _get_trading_tickers()
    if not tickers:
        logger.warning("No trading-enabled stocks found, skipping insight generation")
        return 0

    total_count = 0
    all_insight_dicts: list[dict] = []

    for ticker in tickers:
        try:
            generator = InsightGenerator(ticker=ticker)
            insight_dicts = await generator.generate_daily_insights(trade_date, mode)

            if not insight_dicts:
                logger.debug("No insights generated for %s on %s", ticker, trade_date)
                continue

            async with async_session_factory() as db:
                created = await bulk_create_insights(db, insight_dicts)
                await db.commit()

            count = len(created)
            total_count += count
            all_insight_dicts.extend(insight_dicts)
            logger.info("Created %d insights for %s on %s", count, ticker, trade_date)

        except Exception:
            logger.exception(
                "Insight generation failed for %s on %s", ticker, trade_date
            )

    if total_count > 0:
        await ws_manager.broadcast("INSIGHT_GENERATED", {
            "trade_date": str(trade_date),
            "count": total_count,
            "types": list({d["insight_type"] for d in all_insight_dicts}),
        })

    logger.info(
        "Insight generation complete: %d insights for %d stocks on %s",
        total_count, len(tickers), trade_date,
    )
    return total_count


async def run_insight_validation() -> int:
    """Validate pending insights that are due. Returns count validated."""
    mode = get_settings().trading_mode.value
    logger.info("Running insight validation (mode=%s)", mode)

    tickers = await _get_trading_tickers()
    if not tickers:
        logger.warning("No trading-enabled stocks found, skipping insight validation")
        return 0

    total_count = 0

    for ticker in tickers:
        try:
            validator = InsightValidator(ticker=ticker)
            count = await validator.validate_pending_insights(mode)
            total_count += count

            if count > 0:
                logger.info("Validated %d insights for %s", count, ticker)

        except Exception:
            logger.exception("Insight validation failed for %s", ticker)

    if total_count > 0:
        logger.info("Total validated: %d insights across %d stocks", total_count, len(tickers))
        await ws_manager.broadcast("INSIGHT_VALIDATED", {
            "count": total_count,
        })

    return total_count
