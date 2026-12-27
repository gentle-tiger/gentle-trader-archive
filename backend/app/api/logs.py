from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import get_db
from app.db.crud import logs as crud
from app.schemas.log import LogResponse

router = APIRouter()


@router.get("", response_model=list[LogResponse])
async def get_logs(
    level: str | None = Query(None),
    module: str | None = Query(None),
    limit: int = Query(200, le=1000),
    db: AsyncSession = Depends(get_db),
):
    return await crud.get_logs(db, level=level, module=module, limit=limit)


@router.delete("")
async def delete_logs(db: AsyncSession = Depends(get_db)):
    count = await crud.delete_logs(db)
    return {"deleted": count}
