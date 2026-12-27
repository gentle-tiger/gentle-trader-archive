from __future__ import annotations

import enum
import os
from pathlib import Path
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class TradingMode(str, enum.Enum):
    MOCK = "MOCK"
    REAL = "REAL"


class SharedSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env.shared"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "postgresql+asyncpg://gentle:change-me@localhost:5432/gentle_trader"
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    trading_mode: TradingMode = TradingMode.MOCK
    # 켜면 장 시간(08:00~15:30)에 서버가 매매를 스스로 시작한다. 기본은 꺼짐.
    auto_start_trading: bool = False
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    log_level: str = "INFO"


class KISSettings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    kis_app_key: str = ""
    kis_app_secret: str = ""
    kis_account_no: str = ""
    kis_account_product: str = "01"
    kis_base_url: str = ""
    kis_ws_url: str = ""


def _load_kis(mode: TradingMode) -> KISSettings:
    env_file = ".env.mock" if mode == TradingMode.MOCK else ".env.real"
    return KISSettings(_env_file=str(PROJECT_ROOT / env_file))


class Settings(SharedSettings):
    kis: KISSettings | None = None

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.kis = _load_kis(self.trading_mode)


@lru_cache
def get_settings() -> Settings:
    return Settings()


def reload_settings(mode: TradingMode) -> Settings:
    """Clear cached settings, update env, and return fresh Settings for the new mode."""
    get_settings.cache_clear()
    os.environ["TRADING_MODE"] = mode.value
    return get_settings()
