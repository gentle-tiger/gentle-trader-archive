"""Real-time tick volume accumulator with 1-minute OHLCV candle generation."""
from __future__ import annotations

import time
from collections import deque
from datetime import datetime


class TickAccumulator:
    """Accumulate real-time ticks into windows and detect volume surges."""

    def __init__(
        self,
        surge_multiplier: float = 2.5,
        window_sec: int = 60,
        history_windows: int = 10,
    ):
        self._surge_multiplier = surge_multiplier
        self._window_sec = window_sec
        self._history_windows = history_windows

        self._window_volume: int = 0
        self._window_start: float = time.monotonic()

        self._history: deque[int] = deque(maxlen=history_windows)

        self._candle_open: int | None = None
        self._candle_high: int = 0
        self._candle_low: int = 0
        self._candle_close: int = 0
        self._candle_volume: int = 0
        self._candle_start_time: datetime | None = None
        self._last_candle: dict | None = None

    def on_tick(self, price: int, volume: int) -> None:
        """Feed a single tick into the accumulator."""
        now = time.monotonic()

        if now - self._window_start >= self._window_sec:
            self._history.append(self._window_volume)
            self._flush_candle()
            self._window_volume = 0
            self._window_start = now

        self._window_volume += volume

        if self._candle_open is None:
            self._candle_open = price
            self._candle_high = price
            self._candle_low = price
            self._candle_start_time = datetime.now().replace(second=0, microsecond=0)
        if price > self._candle_high:
            self._candle_high = price
        if price < self._candle_low:
            self._candle_low = price
        self._candle_close = price
        self._candle_volume += volume

    def _flush_candle(self) -> None:
        """Finalize the current 1-minute candle and store it."""
        if self._candle_open is None:
            return
        self._last_candle = {
            "open_time": self._candle_start_time,
            "open": self._candle_open,
            "high": self._candle_high,
            "low": self._candle_low,
            "close": self._candle_close,
            "volume": self._candle_volume,
        }
        self._candle_open = None
        self._candle_high = 0
        self._candle_low = 0
        self._candle_close = 0
        self._candle_volume = 0
        self._candle_start_time = None

    def pop_candle(self) -> dict | None:
        """Return the last completed 1-minute candle and clear it."""
        candle = self._last_candle
        self._last_candle = None
        return candle

    @property
    def is_volume_surge(self) -> bool:
        """True if current window volume exceeds average * multiplier."""
        if len(self._history) < 2:
            return False
        avg = sum(self._history) / len(self._history)
        if avg <= 0:
            return False
        return self._window_volume > avg * self._surge_multiplier

    @property
    def current_volume(self) -> int:
        return self._window_volume

    @property
    def avg_volume(self) -> float:
        if not self._history:
            return 0.0
        return sum(self._history) / len(self._history)

    def reset(self) -> None:
        """Clear all accumulated data."""
        self._window_volume = 0
        self._window_start = time.monotonic()
        self._history.clear()
        self._candle_open = None
        self._candle_high = 0
        self._candle_low = 0
        self._candle_close = 0
        self._candle_volume = 0
        self._candle_start_time = None
        self._last_candle = None
