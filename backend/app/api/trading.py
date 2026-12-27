from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException

from app.config import TradingMode, get_settings, reload_settings
from app.schemas.trading import TradingStatusResponse, TradingModeRequest
from app.trading.engine import trading_engine
from app.ws.manager import ws_manager

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/status", response_model=TradingStatusResponse)
async def get_trading_status():
    return TradingStatusResponse(**trading_engine.status())


@router.post("/start")
async def start_trading():
    if trading_engine.is_running:
        raise HTTPException(400, "Trading engine is already running.")
    await trading_engine.start()
    return {"status": "started", "mode": get_settings().trading_mode.value}


@router.post("/stop")
async def stop_trading():
    if not trading_engine.is_running:
        raise HTTPException(400, "Trading engine is not running.")
    await trading_engine.stop()
    return {"status": "stopped"}


@router.post("/mode")
async def switch_mode(body: TradingModeRequest):
    if body.mode not in ("MOCK", "REAL"):
        raise HTTPException(400, "Invalid mode. Use MOCK or REAL.")
    if trading_engine.is_running:
        raise HTTPException(400, "Stop trading before switching mode.")

    new_mode = TradingMode(body.mode)
    reload_settings(new_mode)
    from app.api.client_manager import kis_clients
    kis_clients.reset()
    trading_engine.reload_clients()

    logger.info("Mode switched to %s", body.mode)
    await ws_manager.broadcast("TRADING_STATUS", trading_engine.status())
    return {"mode": body.mode}
