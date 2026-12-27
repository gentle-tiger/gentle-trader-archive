"""Daily review (복기) API: aggregates all data for post-market analysis."""
from __future__ import annotations

import json
import logging
from datetime import date

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import cast, Date
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.base import get_db
from app.db.crud.strategy_eval_logs import get_eval_logs_for_date, get_eval_summary_for_date
from app.db.crud.strategy_insights import get_insights
from app.db.crud.stocks import get_stock_by_ticker
from app.db.crud.tf_breakdown_events import (
    get_tf_events_for_date,
)
from app.db.crud.trades import get_trades
from app.db.crud import strategies as strategy_crud
from app.db.crud import settings as settings_crud

logger = logging.getLogger(__name__)
router = APIRouter()


def _build_tf_event_timeline(tf_events) -> list[dict]:
    """Build eval-like timeline entries from TF breakdown events."""
    timeline = []
    seen_minutes: set[str] = set()

    for ev in tf_events:
        if ev.event_at is None or ev.price <= 0:
            continue

        minute_key = ev.event_at.strftime("%H:%M")
        if minute_key in seen_minutes:
            continue
        seen_minutes.add(minute_key)

        timeline.append({
            "time": ev.event_at.isoformat(),
            "strategy": f"TF:{ev.trigger_tf}",
            "signal": "HOLD",
            "reason": f"{ev.event_type}"
                       + (f" ({ev.event_subtype})" if ev.event_subtype else ""),
            "price": ev.price,
            "position_qty": 0,
            "pnl_pct": None,
            "available_cash": None,
            "volume_surge": None,
            "mtf_summary": None,
            "metadata": {
                "source": "tf_breakdown_event",
                "trigger_tf": ev.trigger_tf,
                "event_type": ev.event_type,
                "event_subtype": ev.event_subtype,
                "ma_short_val": ev.ma_short_val,
                "ma_long_val": ev.ma_long_val,
                "price_vs_ma_short_pct": ev.price_vs_ma_short_pct,
                "break_count": ev.break_count,
                "hold_count": ev.hold_count,
            },
        })

    return timeline


def _build_tf_event_details(tf_events) -> list[dict]:
    """Build a detailed TF event list for the frontend."""
    details = []
    for ev in tf_events:
        if ev.event_at is None:
            continue
        details.append({
            "time": ev.event_at.isoformat(),
            "trigger_tf": ev.trigger_tf,
            "event_type": ev.event_type,
            "event_subtype": ev.event_subtype,
            "price": ev.price,
            "ma_short_val": ev.ma_short_val,
            "ma_long_val": ev.ma_long_val,
            "price_vs_ma_short_pct": ev.price_vs_ma_short_pct,
            "break_count": ev.break_count,
            "hold_count": ev.hold_count,
        })
    return details


@router.get("")
async def get_daily_review(
    target_date: date | None = Query(None, alias="date"),
    ticker: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """Full daily review package for 복기 page."""
    if target_date is None:
        target_date = date.today()

    mode = get_settings().trading_mode.value

    stock_id: int | None = None
    if ticker:
        stock = await get_stock_by_ticker(db, ticker)
        stock_id = stock.id if stock else None

    evals = await get_eval_logs_for_date(db, target_date, mode=mode, ticker=ticker)
    eval_summary = await get_eval_summary_for_date(db, target_date, mode=mode, ticker=ticker)

    tf_events = await get_tf_events_for_date(db, target_date, mode=mode, ticker=ticker)
    if not tf_events:
        tf_events = await get_tf_events_for_date(db, target_date, ticker=ticker)

    if evals:
        data_source = "eval_logs"
        eval_timeline = []
        for ev in evals:
            eval_timeline.append({
                "time": ev.evaluated_at.isoformat() if ev.evaluated_at else None,
                "strategy": ev.strategy_name,
                "signal": ev.signal,
                "reason": ev.reason,
                "price": ev.price,
                "position_qty": ev.position_qty,
                "pnl_pct": ev.pnl_pct,
                "available_cash": ev.available_cash,
                "volume_surge": ev.volume_surge,
                "mtf_summary": ev.mtf_summary,
                "metadata": ev.metadata_json,
            })
    elif tf_events:
        data_source = "tf_breakdown_events"
        eval_timeline = _build_tf_event_timeline(tf_events)
    else:
        data_source = "none"
        eval_timeline = []

    all_trades = await get_trades(db, mode=mode, limit=500, stock_id=stock_id)
    day_trades = [
        t for t in all_trades
        if t.executed_at and t.executed_at.date() == target_date
    ]

    insights = await get_insights(
        db, mode=mode, date_from=target_date, date_to=target_date, limit=50,
        ticker=ticker,
    )

    trade_list = []
    for t in day_trades:
        trade_list.append({
            "id": t.id,
            "type": t.trade_type,
            "price": float(t.price),
            "quantity": t.quantity,
            "commission": float(t.commission) if t.commission else 0,
            "tax": float(t.tax) if t.tax else 0,
            "pnl": float(t.realized_pnl) if t.realized_pnl else 0,
            "time": t.executed_at.isoformat() if t.executed_at else None,
        })

    insight_list = []
    for ins in insights:
        insight_list.append({
            "id": ins.id,
            "type": ins.insight_type,
            "title": ins.title,
            "description": ins.description,
            "hypothesis": ins.hypothesis,
            "gap_amount": ins.gap_amount,
            "confidence": ins.confidence,
            "validation_status": ins.validation_status,
            "ideal_scenario": ins.ideal_scenario,
            "expected_outcome": ins.expected_outcome,
        })

    total_pnl = sum(t["pnl"] for t in trade_list)
    total_commission = sum(t["commission"] for t in trade_list)
    total_tax = sum(t["tax"] for t in trade_list)
    buy_count = sum(1 for t in trade_list if t["type"] == "BUY")
    sell_count = sum(1 for t in trade_list if t["type"] == "SELL")

    if evals:
        prices = [ev.price for ev in evals if ev.price > 0]
    elif tf_events:
        prices = [ev.price for ev in tf_events if ev.price > 0]
    else:
        prices = []

    price_open = prices[0] if prices else 0
    price_close = prices[-1] if prices else 0
    price_high = max(prices) if prices else 0
    price_low = min(prices) if prices else 0

    tf_event_details = _build_tf_event_details(tf_events)

    active_strategies = await strategy_crud.get_strategies(
        db, mode=mode, status="ACTIVE", stock_id=stock_id,
    )
    strategy_params = []
    for s in active_strategies:
        strategy_params.append({
            "id": s.id,
            "name": s.name,
            "strategy_type": s.strategy_type,
            "params": s.params or {},
            "status": s.status,
        })

    return {
        "date": str(target_date),
        "mode": mode,
        "data_source": data_source,
        "summary": {
            "total_evals": eval_summary.get("total_evals", 0),
            "signal_counts": eval_summary.get("signal_counts", {}),
            "total_trades": len(trade_list),
            "buy_count": buy_count,
            "sell_count": sell_count,
            "total_pnl": round(total_pnl, 0),
            "total_commission": round(total_commission, 0),
            "total_tax": round(total_tax, 0),
            "net_profit": round(total_pnl - total_commission - total_tax, 0),
            "price_open": price_open,
            "price_close": price_close,
            "price_high": price_high,
            "price_low": price_low,
            "insight_count": len(insight_list),
            "tf_event_count": len(tf_events),
        },
        "eval_timeline": eval_timeline,
        "trades": trade_list,
        "insights": insight_list,
        "tf_events": tf_event_details,
        "strategy_params": strategy_params,
    }


@router.get("/dates")
async def get_available_dates(
    limit: int = Query(30, le=90),
    ticker: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """Get dates that have eval log OR TF event data, for date picker."""
    from sqlalchemy import func, select, literal_column
    from app.db.models.strategy_eval_log import StrategyEvalLog
    from app.db.models.tf_breakdown_event import TfBreakdownEvent
    from app.db.models.stock import Stock

    mode = get_settings().trading_mode.value

    eval_stmt = (
        select(
            cast(StrategyEvalLog.evaluated_at, Date).label("d"),
            func.count(StrategyEvalLog.id).label("eval_cnt"),
            literal_column("0").label("tf_cnt"),
        )
        .where(StrategyEvalLog.mode == mode)
        .group_by(cast(StrategyEvalLog.evaluated_at, Date))
    )
    if ticker:
        eval_stmt = eval_stmt.where(StrategyEvalLog.ticker == ticker)

    tf_stmt = (
        select(
            cast(TfBreakdownEvent.event_at, Date).label("d"),
            literal_column("0").label("eval_cnt"),
            func.count(TfBreakdownEvent.id).label("tf_cnt"),
        )
        .group_by(cast(TfBreakdownEvent.event_at, Date))
    )
    if ticker:
        tf_stmt = tf_stmt.where(TfBreakdownEvent.ticker == ticker)

    eval_result = await db.execute(
        eval_stmt.order_by(cast(StrategyEvalLog.evaluated_at, Date).desc()).limit(limit)
    )
    tf_result = await db.execute(
        tf_stmt.order_by(cast(TfBreakdownEvent.event_at, Date).desc()).limit(limit)
    )

    date_map: dict[str, dict] = {}
    for r in eval_result.all():
        if r.d is None:
            continue
        key = str(r.d)
        date_map.setdefault(key, {"eval_count": 0, "tf_event_count": 0})
        date_map[key]["eval_count"] = int(r.eval_cnt or 0)

    for r in tf_result.all():
        if r.d is None:
            continue
        key = str(r.d)
        date_map.setdefault(key, {"eval_count": 0, "tf_event_count": 0})
        date_map[key]["tf_event_count"] = int(r.tf_cnt or 0)

    sorted_dates = sorted(date_map.keys(), reverse=True)[:limit]

    if not ticker:
        eval_ticker_stmt = (
            select(
                cast(StrategyEvalLog.evaluated_at, Date).label("d"),
                StrategyEvalLog.ticker,
            )
            .where(StrategyEvalLog.mode == mode)
            .where(StrategyEvalLog.ticker.isnot(None))
            .distinct()
        )
        eval_ticker_rows = (await db.execute(eval_ticker_stmt)).all()

        tf_ticker_stmt = (
            select(
                cast(TfBreakdownEvent.event_at, Date).label("d"),
                TfBreakdownEvent.ticker,
            )
            .where(TfBreakdownEvent.ticker.isnot(None))
            .distinct()
        )
        tf_ticker_rows = (await db.execute(tf_ticker_stmt)).all()

        date_tickers: dict[str, set[str]] = {}
        for r in eval_ticker_rows:
            if r.d is None:
                continue
            date_tickers.setdefault(str(r.d), set()).add(r.ticker)
        for r in tf_ticker_rows:
            if r.d is None:
                continue
            date_tickers.setdefault(str(r.d), set()).add(r.ticker)

        all_tickers = set()
        for tset in date_tickers.values():
            all_tickers |= tset
        ticker_name_map: dict[str, str] = {}
        if all_tickers:
            stock_rows = (await db.execute(
                select(Stock.ticker, Stock.name).where(Stock.ticker.in_(all_tickers))
            )).all()
            for s in stock_rows:
                ticker_name_map[s.ticker] = s.name

        for d in sorted_dates:
            tset = date_tickers.get(d, set())
            date_map[d]["tickers"] = [
                {"ticker": t, "name": ticker_name_map.get(t, t)}
                for t in sorted(tset)
            ]

    return {
        "dates": [
            {"date": d, **date_map[d]}
            for d in sorted_dates
        ]
    }


_REVIEW_DONE_KEY = "review_done_dates"


class ReviewDoneBody(BaseModel):
    done: bool = True


@router.get("/done")
async def get_review_done(db: AsyncSession = Depends(get_db)):
    """Get map of dates marked as review-done."""
    raw = await settings_crud.get_setting(db, _REVIEW_DONE_KEY)
    if raw:
        try:
            dates = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            dates = []
    else:
        dates = []
    return {"dates": dates}


@router.put("/done/{review_date}")
async def set_review_done(
    review_date: str,
    body: ReviewDoneBody = ReviewDoneBody(),
    db: AsyncSession = Depends(get_db),
):
    """Toggle review-done status for a specific date."""
    raw = await settings_crud.get_setting(db, _REVIEW_DONE_KEY)
    try:
        dates: list[str] = json.loads(raw) if raw else []
    except (json.JSONDecodeError, TypeError):
        dates = []

    if body.done and review_date not in dates:
        dates.append(review_date)
        dates.sort(reverse=True)
    elif not body.done and review_date in dates:
        dates.remove(review_date)

    await settings_crud.set_setting(db, _REVIEW_DONE_KEY, json.dumps(dates))
    await db.commit()
    return {"date": review_date, "done": body.done, "dates": dates}
