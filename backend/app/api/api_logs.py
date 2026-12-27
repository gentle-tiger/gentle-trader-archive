from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import get_db
from app.db.crud.api_logs import get_api_logs, delete_api_logs

router = APIRouter()


@router.get("")
async def list_api_logs(
    success: bool | None = Query(None, description="Filter by success/failure"),
    category: str | None = Query(None, description="Filter by category: auth, market, account, order, realtime, etc"),
    limit: int = Query(100, le=500),
    db: AsyncSession = Depends(get_db),
):
    logs = await get_api_logs(db, success_only=success, category=category, limit=limit)
    return [
        {
            "id": l.id,
            "method": l.method,
            "path": l.path,
            "tr_id": l.tr_id,
            "status_code": l.status_code,
            "success": l.success,
            "duration_ms": l.duration_ms,
            "summary": l.summary,
            "error_msg": l.error_msg,
            "category": l.category,
            "created_at": l.created_at.isoformat() if l.created_at else None,
        }
        for l in logs
    ]


@router.delete("")
async def clear_api_logs(db: AsyncSession = Depends(get_db)):
    count = await delete_api_logs(db)
    await db.commit()
    return {"deleted": count}
