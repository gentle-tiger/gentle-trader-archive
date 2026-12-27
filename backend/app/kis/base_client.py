from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

import httpx

from app.config import get_settings, KISSettings, TradingMode
from app.kis.error_codes import (
    KISAPIError,
    KISTokenExpiredError,
    KISRateLimitError,
    KISTimeoutError,
    raise_kis_error,
)

logger = logging.getLogger(__name__)

_MAX_TOKEN_RETRIES = 1
_RATE_LIMIT_WAIT_SEC = 1.0

# 모의투자 초당 2건, 실전 초당 20건
_RATE_LIMITS = {TradingMode.MOCK: 2, TradingMode.REAL: 20}


class _RateLimiter:
    """Token bucket rate limiter for KIS API calls."""

    def __init__(self):
        self._lock = asyncio.Lock()
        self._last_call: float = 0

    async def acquire(self, mode: TradingMode) -> None:
        """Wait until we can make a KIS API call within rate limits."""
        min_interval = 1.0 / _RATE_LIMITS.get(mode, 2)
        async with self._lock:
            now = time.monotonic()
            elapsed = now - self._last_call
            if elapsed < min_interval:
                await asyncio.sleep(min_interval - elapsed)
            self._last_call = time.monotonic()


_rate_limiter = _RateLimiter()


class KISBaseClient:
    """Base HTTP client for Korea Investment & Securities REST API."""

    def __init__(self, kis: KISSettings | None = None):
        settings = get_settings()
        self.kis = kis or settings.kis
        self._access_token: str | None = None
        self._client = httpx.AsyncClient(
            base_url=self.kis.kis_base_url,
            timeout=30.0,
        )
        self._log_callback = None
        self._auth = None

    def set_log_callback(self, callback):
        """Set async callback for API logging: callback(method, path, tr_id, status, success, duration_ms, summary, error)"""
        self._log_callback = callback

    @property
    def _headers(self) -> dict[str, str]:
        h = {
            "content-type": "application/json; charset=utf-8",
            "appkey": self.kis.kis_app_key,
            "appsecret": self.kis.kis_app_secret,
        }
        if self._access_token:
            h["authorization"] = f"Bearer {self._access_token}"
        return h

    async def _request(
        self,
        method: str,
        path: str,
        *,
        tr_id: str = "",
        params: dict | None = None,
        json_body: dict | None = None,
    ) -> dict[str, Any]:
        """Send an HTTP request to KIS API with automatic error handling."""
        return await self._request_with_retry(
            method, path, tr_id=tr_id, params=params, json_body=json_body,
        )

    async def _request_with_retry(
        self,
        method: str,
        path: str,
        *,
        tr_id: str = "",
        params: dict | None = None,
        json_body: dict | None = None,
        _token_retried: bool = False,
        _rate_retried: bool = False,
    ) -> dict[str, Any]:
        headers = self._headers
        if tr_id:
            headers["tr_id"] = tr_id

        start = time.perf_counter()
        status_code = 0
        success = False
        summary = ""
        error_msg = None

        try:
            await _rate_limiter.acquire(get_settings().trading_mode)

            resp = await self._client.request(
                method,
                path,
                headers=headers,
                params=params,
                json=json_body,
            )
            status_code = resp.status_code
            data = resp.json()

            rt_cd = data.get("rt_cd")
            if rt_cd and rt_cd != "0":
                msg = data.get("msg1", "Unknown KIS API error")
                msg_cd = data.get("msg_cd", "")
                error_msg = f"[{msg_cd}] {msg}" if msg_cd else msg

                logger.error("KIS API error: %s (rt_cd=%s, msg_cd=%s)", msg, rt_cd, msg_cd)

                raise_kis_error(code=msg_cd, message=msg, response_data=data)

            resp.raise_for_status()
            success = True

            summary = self._build_summary(path, tr_id, data)

            return data

        except KISTokenExpiredError:
            if not _token_retried and self._auth:
                logger.info("Token expired, refreshing and retrying %s %s", method, path)
                self._auth._token = None
                self._auth._token_expires = 0
                await self._auth.get_access_token()
                return await self._request_with_retry(
                    method, path, tr_id=tr_id, params=params,
                    json_body=json_body, _token_retried=True,
                    _rate_retried=_rate_retried,
                )
            raise

        except KISRateLimitError:
            if not _rate_retried:
                logger.warning("Rate limited, waiting %.1fs before retry %s %s",
                               _RATE_LIMIT_WAIT_SEC, method, path)
                await asyncio.sleep(_RATE_LIMIT_WAIT_SEC)
                return await self._request_with_retry(
                    method, path, tr_id=tr_id, params=params,
                    json_body=json_body, _token_retried=_token_retried,
                    _rate_retried=True,
                )
            raise

        except KISTimeoutError as e:
            logger.error("KIS timeout [%s] %s %s, 직전 거래를 반드시 확인하세요!",
                         e.code, method, path)
            raise

        except KISAPIError:
            raise

        except Exception as e:
            if not error_msg:
                error_msg = str(e)
            if status_code == 0:
                status_code = 999
            raise

        finally:
            duration_ms = (time.perf_counter() - start) * 1000
            if self._log_callback:
                try:
                    await self._log_callback(
                        method=method,
                        path=path,
                        tr_id=tr_id or None,
                        status_code=status_code,
                        success=success,
                        duration_ms=round(duration_ms, 1),
                        summary=summary,
                        error_msg=error_msg,
                    )
                except Exception:
                    logger.debug("Failed to log API call", exc_info=True)

    def _build_summary(self, path: str, tr_id: str, data: dict) -> str:
        """Build a short human-readable summary of the API response."""
        if "/oauth2/tokenP" in path:
            return "토큰 발급 성공"
        if "/oauth2/Approval" in path:
            return "WS 승인키 발급"

        if "inquire-price" in path and "time" not in path:
            out = data.get("output", {})
            price = out.get("stck_prpr", "?")
            change = out.get("prdy_vrss", "?")
            return f"현재가 {int(price):,}원 (전일비 {int(change):+,})"

        if "inquire-daily-itemchartprice" in path:
            items = data.get("output2", [])
            period_map = {"D": "일봉", "W": "주봉", "M": "월봉"}
            return f"{period_map.get(tr_id[-1:], '캔들')} {len(items)}개 수신"

        if "inquire-time-itemchartprice" in path:
            items = data.get("output2", [])
            return f"분봉 {len(items)}개 수신"

        if "inquire-balance" in path:
            out2 = data.get("output2", [{}])
            info = out2[0] if out2 else {}
            cash = info.get("dnca_tot_amt", "?")
            return f"잔고 조회 (예수금 {int(cash):,}원)"

        if "order" in path.lower():
            out = data.get("output", {})
            order_no = out.get("ODNO", out.get("KRX_FWDG_ORD_ORGNO", "?"))
            return f"주문 응답 (주문번호 {order_no})"

        return f"{tr_id} 응답 수신"

    async def close(self):
        await self._client.aclose()
