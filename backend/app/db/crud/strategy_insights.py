from __future__ import annotations

from datetime import date

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.strategy_insight import StrategyInsight


async def get_insights(
    db: AsyncSession,
    *,
    mode: str | None = None,
    insight_type: str | None = None,
    exclude_type: str | None = None,
    ticker: str | None = None,
    validation_status: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[StrategyInsight]:
    stmt = select(StrategyInsight)
    if mode:
        stmt = stmt.where(StrategyInsight.mode == mode)
    if insight_type:
        stmt = stmt.where(StrategyInsight.insight_type == insight_type)
    if exclude_type:
        stmt = stmt.where(StrategyInsight.insight_type != exclude_type)
    if ticker:
        stmt = stmt.where(StrategyInsight.ticker == ticker)
    if validation_status:
        stmt = stmt.where(StrategyInsight.validation_status == validation_status)
    if date_from:
        stmt = stmt.where(StrategyInsight.trade_date >= date_from)
    if date_to:
        stmt = stmt.where(StrategyInsight.trade_date <= date_to)
    stmt = stmt.order_by(StrategyInsight.trade_date.desc(), StrategyInsight.id.desc())
    stmt = stmt.limit(limit).offset(offset)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def get_insight_count(
    db: AsyncSession,
    *,
    mode: str | None = None,
    insight_type: str | None = None,
    exclude_type: str | None = None,
    ticker: str | None = None,
    validation_status: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> int:
    stmt = select(func.count(StrategyInsight.id))
    if mode:
        stmt = stmt.where(StrategyInsight.mode == mode)
    if insight_type:
        stmt = stmt.where(StrategyInsight.insight_type == insight_type)
    if exclude_type:
        stmt = stmt.where(StrategyInsight.insight_type != exclude_type)
    if ticker:
        stmt = stmt.where(StrategyInsight.ticker == ticker)
    if validation_status:
        stmt = stmt.where(StrategyInsight.validation_status == validation_status)
    if date_from:
        stmt = stmt.where(StrategyInsight.trade_date >= date_from)
    if date_to:
        stmt = stmt.where(StrategyInsight.trade_date <= date_to)
    result = await db.execute(stmt)
    return result.scalar() or 0


async def get_insight_by_id(db: AsyncSession, insight_id: int) -> StrategyInsight | None:
    stmt = select(StrategyInsight).where(StrategyInsight.id == insight_id)
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def create_insight(db: AsyncSession, **kwargs) -> StrategyInsight:
    insight = StrategyInsight(**kwargs)
    db.add(insight)
    await db.flush()
    await db.refresh(insight)
    return insight


async def bulk_create_insights(db: AsyncSession, items: list[dict]) -> list[StrategyInsight]:
    """Insert insights, skipping duplicates (same date + type + title)."""
    if not items:
        return []

    trade_dates = {item["trade_date"] for item in items}
    stmt = (
        select(
            StrategyInsight.trade_date,
            StrategyInsight.insight_type,
            StrategyInsight.title,
        )
        .where(StrategyInsight.trade_date.in_(trade_dates))
    )
    result = await db.execute(stmt)
    existing = {(row[0], row[1], row[2]) for row in result.fetchall()}

    new_items = [
        item for item in items
        if (item["trade_date"], item["insight_type"], item["title"]) not in existing
    ]

    if not new_items:
        return []

    insights = [StrategyInsight(**item) for item in new_items]
    db.add_all(insights)
    await db.flush()
    for ins in insights:
        await db.refresh(ins)
    return insights


async def update_insight(db: AsyncSession, insight_id: int, **kwargs) -> StrategyInsight | None:
    stmt = select(StrategyInsight).where(StrategyInsight.id == insight_id)
    result = await db.execute(stmt)
    insight = result.scalar_one_or_none()
    if insight is None:
        return None
    for key, value in kwargs.items():
        setattr(insight, key, value)
    await db.flush()
    return insight


async def get_pending_validations(db: AsyncSession, as_of_date: date | None = None) -> list[StrategyInsight]:
    if as_of_date is None:
        as_of_date = date.today()
    stmt = (
        select(StrategyInsight)
        .where(StrategyInsight.validation_status == "PENDING")
        .where(StrategyInsight.validate_after <= as_of_date)
        .order_by(StrategyInsight.trade_date.asc())
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def get_insight_summary(db: AsyncSession, mode: str | None = None) -> dict:
    base = select(func.count(StrategyInsight.id)).select_from(StrategyInsight)
    if mode:
        base = base.where(StrategyInsight.mode == mode)

    total = (await db.execute(base)).scalar() or 0

    validated_count = (await db.execute(
        base.where(StrategyInsight.validation_status == "VALIDATED")
    )).scalar() or 0

    invalidated_count = (await db.execute(
        base.where(StrategyInsight.validation_status == "INVALIDATED")
    )).scalar() or 0

    observing_count = (await db.execute(
        base.where(StrategyInsight.validation_status == "OBSERVING")
    )).scalar() or 0

    reverted_count = (await db.execute(
        base.where(StrategyInsight.validation_status == "REVERTED")
    )).scalar() or 0

    pending_count = (await db.execute(
        base.where(StrategyInsight.validation_status == "PENDING")
    )).scalar() or 0

    resolved = validated_count + invalidated_count + reverted_count
    hit_rate = round(validated_count / resolved * 100, 1) if resolved > 0 else 0.0

    avg_gap_stmt = select(func.avg(StrategyInsight.gap_amount)).select_from(StrategyInsight)
    if mode:
        avg_gap_stmt = avg_gap_stmt.where(StrategyInsight.mode == mode)
    avg_gap_stmt = avg_gap_stmt.where(StrategyInsight.gap_amount.is_not(None))
    avg_gap = (await db.execute(avg_gap_stmt)).scalar() or 0.0

    type_stmt = (
        select(StrategyInsight.insight_type, func.count(StrategyInsight.id))
        .select_from(StrategyInsight)
        .group_by(StrategyInsight.insight_type)
    )
    if mode:
        type_stmt = type_stmt.where(StrategyInsight.mode == mode)
    type_rows = (await db.execute(type_stmt)).all()
    type_distribution = {row[0]: row[1] for row in type_rows}

    return {
        "total": total,
        "validated": validated_count,
        "invalidated": invalidated_count,
        "observing": observing_count,
        "reverted": reverted_count,
        "pending": pending_count,
        "hit_rate": hit_rate,
        "avg_gap": round(float(avg_gap), 0),
        "type_distribution": type_distribution,
    }
