"""Shared API utilities: error handling, retry, etc."""
from __future__ import annotations

import asyncio
import functools
import logging

from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)


async def retry_async(coro_factory, retries=2, delay=1.0):
    """Retry an async call with exponential backoff."""
    last_err = None
    for attempt in range(retries + 1):
        try:
            return await coro_factory()
        except Exception as e:
            last_err = e
            if attempt < retries:
                logger.warning("KIS API retry %d/%d: %s", attempt + 1, retries, e)
                await asyncio.sleep(delay * (attempt + 1))
    raise last_err


def kis_api_handler(error_msg: str = "KIS API 오류"):
    """Decorator that wraps KIS API endpoint errors into 502 JSONResponse."""
    def decorator(func):
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            try:
                return await func(*args, **kwargs)
            except Exception as e:
                logger.error("%s: %s", error_msg, e)
                return JSONResponse(
                    status_code=502,
                    content={"error": error_msg, "detail": str(e)},
                )
        return wrapper
    return decorator
