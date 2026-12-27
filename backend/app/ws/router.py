from __future__ import annotations

import json
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.ws.manager import ws_manager

logger = logging.getLogger(__name__)
router = APIRouter()


@router.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws_manager.connect(ws)
    try:
        while True:
            raw = await ws.receive_text()
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                continue

            event = msg.get("event", "")
            data = msg.get("data")
            channel = msg.get("channel")

            if event == "PING":
                await ws_manager.send_personal(ws, "PONG", None)

            elif event == "SUBSCRIBE" and channel:
                ws_manager.subscribe(ws, channel)
                logger.info("Client subscribed to %s", channel)

            elif event == "UNSUBSCRIBE" and channel:
                ws_manager.unsubscribe(ws, channel)

            elif event == "COMMAND":
                command = data.get("command") if isinstance(data, dict) else data
                logger.info("WS command: %s", command)
                await ws_manager.broadcast(
                    "COMMAND_ACK", {"command": command, "status": "received"}
                )

    except WebSocketDisconnect:
        ws_manager.disconnect(ws)
