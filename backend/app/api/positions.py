from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import get_db
from app.db.crud import positions as crud
from app.schemas.position import PositionResponse
from app.config import get_settings

router = APIRouter()


@router.get("", response_model=list[PositionResponse])
async def list_positions(
    mode: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    m = mode or get_settings().trading_mode.value
    return await crud.get_positions(db, mode=m)
