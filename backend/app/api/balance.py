from __future__ import annotations

import logging

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.api.client_manager import kis_clients

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("")
async def get_balance():
    """Get account balance and holdings from KIS API."""
    cached = kis_clients.get_cached_error()
    if cached:
        return JSONResponse(status_code=502, content=cached)

    try:
        await kis_clients.auth.get_access_token()
        data = await kis_clients.balance.get_balance()
    except Exception as e:
        error_str = str(e)
        logger.error("Failed to get balance: %s", e)
        kis_clients.cache_error(error_str)
        return JSONResponse(
            status_code=502,
            content={"error": "잔고 조회 실패", "detail": error_str},
        )

    kis_clients.clear_error_cache()

    # 실제 보유 종목 평가액 합계 (T+2 미결제 매도대금 제외)
    stocks_eval = sum(
        h["current_price"] * h["quantity"] for h in data["holdings"]
    )
    return {
        "total_eval": data["total_eval"],
        "available_cash": data["available_cash"],
        "total_pnl": data["total_pnl"],
        "stocks_eval": stocks_eval,
        "holdings": data["holdings"],
    }
