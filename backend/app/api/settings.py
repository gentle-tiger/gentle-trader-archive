from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import get_db
from app.db.crud import settings as crud
from app.schemas.setting import SettingUpdate, SettingsUpdateBulk, SettingsResponse

router = APIRouter()


@router.get("", response_model=SettingsResponse)
async def get_settings(db: AsyncSession = Depends(get_db)):
    settings = await crud.get_all_settings(db)
    for key, (value, _) in crud.DEFAULT_SETTINGS.items():
        if key not in settings:
            settings[key] = value
    return SettingsResponse(settings=settings)


@router.put("", response_model=SettingsResponse)
async def update_settings_bulk(body: SettingsUpdateBulk, db: AsyncSession = Depends(get_db)):
    for key, value in body.settings.items():
        await crud.set_setting(db, key, value)
    all_settings = await crud.get_all_settings(db)
    return SettingsResponse(settings=all_settings)


@router.put("/{key}")
async def update_setting(key: str, body: SettingUpdate, db: AsyncSession = Depends(get_db)):
    setting = await crud.set_setting(db, key, body.value)
    return {"key": setting.key, "value": setting.value}
