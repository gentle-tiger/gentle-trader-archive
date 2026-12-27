from __future__ import annotations

import logging

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)

TELEGRAM_API = "https://api.telegram.org"


class TelegramNotifier:
    """Send messages via Telegram Bot API."""

    def __init__(self):
        settings = get_settings()
        self._token = settings.telegram_bot_token
        self._chat_id = settings.telegram_chat_id
        self._enabled = bool(self._token and self._chat_id)
        self._client = httpx.AsyncClient(timeout=10.0)

    async def send(self, message: str, parse_mode: str = "HTML") -> bool:
        if not self._enabled:
            logger.debug("Telegram disabled (no token/chat_id)")
            return False

        try:
            resp = await self._client.post(
                f"{TELEGRAM_API}/bot{self._token}/sendMessage",
                json={
                    "chat_id": self._chat_id,
                    "text": message,
                    "parse_mode": parse_mode,
                },
            )
            resp.raise_for_status()
            logger.info("Telegram message sent")
            return True
        except Exception:
            logger.exception("Failed to send Telegram message")
            return False

    async def notify_signal(self, signal_type: str, ticker: str, price: float, detail: str = ""):
        msg = (
            f"<b>[{signal_type}]</b> {ticker}\n"
            f"Price: {price:,.0f}원\n"
            f"{detail}"
        )
        await self.send(msg)

    async def notify_order(self, order_type: str, ticker: str, price: float, qty: int, status: str):
        msg = (
            f"<b>[주문 {status}]</b> {order_type} {ticker}\n"
            f"{qty}주 @ {price:,.0f}원"
        )
        await self.send(msg)

    async def notify_error(self, module: str, error: str):
        msg = f"<b>[ERROR]</b> {module}\n{error}"
        await self.send(msg)

    async def close(self):
        await self._client.aclose()
