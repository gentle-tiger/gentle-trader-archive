"""Background task runner for strategy analysis."""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from app.db.base import async_session_factory
from app.db.crud.strategy_analyses import update_analysis
from app.strategy.comprehensive_analyzer import ComprehensiveAnalyzer
from app.ws.manager import ws_manager

logger = logging.getLogger(__name__)


async def run_comprehensive_analysis(analysis_id: int) -> None:
    """Run comprehensive analysis as a background task."""
    async with async_session_factory() as db:
        await update_analysis(db, analysis_id, status="RUNNING")
        await db.commit()

    try:
        async with async_session_factory() as db:
            from app.db.models.strategy_analysis import StrategyAnalysis
            from sqlalchemy import select

            result = await db.execute(
                select(StrategyAnalysis).where(StrategyAnalysis.id == analysis_id)
            )
            analysis = result.scalar_one_or_none()
            if analysis is None:
                logger.error("Analysis %d not found", analysis_id)
                return
            ticker = analysis.ticker
            strategy_id = analysis.strategy_id

        analyzer = ComprehensiveAnalyzer(ticker=ticker)
        data = await analyzer.run()

        async with async_session_factory() as db:
            await update_analysis(
                db,
                analysis_id,
                status="COMPLETED",
                data=data,
                summary=data.get("summary", ""),
                completed_at=datetime.now(timezone.utc),
            )
            await db.commit()

        await ws_manager.broadcast("ANALYSIS_COMPLETE", {
            "analysis_id": analysis_id,
            "strategy_id": strategy_id,
            "status": "COMPLETED",
            "summary": data.get("summary", ""),
        })

        logger.info("Analysis %d completed for %s", analysis_id, ticker)

    except Exception as e:
        logger.error("Analysis %d failed: %s", analysis_id, e, exc_info=True)
        async with async_session_factory() as db:
            await update_analysis(
                db,
                analysis_id,
                status="FAILED",
                error_message=str(e),
                completed_at=datetime.now(timezone.utc),
            )
            await db.commit()

        await ws_manager.broadcast("ANALYSIS_COMPLETE", {
            "analysis_id": analysis_id,
            "strategy_id": strategy_id if "strategy_id" in dir() else None,
            "status": "FAILED",
            "error": str(e),
        })
