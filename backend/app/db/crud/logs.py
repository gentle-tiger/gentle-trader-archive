from __future__ import annotations

from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.log import Log


async def get_logs(
    db: AsyncSession,
    level: str | None = None,
    module: str | None = None,
    limit: int = 200,
) -> list[Log]:
    stmt = select(Log).order_by(Log.created_at.desc()).limit(limit)
    if level:
        stmt = stmt.where(Log.level == level.upper())
    if module:
        stmt = stmt.where(Log.module == module)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def create_log(
    db: AsyncSession, level: str, module: str, message: str, extra: dict | None = None
) -> Log:
    log = Log(level=level.upper(), module=module, message=message, extra=extra)
    db.add(log)
    await db.flush()
    return log


async def delete_logs(db: AsyncSession) -> int:
    stmt = delete(Log)
    result = await db.execute(stmt)
    await db.flush()
    return result.rowcount
