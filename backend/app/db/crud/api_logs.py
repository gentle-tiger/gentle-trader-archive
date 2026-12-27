from __future__ import annotations

from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.api_log import ApiLog


def categorize_api_call(path: str, tr_id: str | None = None) -> str:
    """Classify an API call into a category based on path/tr_id."""
    p = path.lower()
    if "/oauth2/tokenp" in p or p == "db/token":
        return "auth"
    if "/oauth2/approval" in p:
        return "realtime"
    if any(k in p for k in ("inquire-price", "inquire-daily", "inquire-time", "chartprice")):
        return "market"
    if any(k in p for k in ("inquire-balance", "inquire-psbl")):
        return "account"
    if any(k in p for k in ("order-cash", "order-rvsecncl", "order")):
        return "order"
    return "etc"


async def get_api_logs(
    db: AsyncSession,
    success_only: bool | None = None,
    category: str | None = None,
    limit: int = 100,
) -> list[ApiLog]:
    stmt = select(ApiLog).order_by(ApiLog.created_at.desc()).limit(limit)
    if success_only is True:
        stmt = stmt.where(ApiLog.success == True)
    elif success_only is False:
        stmt = stmt.where(ApiLog.success == False)
    if category:
        stmt = stmt.where(ApiLog.category == category)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def create_api_log(
    db: AsyncSession,
    *,
    method: str,
    path: str,
    tr_id: str | None = None,
    status_code: int,
    success: bool,
    duration_ms: float,
    summary: str = "",
    error_msg: str | None = None,
    category: str | None = None,
) -> ApiLog:
    log = ApiLog(
        method=method,
        path=path,
        tr_id=tr_id,
        status_code=status_code,
        success=success,
        duration_ms=duration_ms,
        summary=summary,
        error_msg=error_msg,
        category=category or categorize_api_call(path, tr_id),
    )
    db.add(log)
    await db.flush()
    return log


async def delete_api_logs(db: AsyncSession) -> int:
    stmt = delete(ApiLog)
    result = await db.execute(stmt)
    await db.flush()
    return result.rowcount


async def cleanup_old_logs(
    db: AsyncSession,
    category: str,
    keep: int = 100,
) -> int:
    """Delete old logs for a category, keeping only the latest `keep` rows."""
    cutoff_stmt = (
        select(ApiLog.id)
        .where(ApiLog.category == category)
        .order_by(ApiLog.created_at.desc())
        .offset(keep)
        .limit(1)
    )
    result = await db.execute(cutoff_stmt)
    cutoff_id = result.scalar_one_or_none()
    if cutoff_id is None:
        return 0

    del_stmt = (
        delete(ApiLog)
        .where(ApiLog.category == category)
        .where(ApiLog.id <= cutoff_id)
    )
    del_result = await db.execute(del_stmt)
    await db.flush()
    return del_result.rowcount
