from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime, time as dtime

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import router as api_router
from app.ws.router import router as ws_router
from app.config import get_settings
from app.db.base import engine, async_session_factory
from app.db.crud.settings import init_default_settings
from app.api.client_manager import kis_clients
from app.trading.engine import trading_engine

logger = logging.getLogger(__name__)

# 08:00~15:30 사이 트레이딩 OFF면 5분마다 자동 시작
AUTO_START_FROM = dtime(8, 0)
AUTO_START_UNTIL = dtime(15, 30)
AUTO_START_CHECK_INTERVAL = 300


async def _auto_trading_watchdog():
    """장 시간 중 트레이딩이 꺼져 있으면 자동으로 켠다."""
    while True:
        try:
            await asyncio.sleep(AUTO_START_CHECK_INTERVAL)
            now = datetime.now().time()
            if AUTO_START_FROM <= now <= AUTO_START_UNTIL:
                if not trading_engine.is_running:
                    logger.info("자동 트레이딩 시작 (watchdog: %s)", now.strftime("%H:%M"))
                    await trading_engine.start()
        except asyncio.CancelledError:
            break
        except Exception:
            logger.exception("auto_trading_watchdog 오류")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    logging.basicConfig(
        level=getattr(logging, settings.log_level, logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    logger.info(
        "Gentle Trader starting (mode=%s)", settings.trading_mode.value
    )

    async with async_session_factory() as session:
        await init_default_settings(session)
        await session.commit()

    scheduler_task = asyncio.create_task(kis_clients.auth.run_daily_scheduler())

    watchdog_task = (
        asyncio.create_task(_auto_trading_watchdog())
        if settings.auto_start_trading
        else None
    )

    now = datetime.now().time()
    if (
        settings.auto_start_trading
        and AUTO_START_FROM <= now <= AUTO_START_UNTIL
        and not trading_engine.is_running
    ):
        logger.info("서버 시작 시 장 시간, 트레이딩 자동 시작")
        asyncio.create_task(trading_engine.start())

    from app.api.sector import auto_collect_sector_candles
    asyncio.create_task(auto_collect_sector_candles())

    yield

    if watchdog_task is not None:
        watchdog_task.cancel()
    scheduler_task.cancel()
    if trading_engine.is_running:
        await trading_engine.stop()
    await engine.dispose()
    logger.info("Gentle Trader shutdown")


app = FastAPI(
    title="Gentle Trader",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)
app.include_router(ws_router)
