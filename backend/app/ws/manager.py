from __future__ import annotations

import json
import logging
from typing import Any

from fastapi import WebSocket

logger = logging.getLogger(__name__)


class ConnectionManager:
    """Manages WebSocket connections to frontend clients."""

    def __init__(self):
        self._connections: list[WebSocket] = []
        self._subscriptions: dict[str, set[WebSocket]] = {}

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self._connections.append(ws)
        logger.info("Client connected (%d total)", len(self._connections))

    def disconnect(self, ws: WebSocket):
        if ws in self._connections:
            self._connections.remove(ws)
        for channel, subs in self._subscriptions.items():
            subs.discard(ws)
        logger.info("Client disconnected (%d total)", len(self._connections))

    def subscribe(self, ws: WebSocket, channel: str):
        if channel not in self._subscriptions:
            self._subscriptions[channel] = set()
        self._subscriptions[channel].add(ws)

    def unsubscribe(self, ws: WebSocket, channel: str):
        if channel in self._subscriptions:
            self._subscriptions[channel].discard(ws)

    async def broadcast(self, event: str, data: Any, channel: str | None = None):
        """Broadcast message to all connected or channel-subscribed clients."""
        msg = json.dumps({"event": event, "data": data, "channel": channel})

        targets = self._connections
        if channel and channel in self._subscriptions:
            targets = list(self._subscriptions[channel])

        disconnected = []
        for ws in targets:
            try:
                await ws.send_text(msg)
            except Exception:
                disconnected.append(ws)

        for ws in disconnected:
            self.disconnect(ws)

    async def send_personal(self, ws: WebSocket, event: str, data: Any):
        try:
            await ws.send_text(json.dumps({"event": event, "data": data}))
        except Exception:
            self.disconnect(ws)

    @property
    def connection_count(self) -> int:
        return len(self._connections)


ws_manager = ConnectionManager()
