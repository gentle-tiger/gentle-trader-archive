from __future__ import annotations

from pydantic import BaseModel


class SettingUpdate(BaseModel):
    value: str


class SettingsUpdateBulk(BaseModel):
    settings: dict[str, str]


class SettingsResponse(BaseModel):
    settings: dict[str, str]
