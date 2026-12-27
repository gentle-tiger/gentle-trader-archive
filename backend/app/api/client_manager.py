"""Centralized KIS API client manager."""
from __future__ import annotations

import logging
import time

from app.db.base import async_session_factory
from app.db.crud.api_logs import create_api_log, categorize_api_call
from app.kis.base_client import KISBaseClient
from app.kis.rest.auth import KISAuth
from app.kis.rest.balance import KISBalance
from app.kis.rest.market import KISMarket
from app.ws.manager import ws_manager

logger = logging.getLogger(__name__)


class KISClientManager:
    """Singleton manager for all KIS API clients."""

    def __init__(self):
        self._client: KISBaseClient | None = None
        self._auth: KISAuth | None = None
        self._market: KISMarket | None = None
        self._balance: KISBalance | None = None
        self._error_cache: dict | None = None
        self._error_until: float = 0
        self.ERROR_COOLDOWN = 30  # 초당 제한은 1초면 풀린다

    def _ensure_client(self) -> None:
        if self._client is None:
            self._client = KISBaseClient()
            self._client.set_log_callback(_log_api_call)
            self._auth = KISAuth(self._client)
            self._market = KISMarket(self._client)
            self._balance = KISBalance(self._client)

    @property
    def auth(self) -> KISAuth:
        self._ensure_client()
        return self._auth  # type: ignore

    @property
    def market(self) -> KISMarket:
        self._ensure_client()
        return self._market  # type: ignore

    @property
    def balance(self) -> KISBalance:
        self._ensure_client()
        return self._balance  # type: ignore

    def reset(self) -> None:
        """Reset all clients (call on mode switch)."""
        self._client = None
        self._auth = None
        self._market = None
        self._balance = None
        self._error_cache = None
        self._error_until = 0


    def get_cached_error(self) -> dict | None:
        """Return cached balance error if still in cooldown, else None."""
        if self._error_cache and time.time() < self._error_until:
            remaining = int(self._error_until - time.time())
            return {**self._error_cache, "cooldown": f"{remaining}초 후 재시도"}
        return None

    def cache_error(self, error_str: str) -> None:
        """Cache a balance error for circuit breaker cooldown."""
        if "OPSQ" in error_str or "EGW" in error_str or "쿨다운" in error_str:
            self._error_cache = {"error": "잔고 조회 실패", "detail": error_str}
            self._error_until = time.time() + self.ERROR_COOLDOWN
            logger.warning("잔고 조회 에러 캐싱 (%ds 쿨다운): %s", self.ERROR_COOLDOWN, error_str)

    def clear_error_cache(self) -> None:
        self._error_cache = None
        self._error_until = 0


kis_clients = KISClientManager()


_BROADCAST_ONLY_CATEGORIES = {"market", "realtime"}


async def _log_api_call(**kwargs):
    """Save API call log to DB (or broadcast-only for high-volume categories)."""
    try:
        category = categorize_api_call(kwargs["path"], kwargs.get("tr_id"))
        kwargs["category"] = category

        broadcast_data = {
            "method": kwargs["method"],
            "path": kwargs["path"],
            "tr_id": kwargs.get("tr_id"),
            "status_code": kwargs["status_code"],
            "success": kwargs["success"],
            "duration_ms": kwargs["duration_ms"],
            "summary": kwargs.get("summary", ""),
            "error_msg": kwargs.get("error_msg"),
            "category": category,
        }

        if category in _BROADCAST_ONLY_CATEGORIES:
            from datetime import datetime
            broadcast_data["id"] = 0
            broadcast_data["created_at"] = datetime.now().isoformat()
        else:
            async with async_session_factory() as db:
                log = await create_api_log(db, **kwargs)
                await db.commit()
                broadcast_data["id"] = log.id
                broadcast_data["created_at"] = (
                    log.created_at.isoformat() if log.created_at else None
                )

        await ws_manager.broadcast("API_LOG", broadcast_data, channel="api_log")
    except Exception:
        logger.debug("Failed to save API log", exc_info=True)
