from __future__ import annotations

import enum
import time


class TradingState(str, enum.Enum):
    IDLE = "IDLE"
    STARTING = "STARTING"
    RUNNING = "RUNNING"
    STOPPING = "STOPPING"
    ERROR = "ERROR"


class StateMachine:
    """Trading engine state machine."""

    def __init__(self):
        self._state = TradingState.IDLE
        self._start_time: float | None = None
        self._last_signal: str | None = None
        self._current_price: float | None = None

    @property
    def state(self) -> TradingState:
        return self._state

    @property
    def is_running(self) -> bool:
        return self._state == TradingState.RUNNING

    @property
    def uptime_seconds(self) -> float | None:
        if self._start_time is None:
            return None
        return time.time() - self._start_time

    def start(self):
        self._state = TradingState.STARTING
        self._start_time = time.time()

    def set_running(self):
        self._state = TradingState.RUNNING

    def stop(self):
        self._state = TradingState.STOPPING

    def set_idle(self):
        self._state = TradingState.IDLE
        self._start_time = None

    def set_error(self):
        self._state = TradingState.ERROR

    def update_signal(self, signal: str):
        self._last_signal = signal

    def update_price(self, price: float):
        self._current_price = price

    def to_dict(self) -> dict:
        return {
            "is_running": self.is_running,
            "state": self._state.value,
            "mode": "MOCK",
            "uptime_seconds": self.uptime_seconds,
            "last_signal": self._last_signal,
            "current_price": self._current_price,
        }
