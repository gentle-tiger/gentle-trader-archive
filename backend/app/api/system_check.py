"""System health check endpoint for pre-market infrastructure validation."""
from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import get_db
from app.db.models.strategy import Strategy
from app.db.models.daily_limit import DailyLimit
from app.db.crud.settings import get_setting
from app.db.crud.stocks import get_trading_stocks

router = APIRouter()


@router.get("/system-check")
async def system_check(
    ticker: str = Query(None, description="Check specific ticker, or all trading stocks if omitted"),
    db: AsyncSession = Depends(get_db),
):
    """Run pre-market infrastructure checks and return warnings."""
    warnings: list[dict] = []
    checks: list[dict] = []

    if ticker:
        stock_rows = await db.execute(
            text("SELECT id, ticker, name FROM stocks WHERE ticker = :t AND trading_enabled = true"),
            {"t": ticker},
        )
        target_stocks = [dict(r._mapping) for r in stock_rows.fetchall()]
    else:
        trading = await get_trading_stocks(db)
        target_stocks = [{"id": s.id, "ticker": s.ticker, "name": s.name} for s in trading]

    if not target_stocks:
        return {"status": "OK", "warnings": [], "checks": [{"name": "매매 활성 종목", "status": "NONE"}], "checked_at": date.today().isoformat()}

    daily_limit_raw = await get_setting(db, "daily_buy_limit")
    daily_limit = float(daily_limit_raw) if daily_limit_raw else 500_000

    for stock in target_stocks:
        stk_label = f"{stock['name']}({stock['ticker']})"

        latest_price_row = await db.execute(
            text(
                "SELECT c.close FROM candles c "
                "WHERE c.stock_id = :sid AND c.timeframe = 'D' "
                "ORDER BY c.open_time DESC LIMIT 1"
            ),
            {"sid": stock["id"]},
        )
        row = latest_price_row.first()
        latest_price = float(row[0]) if row else 0

        if latest_price > 0 and daily_limit < latest_price:
            warnings.append({
                "level": "CRITICAL",
                "category": "SETTINGS",
                "message": f"[{stk_label}] daily_buy_limit({daily_limit:,.0f}) < 현재가({latest_price:,.0f}), 1주도 매수 불가",
            })
            checks.append({"name": f"{stk_label} 매수 가능", "status": "FAIL"})
        else:
            checks.append({"name": f"{stk_label} 매수 가능", "status": "OK"})

        active_strategies = (
            await db.execute(
                select(Strategy).where(
                    Strategy.status == "ACTIVE",
                    Strategy.stock_id == stock["id"],
                )
            )
        ).scalars().all()

        three_days_ago = date.today() - timedelta(days=3)
        for strat in active_strategies:
            trade_count_row = await db.execute(
                text(
                    "SELECT COUNT(*) FROM trades "
                    "WHERE strategy_name = :name AND executed_at >= :since"
                ),
                {"name": strat.name, "since": three_days_ago},
            )
            count = trade_count_row.scalar() or 0
            if count == 0:
                warnings.append({
                    "level": "WARNING",
                    "category": "STRATEGY",
                    "message": f"[{stk_label}] {strat.name}: 최근 3일간 거래 0건, 전략 비활성 의심",
                })
                checks.append({"name": f"{strat.name} 활동", "status": "WARN"})
            else:
                checks.append({"name": f"{strat.name} 활동", "status": "OK"})

        if len(active_strategies) >= 2:
            sorted_strats = sorted(active_strategies, key=lambda s: s.priority)
            priority_info = ", ".join(f"{s.name}={s.priority}" for s in sorted_strats)
            checks.append({"name": f"{stk_label} 전략 우선순위", "status": "OK", "detail": priority_info})

        max_pos_raw = await get_setting(db, "max_total_position")
        max_pos = int(max_pos_raw) if max_pos_raw else 2
        required_funds = latest_price * max_pos if latest_price > 0 else 0

        if required_funds > 0 and daily_limit < required_funds:
            warnings.append({
                "level": "WARNING",
                "category": "FUND",
                "message": (
                    f"[{stk_label}] daily_buy_limit({daily_limit:,.0f}) < "
                    f"필요자금({required_funds:,.0f}, {max_pos}주), 전량 매수 불가"
                ),
            })
            checks.append({"name": f"{stk_label} 자금 충분성", "status": "WARN"})
        else:
            checks.append({"name": f"{stk_label} 자금 충분성", "status": "OK"})

    today = date.today()
    limit_row = await db.execute(
        select(DailyLimit).where(DailyLimit.trade_date == today)
    )
    today_limit = limit_row.scalar_one_or_none()
    if today_limit and today_limit.total_buy_amount >= today_limit.max_buy_amount:
        warnings.append({
            "level": "INFO",
            "category": "LIMIT",
            "message": f"오늘 매수 한도 이미 소진: {today_limit.total_buy_amount:,.0f}/{today_limit.max_buy_amount:,.0f}",
        })
        checks.append({"name": "일일 한도 잔여", "status": "WARN"})
    else:
        checks.append({"name": "일일 한도 잔여", "status": "OK"})

    try:
        from app.kis.base_client import KISBaseClient
        from app.kis.rest.auth import KISAuth

        kis_client = KISBaseClient()
        kis_auth = KISAuth(kis_client)
        if kis_auth.is_token_valid:
            checks.append({"name": "KIS 토큰 유효성", "status": "OK"})
        else:
            warnings.append({
                "level": "CRITICAL",
                "category": "KIS",
                "message": "KIS 접근 토큰이 유효하지 않음, 갱신 필요",
            })
            checks.append({"name": "KIS 토큰 유효성", "status": "FAIL"})
    except Exception as e:
        warnings.append({
            "level": "WARNING",
            "category": "KIS",
            "message": f"KIS 토큰 검증 실패: {e}",
        })
        checks.append({"name": "KIS 토큰 유효성", "status": "WARN"})

    try:
        from app.kis.rest.market import KISMarket

        kis_market = KISMarket(kis_client)
        test_ticker = target_stocks[0]["ticker"] if target_stocks else "005930"
        price_data = await kis_market.get_current_price(test_ticker)
        if price_data:
            checks.append({"name": "KIS REST API 연결", "status": "OK"})
        else:
            checks.append({"name": "KIS REST API 연결", "status": "WARN"})
    except Exception as e:
        warnings.append({
            "level": "WARNING",
            "category": "KIS",
            "message": f"KIS REST API 연결 실패: {e}",
        })
        checks.append({"name": "KIS REST API 연결", "status": "WARN"})

    try:
        from app.trading.engine import trading_engine

        if trading_engine.is_running:
            ws = trading_engine._kis_ws
            ws_connected = hasattr(ws, '_ws') and ws._ws is not None
            sub_count = len(ws._subscriptions) if hasattr(ws, '_subscriptions') else 0
            if ws_connected:
                checks.append({
                    "name": "WebSocket 연결",
                    "status": "OK",
                    "detail": f"구독 {sub_count}건",
                })
            else:
                warnings.append({
                    "level": "WARNING",
                    "category": "WS",
                    "message": "WebSocket 연결 끊김 (엔진 실행 중)",
                })
                checks.append({"name": "WebSocket 연결", "status": "WARN"})
        else:
            checks.append({"name": "WebSocket 연결", "status": "OK", "detail": "엔진 미실행"})
    except Exception:
        checks.append({"name": "WebSocket 연결", "status": "OK", "detail": "확인 불가"})

    has_warnings = len(warnings) > 0
    return {
        "status": "WARNING" if has_warnings else "OK",
        "warnings": warnings,
        "checks": checks,
        "checked_at": date.today().isoformat(),
    }
