from __future__ import annotations

from datetime import date

from sqlalchemy import cast, Date, delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.tf_breakdown_event import TfBreakdownEvent


async def get_tf_breakdown_events(
    db: AsyncSession,
    *,
    mode: str | None = None,
    source: str | None = None,
    ticker: str | None = None,
    event_type: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[TfBreakdownEvent]:
    stmt = (
        select(TfBreakdownEvent)
        .order_by(TfBreakdownEvent.event_at.desc())
        .limit(limit)
        .offset(offset)
    )
    if mode:
        stmt = stmt.where(TfBreakdownEvent.mode == mode)
    if source:
        stmt = stmt.where(TfBreakdownEvent.source == source)
    if ticker:
        stmt = stmt.where(TfBreakdownEvent.ticker == ticker)
    if event_type:
        stmt = stmt.where(TfBreakdownEvent.event_type == event_type)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def create_tf_breakdown_event(db: AsyncSession, **kwargs) -> TfBreakdownEvent:
    event = TfBreakdownEvent(**kwargs)
    db.add(event)
    await db.flush()
    return event


async def bulk_create_tf_breakdown_events(
    db: AsyncSession, events: list[dict]
) -> int:
    objs = [TfBreakdownEvent(**e) for e in events]
    db.add_all(objs)
    await db.flush()
    return len(objs)


async def get_tf_breakdown_event_count(
    db: AsyncSession,
    *,
    mode: str | None = None,
    source: str | None = None,
    ticker: str | None = None,
) -> int:
    stmt = select(func.count(TfBreakdownEvent.id))
    if mode:
        stmt = stmt.where(TfBreakdownEvent.mode == mode)
    if source:
        stmt = stmt.where(TfBreakdownEvent.source == source)
    if ticker:
        stmt = stmt.where(TfBreakdownEvent.ticker == ticker)
    result = await db.execute(stmt)
    return result.scalar() or 0


async def get_tf_events_for_date(
    db: AsyncSession,
    target_date: date,
    *,
    mode: str | None = None,
    ticker: str | None = None,
) -> list[TfBreakdownEvent]:
    """Get all TF breakdown events for a specific date (for review fallback)."""
    stmt = (
        select(TfBreakdownEvent)
        .where(cast(TfBreakdownEvent.event_at, Date) == target_date)
        .order_by(TfBreakdownEvent.event_at.asc())
    )
    if mode:
        stmt = stmt.where(TfBreakdownEvent.mode == mode)
    if ticker:
        stmt = stmt.where(TfBreakdownEvent.ticker == ticker)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def get_tf_price_timeline_for_date(
    db: AsyncSession,
    target_date: date,
    *,
    mode: str | None = None,
    ticker: str | None = None,
    interval_minutes: int = 10,
) -> list[dict]:
    """Extract deduplicated price timeline from TF events."""
    events = await get_tf_events_for_date(
        db, target_date, mode=mode, ticker=ticker
    )
    if not events:
        return []

    buckets: dict[str, dict] = {}
    for ev in events:
        if ev.event_at is None or ev.price <= 0:
            continue
        minute = ev.event_at.minute
        bucket_min = (minute // interval_minutes) * interval_minutes
        bucket_key = ev.event_at.strftime(f"%H:{bucket_min:02d}")
        buckets[bucket_key] = {
            "time": ev.event_at.isoformat(),
            "price": ev.price,
            "event_type": ev.event_type,
            "trigger_tf": ev.trigger_tf,
        }

    return list(buckets.values())


async def get_tf_event_dates(
    db: AsyncSession,
    *,
    mode: str | None = None,
    limit: int = 30,
) -> list[dict]:
    """Get dates that have TF breakdown events, for date picker."""
    stmt = (
        select(
            cast(TfBreakdownEvent.event_at, Date).label("event_date"),
            func.count(TfBreakdownEvent.id).label("cnt"),
        )
        .group_by("event_date")
        .order_by(cast(TfBreakdownEvent.event_at, Date).desc())
        .limit(limit)
    )
    if mode:
        stmt = stmt.where(TfBreakdownEvent.mode == mode)
    result = await db.execute(stmt)
    rows = result.all()
    return [{"date": str(r.event_date), "event_count": r.cnt} for r in rows]


async def delete_tf_breakdown_events(
    db: AsyncSession,
    *,
    mode: str | None = None,
    source: str | None = None,
) -> int:
    stmt = delete(TfBreakdownEvent)
    if mode:
        stmt = stmt.where(TfBreakdownEvent.mode == mode)
    if source:
        stmt = stmt.where(TfBreakdownEvent.source == source)
    result = await db.execute(stmt)
    await db.flush()
    return result.rowcount
