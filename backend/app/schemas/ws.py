from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel


class WSEventType(str, Enum):
    CANDLE_UPDATE = "CANDLE_UPDATE"
    PRICE_TICK = "PRICE_TICK"
    POSITION_UPDATE = "POSITION_UPDATE"
    SIGNAL = "SIGNAL"
    ORDER_UPDATE = "ORDER_UPDATE"
    ORDER_FLOW = "ORDER_FLOW"
    TRADING_STATUS = "TRADING_STATUS"
    LOG = "LOG"
    STRATEGY_EVAL = "STRATEGY_EVAL"
    SUBSCRIBE = "SUBSCRIBE"
    UNSUBSCRIBE = "UNSUBSCRIBE"
    COMMAND = "COMMAND"
    PING = "PING"
    PONG = "PONG"


class WSMessage(BaseModel):
    event: WSEventType
    data: Any = None
    channel: str | None = None
