from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.setting import Setting

DEFAULT_SETTINGS = {
    "trading_mode": ("MOCK", "Trading mode: MOCK or REAL"),
    "ma_short": ("5", "Short MA period"),
    "ma_long": ("20", "Long MA period"),
    "take_profit_pct": ("3.0", "Take profit percentage"),
    "stop_loss_pct": ("-5.0", "Stop loss percentage"),
    "max_add_buys": ("3", "Maximum additional buy count"),
    "add_buy_ratios": ("20,30,50", "Additional buy ratios (%)"),
    "daily_buy_limit": ("500000", "Daily max buy amount (KRW)"),
    "cash_reserve_pct": ("30", "Cash reserve percentage"),
    "bb_period": ("20", "Bollinger band period"),
    "bb_std": ("2.0", "Bollinger band std deviation"),
    "bb_squeeze_threshold": ("0.04", "BB squeeze threshold for sideways filter"),
}


async def get_all_settings(db: AsyncSession) -> dict[str, str]:
    stmt = select(Setting)
    result = await db.execute(stmt)
    return {s.key: s.value for s in result.scalars().all()}


async def get_setting(db: AsyncSession, key: str) -> str | None:
    stmt = select(Setting).where(Setting.key == key)
    result = await db.execute(stmt)
    setting = result.scalar_one_or_none()
    if setting:
        return setting.value
    default = DEFAULT_SETTINGS.get(key)
    return default[0] if default else None


async def set_setting(
    db: AsyncSession, key: str, value: str, description: str | None = None
) -> Setting:
    stmt = select(Setting).where(Setting.key == key)
    result = await db.execute(stmt)
    setting = result.scalar_one_or_none()
    if setting:
        setting.value = value
        if description:
            setting.description = description
    else:
        setting = Setting(key=key, value=value, description=description)
        db.add(setting)
    await db.flush()
    return setting


async def init_default_settings(db: AsyncSession) -> None:
    for key, (value, desc) in DEFAULT_SETTINGS.items():
        existing = await get_setting(db, key)
        stmt = select(Setting).where(Setting.key == key)
        result = await db.execute(stmt)
        if not result.scalar_one_or_none():
            db.add(Setting(key=key, value=value, description=desc))
    await db.flush()
