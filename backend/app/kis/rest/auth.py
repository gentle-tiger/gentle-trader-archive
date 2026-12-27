from __future__ import annotations

import asyncio
import datetime
import json
import logging
import time

from app.config import get_settings
from app.db.base import async_session_factory
from app.db.crud.settings import get_setting, set_setting
from app.db.crud.api_logs import create_api_log
from app.kis.base_client import KISBaseClient

logger = logging.getLogger(__name__)

DAILY_REFRESH_HOUR = 6


def _token_keys(mode: str) -> tuple[str, str]:
    """Return DB settings keys scoped by mode (MOCK / REAL)."""
    return f"kis_access_token_{mode}", f"kis_token_meta_{mode}"


def _seconds_until_next(hour: int) -> float:
    """Calculate seconds until next occurrence of given hour (KST)."""
    now = datetime.datetime.now()
    target = now.replace(hour=hour, minute=0, second=0, microsecond=0)
    if now >= target:
        target += datetime.timedelta(days=1)
    return (target - now).total_seconds()


class KISAuth:
    """Handles KIS OAuth token management."""

    _TOKEN_FAIL_COOLDOWN = 300

    def __init__(self, client: KISBaseClient):
        self._client = client
        self._client._auth = self
        self._token: str | None = None
        self._token_expires: float = 0
        self._approval_key: str | None = None
        self._token_fail_until: float = 0
        self._issued_date: str | None = None  # "YYYY-MM-DD", 당일 중복 발급 방지
        self._lock = asyncio.Lock()

    @property
    def is_token_valid(self) -> bool:
        return self._token is not None and time.time() < self._token_expires

    @property
    def _mode(self) -> str:
        return get_settings().trading_mode.value

    async def _load_token_from_db(self) -> bool:
        """DB에서 토큰 로드. 성공 시 API 로그에 기록."""
        mode = self._mode
        token_key, meta_key = _token_keys(mode)
        try:
            async with async_session_factory() as db:
                token = await get_setting(db, token_key)
                meta_str = await get_setting(db, meta_key)
                if token and meta_str:
                    meta = json.loads(meta_str)
                    expires_at = float(meta.get("expires_at", 0))
                    issued_date = meta.get("issued_date")
                    self._issued_date = issued_date
                    if time.time() < expires_at:
                        self._token = token
                        self._token_expires = expires_at
                        self._client._access_token = token
                        remaining = int(expires_at - time.time())
                        h, m = remaining // 3600, (remaining % 3600) // 60
                        logger.info("DB 토큰 로드 (만료까지 %d시간 %d분)", h, m)
                        try:
                            await create_api_log(
                                db, method="DB", path="db/token",
                                status_code=200, success=True, duration_ms=0,
                                summary=f"DB 토큰 사용 (만료까지 {h}시간 {m}분)",
                            )
                            await db.commit()
                        except Exception:
                            pass
                        return True
                    else:
                        logger.info("DB 토큰 만료됨 (issued_date=%s)", issued_date)
        except Exception:
            logger.debug("DB 토큰 로드 실패", exc_info=True)
        return False

    async def _save_token_to_db(self) -> None:
        """토큰을 DB에 저장 (issued_date 포함)."""
        if not self._token:
            return
        mode = self._mode
        token_key, meta_key = _token_keys(mode)
        today = datetime.date.today().isoformat()
        try:
            meta = json.dumps({
                "expires_at": self._token_expires,
                "issued_date": today,
            })
            async with async_session_factory() as db:
                await set_setting(db, token_key, self._token, "KIS access token")
                await set_setting(db, meta_key, meta, "KIS token metadata")
                await db.commit()
            self._issued_date = today
            logger.info("토큰 DB 저장 완료 (issued_date=%s)", today)
        except Exception:
            logger.debug("토큰 DB 저장 실패", exc_info=True)

    async def get_access_token(self) -> str:
        if self.is_token_valid:
            return self._token

        async with self._lock:
            # lock 대기 중 다른 코루틴이 이미 토큰 획득했을 수 있음
            if self.is_token_valid:
                return self._token

            if await self._load_token_from_db():
                return self._token

            if time.time() < self._token_fail_until:
                remaining = int(self._token_fail_until - time.time())
                raise RuntimeError(f"토큰 발급 쿨다운 중 ({remaining}초 후 재시도)")

            today = datetime.date.today().isoformat()
            if self._issued_date == today:
                raise RuntimeError(
                    f"오늘({today}) 이미 토큰 발급됨, DB에서 토큰을 찾을 수 없음, 수동 확인 필요"
                )

            try:
                data = await self._client._request(
                    "POST",
                    "/oauth2/tokenP",
                    json_body={
                        "grant_type": "client_credentials",
                        "appkey": self._client.kis.kis_app_key,
                        "appsecret": self._client.kis.kis_app_secret,
                    },
                )
            except Exception as e:
                self._token_fail_until = time.time() + self._TOKEN_FAIL_COOLDOWN
                logger.error("토큰 발급 실패, %d초 쿨다운: %s", self._TOKEN_FAIL_COOLDOWN, e)
                raise

            self._token = data["access_token"]
            expires_in = int(data.get("expires_in", 86400))
            self._token_expires = time.time() + expires_in
            self._client._access_token = self._token
            self._token_fail_until = 0
            self._issued_date = today
            logger.info("토큰 발급 완료 (유효기간 %d시간)", expires_in // 3600)

            await self._save_token_to_db()
            return self._token

    async def force_refresh(self) -> str:
        """06시 스케줄러용: 강제 토큰 갱신."""
        self._token = None
        self._token_expires = 0
        self._issued_date = None
        logger.info("토큰 강제 갱신 시작")
        return await self.get_access_token()

    async def run_daily_scheduler(self):
        """매일 06:00에 토큰 자동 갱신하는 백그라운드 태스크."""
        while True:
            wait_sec = _seconds_until_next(DAILY_REFRESH_HOUR)
            next_time = datetime.datetime.now() + datetime.timedelta(seconds=wait_sec)
            logger.info(
                "토큰 스케줄러: 다음 갱신 %s (%.0f초 후)",
                next_time.strftime("%m/%d %H:%M"), wait_sec,
            )
            await asyncio.sleep(wait_sec)
            try:
                await self.force_refresh()
                logger.info("06:00 토큰 자동 갱신 완료")
            except Exception:
                logger.error("06:00 토큰 자동 갱신 실패", exc_info=True)

    async def get_approval_key(self) -> str:
        """Get WebSocket approval key."""
        if self._approval_key:
            return self._approval_key

        data = await self._client._request(
            "POST",
            "/oauth2/Approval",
            json_body={
                "grant_type": "client_credentials",
                "appkey": self._client.kis.kis_app_key,
                "secretkey": self._client.kis.kis_app_secret,
            },
        )
        self._approval_key = data["approval_key"]
        logger.info("WS 승인키 발급 완료")
        return self._approval_key
