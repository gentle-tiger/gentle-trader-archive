from __future__ import annotations

import logging
from datetime import date, time as dtime

logger = logging.getLogger(__name__)

# 08:50  Refresh KIS access token (expires every ~24 h)
TOKEN_REFRESH = dtime(8, 50)
MARKET_OPEN = dtime(9, 0)
FORCE_CANCEL_TIME = dtime(15, 25)
CLEANUP_TIME = dtime(15, 20)
MARKET_CLOSE = dtime(15, 30)


def is_trading_day(today: date | None = None) -> bool:
    """Return True if today is a weekday (Mon-Fri)."""
    d = today or date.today()
    return d.weekday() < 5


def is_market_hours(current_time: dtime) -> bool:
    """Return True when the strategy evaluation loop should be active."""
    return MARKET_OPEN <= current_time <= MARKET_CLOSE


def should_refresh_token(current_time: dtime) -> bool:
    """Return True during the pre-market token refresh window."""
    return TOKEN_REFRESH <= current_time < MARKET_OPEN


def should_cleanup(current_time: dtime) -> bool:
    """Return True when end-of-day cleanup should run."""
    return current_time >= CLEANUP_TIME


def is_new_trading_day(current_time: dtime) -> bool:
    """Return True in the early-morning window used to reset daily flags."""
    return current_time < dtime(6, 0)
