from __future__ import annotations

import asyncio
import json
import logging
from typing import Callable, Awaitable

import websockets

from app.config import get_settings
from app.kis.rest.auth import KISAuth
from app.kis.websocket.handler import parse_kis_message
from app.kis.websocket.models import KISRealtimeTick
from app.kis.error_codes import OPSPCode, WS_SUCCESS_CODES, get_error_message

logger = logging.getLogger(__name__)


class KISWebSocketClient:
    """WebSocket client for KIS real-time data."""

    def __init__(self, auth: KISAuth):
        self._auth = auth
        self._ws = None
        self._running = False
        self._aes_key = ""
        self._aes_iv = ""
        self._subscriptions: set[str] = set()
        self._pending_subscriptions: set[str] = set()
        self._connected = asyncio.Event()
        self._tick_callbacks: list[Callable[[KISRealtimeTick], Awaitable[None]]] = []

    def on_tick(self, callback: Callable[[KISRealtimeTick], Awaitable[None]]):
        self._tick_callbacks.append(callback)

    async def subscribe(self, ticker: str, tr_id: str = "H0STCNT0"):
        """Subscribe to real-time data for a ticker."""
        key = f"{tr_id}:{ticker}"
        if not self._ws:
            # 아직 연결 전이면 모아 뒀다가 연결되면 보낸다
            self._pending_subscriptions.add(key)
            logger.info("Queued subscription (WS not ready): %s", key)
            return
        approval_key = await self._auth.get_approval_key()
        msg = {
            "header": {
                "approval_key": approval_key,
                "custtype": "P",
                "tr_type": "1",
                "content-type": "utf-8",
            },
            "body": {
                "input": {
                    "tr_id": tr_id,
                    "tr_key": ticker,
                }
            },
        }
        await self._ws.send(json.dumps(msg))
        self._subscriptions.add(key)
        self._pending_subscriptions.discard(key)
        logger.info("Subscribed: %s:%s", tr_id, ticker)

    async def unsubscribe(self, ticker: str, tr_id: str = "H0STCNT0"):
        """Unsubscribe from real-time data."""
        if not self._ws:
            return
        approval_key = await self._auth.get_approval_key()
        msg = {
            "header": {
                "approval_key": approval_key,
                "custtype": "P",
                "tr_type": "2",
                "content-type": "utf-8",
            },
            "body": {
                "input": {
                    "tr_id": tr_id,
                    "tr_key": ticker,
                }
            },
        }
        await self._ws.send(json.dumps(msg))
        self._subscriptions.discard(f"{tr_id}:{ticker}")
        logger.info("Unsubscribed: %s:%s", tr_id, ticker)

    async def connect(self):
        """Connect to KIS WebSocket and start listening."""
        settings = get_settings()
        ws_url = settings.kis.kis_ws_url
        self._running = True

        while self._running:
            try:
                async with websockets.connect(ws_url, ping_interval=30) as ws:
                    self._ws = ws
                    self._connected.set()
                    logger.info("KIS WebSocket connected: %s", ws_url)

                    pending = list(self._pending_subscriptions)
                    for sub in pending:
                        tr_id, ticker = sub.split(":", 1)
                        await self.subscribe(ticker, tr_id)

                    for sub in list(self._subscriptions):
                        tr_id, ticker = sub.split(":", 1)
                        await self.subscribe(ticker, tr_id)

                    async for raw_msg in ws:
                        if not self._running:
                            break

                        text = raw_msg if isinstance(raw_msg, str) else raw_msg.decode()

                        if '"tr_id":"PINGPONG"' in text:
                            await ws.send(text)
                            continue

                        if text.startswith("{"):
                            self._handle_ws_control_message(text)
                            continue

                        ticks = parse_kis_message(
                            text,
                            self._aes_key,
                            self._aes_iv,
                        )
                        for tick in ticks:
                            for cb in self._tick_callbacks:
                                try:
                                    await cb(tick)
                                except Exception:
                                    logger.exception("Tick callback error")

            except websockets.ConnectionClosed:
                self._ws = None
                self._connected.clear()
                logger.warning("KIS WebSocket disconnected, reconnecting in 5s...")
                await asyncio.sleep(5)
            except Exception:
                self._ws = None
                self._connected.clear()
                logger.exception("KIS WebSocket error, reconnecting in 10s...")
                await asyncio.sleep(10)

        self._ws = None
        self._connected.clear()
        logger.info("KIS WebSocket stopped")

    def _handle_ws_control_message(self, text: str) -> None:
        """Parse and log WebSocket control messages (OPSP codes)."""
        try:
            data = json.loads(text)
            header = data.get("header", {})
            msg_cd = header.get("msg_cd", "")
            msg = header.get("msg1", "")
            tr_id = header.get("tr_id", "")
            tr_key = data.get("body", {}).get("output", {}).get("tr_key", "")

            if msg_cd in WS_SUCCESS_CODES:
                logger.info("WS [%s] %s %s:%s", msg_cd, msg, tr_id, tr_key)
            elif msg_cd == OPSPCode.MAX_SUBSCRIBE_OVER.value:
                logger.error("WS [%s] 최대 구독 초과, %s", msg_cd, msg)
            elif msg_cd == OPSPCode.APPKEY_IN_USE.value:
                logger.error("WS [%s] AppKey 이미 사용 중, %s", msg_cd, msg)
            elif msg_cd.startswith("OPSP"):
                logger.warning("WS [%s] %s", msg_cd, msg or get_error_message(msg_cd))
            else:
                logger.debug("WS control message: %s", text[:200])
        except (json.JSONDecodeError, KeyError):
            logger.debug("WS non-JSON control message: %s", text[:200])

    async def disconnect(self):
        self._running = False
        if self._ws:
            await self._ws.close()
