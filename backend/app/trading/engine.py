from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, time as dtime

import pandas as pd
from dataclasses import dataclass, field

from app.config import get_settings
from app.db.base import async_session_factory
from app.db.crud import stocks as stock_crud
from app.db.crud import positions as position_crud
from app.db.crud import trades as trade_crud
from app.db.crud import logs as log_crud
from app.db.crud import strategies as strategy_crud
from app.db.crud.api_logs import create_api_log, categorize_api_call
from app.kis.base_client import KISBaseClient
from app.kis.rest.auth import KISAuth
from app.kis.rest.market import KISMarket
from app.kis.rest.order import KISOrder
from app.kis.rest.balance import KISBalance
from app.kis.websocket.client import KISWebSocketClient
from app.kis.websocket.models import KISRealtimeTick
from app.notifications.telegram import TelegramNotifier
from app.strategy.indicators import add_indicators
from app.strategy.signals import SignalType
from app.strategy.position_manager import PositionManager
from app.strategy.risk import RiskManager
from app.strategy.base_strategy import StrategyContext, StrategyResult, StrategySignal
from app.strategy.strategy_registry import create_strategy
from app.strategy.tick_accumulator import TickAccumulator
from app.trading.state import StateMachine
from app.trading.order_manager import OrderManager
from app.trading.scheduler import (
    is_market_hours,
    is_trading_day,
    should_cleanup,
    should_refresh_token,
    is_new_trading_day,
    MARKET_OPEN,
    FORCE_CANCEL_TIME,
)
from app.strategy.mtf_live_runner import MtfLiveRunner
from app.ws.manager import ws_manager

logger = logging.getLogger(__name__)


@dataclass
class StockState:
    """Per-stock runtime state for multi-stock trading."""

    ticker: str
    stock_id: int
    name: str
    allocation_pct: float
    mtf_runner: MtfLiveRunner | None = None
    daily_buy_blocked: bool = False
    signal_cooldown: dict = field(default_factory=dict)
    tick_acc: TickAccumulator = field(default_factory=TickAccumulator)
    debounce_60m_stable: bool | None = None
    debounce_60m_raw: bool | None = None
    debounce_60m_since: datetime | None = None
    last_weekly_save: datetime = field(default_factory=lambda: datetime.min)
    last_monthly_save: datetime = field(default_factory=lambda: datetime.min)
    tick_count: int = 0
    tick_high: int = 0
    tick_low: float = field(default_factory=lambda: float("inf"))
    tick_last_price: int = 0
    tick_last_flush: datetime = field(default_factory=datetime.now)
    daily_buy_limit: float = 0.0
    daily_bought_amount: float = 0.0


class TradingEngine:
    """Main auto-trading engine with multi-stock support."""

    def __init__(self):
        self._state = StateMachine()
        self._kis_client = KISBaseClient()
        self._kis_client.set_log_callback(self._api_log_callback)
        self._auth = KISAuth(self._kis_client)
        self._market = KISMarket(self._kis_client)
        self._order = KISOrder(self._kis_client)
        self._balance = KISBalance(self._kis_client)
        self._kis_ws = KISWebSocketClient(self._auth)
        self._telegram = TelegramNotifier()
        self._position_mgr = PositionManager()
        self._risk_mgr = RiskManager()
        self._order_mgr: OrderManager | None = None
        self._task: asyncio.Task | None = None
        self._ws_task: asyncio.Task | None = None
        self._stocks: dict[str, StockState] = {}
        self._ticker: str = ""
        self._stock_id: int | None = None
        self._cleanup_done_today = False
        self._force_cancel_done_today = False
        self._last_signal: SignalType = SignalType.NONE
        self._mtf_runner: MtfLiveRunner | None = None
        self._tick_count = 0
        self._tick_high = 0
        self._tick_low = float("inf")
        self._tick_last_price = 0
        self._tick_last_flush = datetime.now()
        self._tick_acc = TickAccumulator()
        self._last_weekly_save: datetime = datetime.min
        self._last_monthly_save: datetime = datetime.min
        self._60m_stable_above: bool | None = None
        self._60m_raw_above: bool | None = None
        self._60m_raw_since: datetime | None = None
        self._pending_order_meta: dict[int, dict] = {}
        self._daily_buy_blocked = False
        self._signal_cooldown: dict[str, tuple[datetime, float]] = {}

    def reload_clients(self):
        """Recreate KIS clients after a mode switch. Must be called while stopped."""
        if self._state.is_running:
            raise RuntimeError("Cannot reload clients while engine is running")
        self._kis_client = KISBaseClient()
        self._kis_client.set_log_callback(self._api_log_callback)
        self._auth = KISAuth(self._kis_client)
        self._market = KISMarket(self._kis_client)
        self._order = KISOrder(self._kis_client)
        self._balance = KISBalance(self._kis_client)
        self._kis_ws = KISWebSocketClient(self._auth)
        self._tick_acc.reset()
        self._60m_stable_above = None
        self._60m_raw_above = None
        self._60m_raw_since = None
        for ss in self._stocks.values():
            ss.tick_acc.reset()
            ss.debounce_60m_stable = None
            ss.debounce_60m_raw = None
            ss.debounce_60m_since = None
        self._stocks.clear()
        logger.info("KIS clients reloaded for mode: %s", get_settings().trading_mode.value)

    @property
    def is_running(self) -> bool:
        return self._state.is_running

    def status(self) -> dict:
        d = self._state.to_dict()
        d["mode"] = get_settings().trading_mode.value
        d["active_stocks"] = [
            {"ticker": ss.ticker, "name": ss.name, "allocation_pct": ss.allocation_pct}
            for ss in self._stocks.values()
        ]
        return d

    async def start(self):
        if self._state.is_running:
            logger.warning("Engine already running")
            return

        self._state.start()
        logger.info("Trading engine starting...")

        mode = get_settings().trading_mode.value
        self._order_mgr = OrderManager(self._order, mode=mode)

        try:
            await self._auth.get_access_token()

            async with async_session_factory() as db:
                trading_stocks = await stock_crud.get_trading_stocks(db)
                if not trading_stocks:
                    logger.error("No trading-enabled stocks found!")
                    self._state.set_error()
                    await self._telegram.send(
                        "Engine start failed: No trading-enabled stocks"
                    )
                    return

                self._stocks.clear()
                for stock in trading_stocks:
                    ss = StockState(
                        ticker=stock.ticker,
                        stock_id=stock.id,
                        name=stock.name,
                        allocation_pct=stock.allocation_pct,
                    )
                    ss.mtf_runner = MtfLiveRunner(
                        ticker=stock.ticker, stock_id=stock.id
                    )
                    self._stocks[stock.ticker] = ss

                first = next(iter(self._stocks.values()))
                self._ticker = first.ticker
                self._stock_id = first.stock_id
                self._mtf_runner = first.mtf_runner

                await self._position_mgr.refresh_from_settings(db)
                await self._risk_mgr.refresh_from_settings(db)

            for ss in self._stocks.values():
                ss.tick_acc.reset()
                ss.debounce_60m_stable = None
                ss.debounce_60m_raw = None
                ss.debounce_60m_since = None

            self._kis_ws.on_tick(self._on_tick)
            self._ws_task = asyncio.create_task(self._kis_ws.connect())
            for ticker in self._stocks:
                await self._kis_ws.subscribe(ticker)

            await self._restore_cooldown_state()

            # 이전 실행에서 미체결로 남은 주문을 확인한다
            try:
                async with async_session_factory() as recon_db:
                    fills = await self._order_mgr.check_pending_orders(recon_db)
                    if fills:
                        for fill in fills:
                            await self._on_fill_confirmed(recon_db, fill, mode)
                        await recon_db.commit()
                        logger.info("Startup reconciliation: %d fills confirmed", len(fills))
                    stale = await self._order_mgr.cancel_stale_pending(recon_db)
                    if stale:
                        await recon_db.commit()
                        logger.info("Startup reconciliation: %d stale orders cancelled", stale)
            except Exception:
                logger.exception("Startup reconciliation failed")

            self._state.set_running()
            self._cleanup_done_today = False
            self._force_cancel_done_today = False
            self._task = asyncio.create_task(self._main_loop())

            stock_names = ", ".join(
                f"{ss.name}({ss.ticker}:{ss.allocation_pct:.0f}%)"
                for ss in self._stocks.values()
            )
            msg = f"Trading engine started (mode={mode}), {stock_names}"
            await self._telegram.send(msg)
            await ws_manager.broadcast("TRADING_STATUS", self.status())

            async with async_session_factory() as db:
                await log_crud.create_log(
                    db, level="INFO", module="engine", message=msg,
                )
                await db.commit()

        except Exception as e:
            logger.exception("Failed to start engine")
            self._state.set_error()
            await self._telegram.notify_error("engine", str(e))

    async def stop(self):
        self._state.stop()
        logger.info("Trading engine stopping...")

        if self._order_mgr:
            try:
                async with async_session_factory() as db:
                    cancelled = await self._order_mgr.cancel_all_pending(db)
                    await db.commit()
                    if cancelled > 0:
                        logger.info("Cancelled %d pending orders on stop", cancelled)
            except Exception:
                logger.exception("Error cancelling orders on stop")

        if self._task:
            self._task.cancel()
        if self._ws_task:
            await self._kis_ws.disconnect()
            self._ws_task.cancel()

        for ss in self._stocks.values():
            if ss.mtf_runner:
                try:
                    await ss.mtf_runner.close()
                except Exception:
                    pass

        self._state.set_idle()
        await self._telegram.send("Trading engine stopped")
        await ws_manager.broadcast("TRADING_STATUS", self.status())

        async with async_session_factory() as db:
            await log_crud.create_log(
                db, level="INFO", module="engine",
                message="Trading engine stopped",
            )
            await db.commit()

    async def _main_loop(self):
        """Main trading loop - runs every 10 seconds during market hours."""
        token_refreshed_today = False
        insights_promoted_today = False
        last_cooldown_persist = datetime.now()

        try:
            while self._state.is_running:
                now = datetime.now().time()

                if is_new_trading_day(now):
                    self._cleanup_done_today = False
                    self._force_cancel_done_today = False
                    token_refreshed_today = False
                    insights_promoted_today = False
                    self._daily_buy_blocked = False
                    self._signal_cooldown.clear()
                    for ss in self._stocks.values():
                        ss.daily_buy_blocked = False
                        ss.signal_cooldown.clear()
                        ss.daily_bought_amount = 0.0
                    await self._persist_cooldown_state()

                if should_refresh_token(now) and not token_refreshed_today:
                    try:
                        await self._auth.get_access_token()
                        token_refreshed_today = True
                        logger.info("KIS access token refreshed (pre-market)")
                    except Exception:
                        logger.exception("Failed to refresh token")

                if should_cleanup(now) and not self._cleanup_done_today:
                    await self._end_of_day_cleanup()
                    self._cleanup_done_today = True

                if not is_trading_day():
                    await asyncio.sleep(1800)
                    continue

                if not is_market_hours(now):
                    if dtime(6, 0) <= now < MARKET_OPEN:
                        await asyncio.sleep(30)
                    else:
                        await asyncio.sleep(1800)
                    continue

                if is_market_hours(now) and not insights_promoted_today:
                    insights_promoted_today = True
                    asyncio.create_task(self._promote_insights())
                    asyncio.create_task(self._set_dynamic_daily_limit())

                if self._order_mgr:
                    try:
                        async with async_session_factory() as stale_db:
                            cancelled = await self._order_mgr.cancel_stale_pending(stale_db)
                            if cancelled:
                                await stale_db.commit()
                    except Exception:
                        logger.debug("Stale order check failed", exc_info=True)

                if now >= FORCE_CANCEL_TIME and not self._force_cancel_done_today:
                    self._force_cancel_done_today = True
                    if self._order_mgr:
                        try:
                            async with async_session_factory() as fc_db:
                                cancelled = await self._order_mgr.cancel_all_pending(fc_db)
                                await fc_db.commit()
                                if cancelled:
                                    msg = f"15:25 강제취소: {cancelled}건 미체결 주문 취소"
                                    logger.info(msg)
                                    await self._telegram.send(msg)
                        except Exception:
                            logger.exception("15:25 force cancel failed")

                try:
                    await self._evaluate()
                except Exception:
                    logger.exception("Error in trading evaluation")

                try:
                    await self._process_pending_fills()
                except Exception:
                    logger.exception("Error checking pending fills")

                if (datetime.now() - last_cooldown_persist).total_seconds() >= 60:
                    await self._persist_cooldown_state()
                    last_cooldown_persist = datetime.now()

                await asyncio.sleep(10)
        except asyncio.CancelledError:
            pass


    async def _evaluate(self):
        """Evaluate all trading stocks with per-stock isolation."""
        if not self._stocks:
            logger.warning("No trading stocks configured, skipping evaluation")
            return

        mode = get_settings().trading_mode.value

        for ss in self._stocks.values():
            try:
                self._ticker = ss.ticker
                self._stock_id = ss.stock_id
                self._mtf_runner = ss.mtf_runner
                self._daily_buy_blocked = ss.daily_buy_blocked
                self._signal_cooldown = ss.signal_cooldown
                self._tick_acc = ss.tick_acc
                self._60m_stable_above = ss.debounce_60m_stable
                self._60m_raw_above = ss.debounce_60m_raw
                self._60m_raw_since = ss.debounce_60m_since
                self._last_weekly_save = ss.last_weekly_save
                self._last_monthly_save = ss.last_monthly_save

                async with async_session_factory() as db:
                    active_strategies = await strategy_crud.get_strategies(
                        db, mode=mode, status="ACTIVE", stock_id=ss.stock_id
                    )

                if not active_strategies:
                    continue

                await self._evaluate_stock_strategies(active_strategies, mode)

                ss.daily_buy_blocked = self._daily_buy_blocked
                ss.debounce_60m_stable = self._60m_stable_above
                ss.debounce_60m_raw = self._60m_raw_above
                ss.debounce_60m_since = self._60m_raw_since
                ss.last_weekly_save = self._last_weekly_save
                ss.last_monthly_save = self._last_monthly_save
            except Exception:
                logger.exception("Error evaluating %s (%s)", ss.name, ss.ticker)

    async def _evaluate_stock_strategies(
        self, active_strategies: list, mode: str
    ):
        """Run pluggable strategy evaluation for current stock (self._ticker)."""

        try:
            daily_candles = await self._market.get_daily_candles(
                self._ticker, period="D"
            )
        except Exception:
            logger.exception("Failed to fetch daily candles for %s", self._ticker)
            return

        await self._save_daily_candles(daily_candles, "D")

        now = datetime.now()
        if (now - self._last_weekly_save).total_seconds() >= 1800:
            try:
                weekly_candles = await self._market.get_daily_candles(
                    self._ticker, period="W"
                )
                await self._save_daily_candles(weekly_candles, "W")
                self._last_weekly_save = now
            except Exception:
                logger.debug("Failed to fetch/save weekly candles", exc_info=True)

        if (now - self._last_monthly_save).total_seconds() >= 1800:
            try:
                monthly_candles = await self._market.get_daily_candles(
                    self._ticker, period="M"
                )
                await self._save_daily_candles(monthly_candles, "M")
                self._last_monthly_save = now
            except Exception:
                logger.debug("Failed to fetch/save monthly candles", exc_info=True)

        if len(daily_candles) < 20:
            return

        daily_df = pd.DataFrame(daily_candles)
        daily_df = daily_df.sort_values("open_time").reset_index(drop=True)
        daily_df = add_indicators(daily_df)

        latest_daily = daily_df.iloc[-1]
        current_price = int(latest_daily["close"])
        self._state.update_price(current_price)

        mtf_status = self._build_mtf_status(daily_df)

        async with async_session_factory() as db:
            position = await position_crud.get_position(
                db, self._stock_id, mode
            )

        position_qty = position.quantity if position else 0
        avg_price = position.avg_price if position else 0.0
        add_buy_count = position.add_buy_count if position else 0

        try:
            balance = await self._balance.get_balance()
            available_cash = balance["available_cash"]
            total_eval = balance.get("total_eval", available_cash)
        except Exception:
            logger.exception("Failed to fetch balance for strategy eval")
            return

        if self._mtf_runner:
            try:
                await self._mtf_runner.run_analysis()
                self._enrich_mtf_status_from_runner(mtf_status)
            except Exception:
                logger.debug("MTF analysis failed", exc_info=True)

        try:
            intraday = await self._fetch_intraday_status()
            mtf_status.update(intraday)
        except Exception:
            logger.debug("Intraday candle fetch failed", exc_info=True)

        pos_owner_id = position.strategy_id if position else None

        for strat_row in active_strategies:
            try:
                strategy = create_strategy(
                    strat_row.strategy_type, strat_row.params or {}
                )
            except ValueError:
                logger.warning(
                    "Unknown strategy_type '%s' (id=%d), skipping",
                    strat_row.strategy_type, strat_row.id,
                )
                continue

            if pos_owner_id is not None and pos_owner_id != strat_row.id:
                s_qty, s_avg, s_add = 0, 0.0, 0
            else:
                s_qty, s_avg, s_add = position_qty, avg_price, add_buy_count

            ctx = StrategyContext(
                current_price=current_price,
                position_qty=s_qty,
                avg_price=s_avg,
                add_buy_count=s_add,
                available_cash=available_cash,
                total_eval=total_eval,
                tick_volume_surge=self._tick_acc.is_volume_surge,
                mtf_status=mtf_status,
            )

            result = await strategy.evaluate(ctx)

            # HOLD도 화면에 보낸다
            eval_data = {
                "timestamp": datetime.now().isoformat(),
                "strategy": strategy.name(),
                "ticker": self._ticker,
                "signal": result.signal.value,
                "reason": result.reason,
                "price": current_price,
                "position_qty": s_qty,
                "pnl_pct": round(ctx.pnl_pct, 2) if s_qty > 0 else None,
                "available_cash": available_cash,
                "volume_surge": ctx.tick_volume_surge,
                "mtf_summary": {
                    "daily_above_ma20": mtf_status.get("daily", {}).get("above_ma20"),
                    "weekly_above_ma20": mtf_status.get("weekly", {}).get("above_ma20"),
                    "60m_above_ma20": mtf_status.get("60m", {}).get("above_ma20"),
                    "5m_above_ma5": mtf_status.get("5m", {}).get("above_ma5"),
                    "1m_above_ma5": mtf_status.get("1m", {}).get("above_ma5"),
                },
                "metadata": result.metadata,
            }
            await ws_manager.broadcast(
                "STRATEGY_EVAL", eval_data, channel="strategy_eval",
            )

            rejection_reason = None
            if result.signal == StrategySignal.BUY:
                if self._daily_buy_blocked:
                    rejection_reason = "DAILY_LIMIT_EXCEEDED"
                    result = StrategyResult(
                        signal=StrategySignal.HOLD,
                        quantity=0,
                        price=current_price,
                        reason=f"[{strategy.name()}] 당일 매수 한도 초과, 매수 차단",
                    )
                elif strategy.name() in self._signal_cooldown:
                    cd_time, cd_price = self._signal_cooldown[strategy.name()]
                    elapsed = (datetime.now() - cd_time).total_seconds()
                    price_change_pct = abs(current_price - cd_price) / cd_price * 100
                    if elapsed < 300 and not (elapsed >= 60 and price_change_pct >= 1.0):
                        rejection_reason = "SIGNAL_SUPPRESSED"
                        result = StrategyResult(
                            signal=StrategySignal.HOLD,
                            quantity=0,
                            price=current_price,
                            reason=(
                                f"[{strategy.name()}] 쿨다운 중 "
                                f"({elapsed:.0f}초/{price_change_pct:.1f}%)"
                            ),
                        )

            try:
                from app.db.crud.strategy_eval_logs import create_eval_log
                async with async_session_factory() as eval_db:
                    await create_eval_log(
                        eval_db,
                        ticker=self._ticker,
                        mode=mode,
                        strategy_name=strategy.name(),
                        signal=result.signal.value,
                        reason=result.reason,
                        price=current_price,
                        position_qty=s_qty,
                        pnl_pct=round(ctx.pnl_pct, 2) if s_qty > 0 else None,
                        available_cash=available_cash,
                        volume_surge=ctx.tick_volume_surge,
                        mtf_summary=eval_data["mtf_summary"],
                        metadata_json=result.metadata,
                        rejection_reason=rejection_reason,
                    )
                    await eval_db.commit()
            except Exception:
                logger.debug("Failed to persist eval log", exc_info=True)

            if result.signal != StrategySignal.HOLD:
                await ws_manager.broadcast(
                    "SIGNAL",
                    {
                        "type": result.signal.value,
                        "price": current_price,
                        "ticker": self._ticker,
                        "strategy": strategy.name(),
                        "reason": result.reason,
                        "timestamp": datetime.now().isoformat(),
                    },
                    channel="signal",
                )
                async with async_session_factory() as db:
                    await self._execute_strategy_result(
                        db, result, strat_row, mode,
                        s_qty, s_avg, s_add,
                    )
                    await db.commit()
                if result.signal == StrategySignal.BUY:
                    self._signal_cooldown[strategy.name()] = (datetime.now(), current_price)
                break

    def _build_mtf_status(self, daily_df: pd.DataFrame) -> dict:
        """Build mtf_status dict from daily DataFrame."""
        from app.strategy.indicators import moving_average, bb_width as calc_bb_width, rsi as calc_rsi

        latest = daily_df.iloc[-1]
        daily_close = float(latest["close"])
        daily_ma5 = float(latest["ma_short"]) if pd.notna(latest.get("ma_short")) else None
        daily_ma20 = float(latest["ma_long"]) if pd.notna(latest.get("ma_long")) else None
        daily_above_ma20 = (
            daily_close >= daily_ma20 if daily_ma20 is not None else True
        )

        closes = daily_df["close"].astype(float)
        ma60_series = moving_average(closes, 60)
        ma120_series = moving_average(closes, 120)
        rsi_series = calc_rsi(closes)
        bbw_series = calc_bb_width(closes)

        last_idx = len(daily_df) - 1
        daily_ma60 = float(ma60_series.iloc[last_idx]) if pd.notna(ma60_series.iloc[last_idx]) else None
        daily_ma120 = float(ma120_series.iloc[last_idx]) if pd.notna(ma120_series.iloc[last_idx]) else None
        daily_rsi = float(rsi_series.iloc[last_idx]) if pd.notna(rsi_series.iloc[last_idx]) else None
        daily_bbw = float(bbw_series.iloc[last_idx]) if pd.notna(bbw_series.iloc[last_idx]) else None

        prev_close = float(daily_df.iloc[-2]["close"]) if len(daily_df) >= 2 else None
        today_open = float(latest["open"]) if pd.notna(latest.get("open")) else None
        gap_pct = ((daily_close - prev_close) / prev_close * 100) if prev_close else None

        # 주봉 대신 최근 일봉 5개의 평균을 쓴다
        weekly_close = daily_close
        weekly_ma5 = None
        weekly_ma20 = None
        if len(daily_df) >= 100:
            weekly_closes = []
            for i in range(0, min(100, len(daily_df)), 5):
                end_idx = min(i + 5, len(daily_df))
                weekly_closes.append(float(daily_df.iloc[end_idx - 1]["close"]))
            if len(weekly_closes) >= 20:
                weekly_ma20 = sum(weekly_closes[-20:]) / 20
            if len(weekly_closes) >= 5:
                weekly_ma5 = sum(weekly_closes[-5:]) / 5
            weekly_close = weekly_closes[-1] if weekly_closes else daily_close

        weekly_above_ma20 = (
            weekly_close >= weekly_ma20 if weekly_ma20 is not None else True
        )

        return {
            "daily": {
                "close": daily_close,
                "ma5": daily_ma5,
                "ma20": daily_ma20,
                "above_ma20": daily_above_ma20,
                "ma60": daily_ma60,
                "ma120": daily_ma120,
                "rsi14": daily_rsi,
                "bb_width": daily_bbw,
                "prev_close": prev_close,
                "today_open": today_open,
                "gap_pct": gap_pct,
            },
            "weekly": {
                "close": weekly_close,
                "ma5": weekly_ma5,
                "ma20": weekly_ma20,
                "above_ma20": weekly_above_ma20,
            },
            "60m": {
                "close": daily_close,
                "ma5": None,
                "ma20": None,
                "above_ma20": False,  # Default False → 딥 매수 허용
            },
        }

    async def _fetch_intraday_status(self) -> dict:
        """Fetch intraday candles (1m,5m,30m,60m), persist to DB, compute MAs."""
        result = {}
        for extra_unit, extra_key in [("30", "30m"), ("60", "60m")]:
            try:
                extra_candles = await self._market.get_minute_candles(
                    self._ticker, time_unit=extra_unit,
                )
                if extra_candles:
                    extra_candles.sort(key=lambda c: c["open_time"])
                    await self._save_intraday_candles(extra_candles, extra_key)
            except Exception:
                logger.debug("Failed to fetch/save %s candles", extra_key, exc_info=True)

        for time_unit, key in [("1", "1m"), ("5", "5m")]:
            default = {
                "close": 0, "ma5": None, "ma20": None,
                "above_ma5": False, "above_ma20": False,
            }
            try:
                candles = await self._market.get_minute_candles(
                    self._ticker, time_unit=time_unit,
                )
                if len(candles) < 5:
                    result[key] = default
                    continue

                candles.sort(key=lambda c: c["open_time"])

                await self._save_intraday_candles(candles, key)

                self._check_candle_gaps(candles, key)

                closes = [c["close"] for c in candles]
                latest_close = closes[-1]
                ma5 = sum(closes[-5:]) / 5 if len(closes) >= 5 else None
                ma20 = sum(closes[-20:]) / 20 if len(closes) >= 20 else None

                result[key] = {
                    "close": latest_close,
                    "ma5": ma5,
                    "ma20": ma20,
                    "above_ma5": latest_close >= ma5 if ma5 else False,
                    "above_ma20": latest_close >= ma20 if ma20 else False,
                }
            except Exception:
                logger.debug("Failed to fetch %s candles", key, exc_info=True)
                result[key] = default
        return result

    async def _save_intraday_candles(
        self, candles: list[dict], timeframe: str
    ) -> None:
        """Persist fetched intraday candles to DB via upsert."""
        if not candles or not self._stock_id:
            return
        try:
            from app.db.crud.candles import upsert_candles

            rows = []
            for c in candles:
                open_time_str = c.get("open_time", "")
                if not open_time_str:
                    continue
                # Parse open_time (KIS format: "HHMMSS" or "YYYY-MM-DD HH:MM")
                try:
                    if len(open_time_str) == 6:
                        today = datetime.now().date()
                        open_dt = datetime.combine(
                            today,
                            datetime.strptime(open_time_str, "%H%M%S").time(),
                        )
                    else:
                        open_dt = datetime.fromisoformat(open_time_str)
                except (ValueError, TypeError):
                    continue

                rows.append({
                    "stock_id": self._stock_id,
                    "timeframe": timeframe,
                    "open_time": open_dt,
                    "open": c["open"],
                    "high": c["high"],
                    "low": c["low"],
                    "close": c["close"],
                    "volume": c.get("volume", 0),
                })

            if rows:
                async with async_session_factory() as candle_db:
                    await upsert_candles(candle_db, rows)
                    await candle_db.commit()
        except Exception:
            logger.debug("Failed to persist %s candles to DB", timeframe, exc_info=True)

    async def _save_daily_candles(
        self, candles: list[dict], timeframe: str
    ) -> None:
        """Persist daily/weekly/monthly candles to DB via upsert."""
        if not candles or not self._stock_id:
            return
        try:
            from app.db.crud.candles import upsert_candles

            rows = []
            for c in candles:
                open_time = c.get("open_time")
                if not open_time:
                    continue
                if isinstance(open_time, str):
                    try:
                        open_dt = datetime.strptime(open_time, "%Y%m%d")
                    except (ValueError, TypeError):
                        continue
                else:
                    open_dt = open_time

                rows.append({
                    "stock_id": self._stock_id,
                    "timeframe": timeframe,
                    "open_time": open_dt,
                    "open": c["open"],
                    "high": c["high"],
                    "low": c["low"],
                    "close": c["close"],
                    "volume": c.get("volume", 0),
                })

            if rows:
                async with async_session_factory() as candle_db:
                    await upsert_candles(candle_db, rows)
                    await candle_db.commit()
        except Exception:
            logger.debug("Failed to persist %s candles to DB", timeframe, exc_info=True)

    @staticmethod
    def _check_candle_gaps(candles: list[dict], timeframe: str) -> list[str]:
        """Check for gaps in candle data. Returns list of gap descriptions."""
        if not candles or len(candles) < 2:
            return []

        intervals = {"1m": 1, "5m": 5, "30m": 30, "60m": 60}
        expected_min = intervals.get(timeframe)
        if not expected_min:
            return []  # 일봉과 주봉은 주말 때문에 비는 날이 있다

        gaps = []
        sorted_candles = sorted(candles, key=lambda c: c.get("open_time", ""))
        for i in range(1, len(sorted_candles)):
            t1 = sorted_candles[i - 1].get("open_time")
            t2 = sorted_candles[i].get("open_time")
            if not t1 or not t2:
                continue
            if isinstance(t1, str):
                try:
                    t1 = datetime.fromisoformat(t1)
                except (ValueError, TypeError):
                    continue
            if isinstance(t2, str):
                try:
                    t2 = datetime.fromisoformat(t2)
                except (ValueError, TypeError):
                    continue
            diff_min = (t2 - t1).total_seconds() / 60
            if diff_min > expected_min * 2:
                gaps.append(
                    f"{timeframe} gap: {t1.strftime('%H:%M')}→{t2.strftime('%H:%M')} "
                    f"({diff_min:.0f}min, expected {expected_min}min)"
                )

        if gaps:
            logger.warning(
                "[%s] Candle gaps detected (%d): %s",
                timeframe, len(gaps), "; ".join(gaps[:5]),
            )
        return gaps

    def _debounce_60m_above(self, raw_above: bool) -> bool:
        """Debounce 60m above_ma20 flips: require 30min stability."""
        now = datetime.now()
        DEBOUNCE_SEC = 1800

        if self._60m_stable_above is None:
            self._60m_stable_above = raw_above
            self._60m_raw_above = raw_above
            self._60m_raw_since = now
            return raw_above

        if raw_above == self._60m_raw_above:
            if (
                raw_above != self._60m_stable_above
                and self._60m_raw_since is not None
                and (now - self._60m_raw_since).total_seconds() >= DEBOUNCE_SEC
            ):
                self._60m_stable_above = raw_above
                logger.info("60m MA20 debounce: stable → %s", "above" if raw_above else "below")
        else:
            self._60m_raw_above = raw_above
            self._60m_raw_since = now

        return self._60m_stable_above

    def _enrich_mtf_status_from_runner(self, mtf_status: dict) -> None:
        """Fill in 60m data from the MTF live runner's tracked state."""
        data_60m = self._mtf_runner.get_tf_state("60m")  # type: ignore[union-attr]
        if data_60m is None:
            return
        raw_above = data_60m.get("above_ma", False)
        above_ma = self._debounce_60m_above(raw_above)
        mtf_status["60m"] = {
            "close": data_60m.get("close", mtf_status["daily"]["close"]),
            "ma5": data_60m.get("ma_short"),
            "ma20": data_60m.get("ma_long"),
            "above_ma20": above_ma,
            "ma60": data_60m.get("ma60"),
            "rsi14": data_60m.get("rsi14"),
            "above_ma60": data_60m.get("above_ma60"),
        }


    async def _emit_order_flow(
        self, stage: str, order_type: str, detail: str,
        price: float = 0, quantity: int = 0,
        strategy: str = "", order_id: int | None = None,
    ):
        """Broadcast an ORDER_FLOW event to the frontend for real-time tracking."""
        await ws_manager.broadcast("ORDER_FLOW", {
            "timestamp": datetime.now().isoformat(),
            "stage": stage,
            "order_type": order_type,
            "detail": detail,
            "price": price,
            "quantity": quantity,
            "strategy": strategy,
            "ticker": self._ticker,
            "order_id": order_id,
        }, channel="order_flow")


    async def _execute_strategy_result(
        self,
        db,
        result: StrategyResult,
        strat_row,
        mode: str,
        position_qty: int,
        avg_price: float,
        add_buy_count: int,
    ):
        """Execute a trade based on a StrategyResult."""
        strategy_name = strat_row.name

        if result.signal == StrategySignal.BUY:
            quantity = result.quantity
            price = result.price
            buy_amount = quantity * price

            await self._emit_order_flow(
                "PREPARING", "BUY",
                f"{strategy_name} → {price:,.0f}원 {quantity}주 매수 시도",
                price=price, quantity=quantity, strategy=strategy_name,
            )

            if not await self._risk_mgr.check_daily_limit(db, mode, buy_amount):
                self._daily_buy_blocked = True
                await self._emit_order_flow(
                    "REJECTED", "BUY", "일일 매수 한도 초과, 당일 매수 차단",
                    strategy=strategy_name,
                )
                await self._log_execution_rejection(
                    strategy_name, mode, price,
                    "DAILY_LIMIT_EXCEEDED", "일일 매수 한도 초과",
                )
                return

            try:
                balance = await self._balance.get_balance()
                avail = balance["available_cash"]
                total = balance.get("total_eval", avail)
            except Exception:
                logger.exception("Failed to fetch balance for risk check")
                await self._emit_order_flow(
                    "ERROR", "BUY", "잔고 조회 실패",
                    strategy=strategy_name,
                )
                await self._log_execution_rejection(
                    strategy_name, mode, price,
                    "BALANCE_FETCH_FAILED", "잔고 조회 실패",
                )
                return
            if not self._risk_mgr.check_cash_reserve(avail, total):
                await self._emit_order_flow(
                    "REJECTED", "BUY", "현금 보유 비율 부족",
                    strategy=strategy_name,
                )
                await self._log_execution_rejection(
                    strategy_name, mode, price,
                    "CASH_RESERVE_LOW", f"현금 보유 비율 부족 (가용 {avail:,.0f}원)",
                )
                return

            ss = self._stocks.get(self._ticker)
            if ss and ss.daily_buy_limit > 0:
                if ss.daily_bought_amount + buy_amount > ss.daily_buy_limit:
                    self._daily_buy_blocked = True
                    remaining = ss.daily_buy_limit - ss.daily_bought_amount
                    await self._emit_order_flow(
                        "REJECTED", "BUY",
                        f"종목별 할당 한도 초과 ({ss.allocation_pct:.0f}%, "
                        f"잔여 {remaining:,.0f}원)",
                        strategy=strategy_name,
                    )
                    await self._log_execution_rejection(
                        strategy_name, mode, price,
                        "ALLOCATION_LIMIT",
                        f"종목 할당 한도 초과 ({ss.allocation_pct:.0f}%, 잔여 {remaining:,.0f}원)",
                    )
                    return

            order_id = await self._order_mgr.submit_buy(
                db, self._stock_id, self._ticker, price, quantity
            )
            if not order_id:
                await self._emit_order_flow(
                    "ERROR", "BUY", "KIS 주문 접수 실패",
                    strategy=strategy_name,
                )
                await self._log_execution_rejection(
                    strategy_name, mode, price,
                    "KIS_SUBMIT_FAILED", "KIS 매수 주문 접수 실패",
                )
                return

            await self._emit_order_flow(
                "SUBMITTED", "BUY",
                f"KIS 주문 접수 완료 (order #{order_id})",
                price=price, quantity=quantity,
                strategy=strategy_name, order_id=order_id,
            )

            await self._emit_order_flow(
                "CONFIRMING", "BUY", "체결 확인 중...",
                strategy=strategy_name, order_id=order_id,
            )
            fill = await self._order_mgr.confirm_fill(db, order_id)
            if fill:
                filled_qty = fill["filled_qty"]
                filled_price = fill["filled_price"]
                actual_amount = filled_qty * filled_price
                await self._risk_mgr.record_buy(db, mode, actual_amount)

                new_qty = position_qty + filled_qty
                new_avg = self._position_mgr.calculate_avg_price(
                    position_qty, avg_price, filled_qty, filled_price
                )
                is_add_buy = position_qty > 0
                new_add_count = add_buy_count + (1 if is_add_buy else 0)

                await position_crud.upsert_position(
                    db, self._stock_id, mode,
                    quantity=new_qty, avg_price=new_avg,
                    add_buy_count=new_add_count,
                    strategy_id=strat_row.id,
                )

                commission = actual_amount * 0.00015
                await trade_crud.create_trade(
                    db, order_id=order_id, stock_id=self._stock_id,
                    mode=mode, trade_type="BUY",
                    price=float(filled_price), quantity=filled_qty,
                    commission=commission, tax=0.0, realized_pnl=0.0,
                    strategy_name=strategy_name, reason=result.reason,
                )

                msg = (
                    f"[{strategy_name}] "
                    f"{'추가매수' if is_add_buy else '매수'} "
                    f"{self._ticker} {filled_qty}주 @ {filled_price:,.0f}원 "
                    f"(총 {new_qty}주, 평균 {new_avg:,.0f}원)"
                    f", {result.reason}"
                )
                logger.info(msg)
                await self._telegram.notify_signal(
                    "BUY", self._ticker, filled_price
                )
                await log_crud.create_log(
                    db, level="INFO", module="engine", message=msg,
                )
                await ws_manager.broadcast("ORDER_UPDATE", {
                    "type": "BUY", "price": filled_price,
                    "quantity": filled_qty, "signal": "BUY",
                    "strategy": strategy_name,
                })
                await self._emit_order_flow(
                    "FILLED", "BUY",
                    f"체결 완료 {filled_price:,.0f}원 × {filled_qty}주, 수수료 {commission:,.0f}원",
                    price=filled_price, quantity=filled_qty,
                    strategy=strategy_name, order_id=order_id,
                )
                ss = self._stocks.get(self._ticker)
                if ss:
                    ss.daily_bought_amount += actual_amount
            else:
                self._pending_order_meta[order_id] = {
                    "strategy_name": strategy_name,
                    "reason": result.reason,
                    "strategy_id": strat_row.id,
                    "ticker": self._ticker,
                }
                logger.info(
                    "BUY order %d submitted but not yet confirmed, will check periodically",
                    order_id,
                )
                await self._emit_order_flow(
                    "PENDING", "BUY",
                    f"체결 대기 중, 주기적 확인 예정 (order #{order_id})",
                    price=price, quantity=quantity,
                    strategy=strategy_name, order_id=order_id,
                )

        elif result.signal == StrategySignal.SELL:
            if position_qty <= 0:
                return

            quantity = min(result.quantity, position_qty)
            price = result.price

            await self._emit_order_flow(
                "PREPARING", "SELL",
                f"{strategy_name} → {price:,.0f}원 {quantity}주 매도 시도",
                price=price, quantity=quantity, strategy=strategy_name,
            )

            order_id = await self._order_mgr.submit_sell(
                db, self._stock_id, self._ticker, price, quantity
            )
            if not order_id:
                await self._emit_order_flow(
                    "ERROR", "SELL", "KIS 주문 접수 실패",
                    strategy=strategy_name,
                )
                return

            await self._emit_order_flow(
                "SUBMITTED", "SELL",
                f"KIS 주문 접수 완료 (order #{order_id})",
                price=price, quantity=quantity,
                strategy=strategy_name, order_id=order_id,
            )

            await self._emit_order_flow(
                "CONFIRMING", "SELL", "체결 확인 중...",
                strategy=strategy_name, order_id=order_id,
            )
            fill = await self._order_mgr.confirm_fill(db, order_id)
            if fill:
                filled_qty = fill["filled_qty"]
                filled_price = fill["filled_price"]
                sell_amount = filled_qty * filled_price
                commission = sell_amount * 0.00015
                tax = sell_amount * 0.0018
                realized_pnl = (filled_price - avg_price) * filled_qty - commission - tax

                await trade_crud.create_trade(
                    db, order_id=order_id, stock_id=self._stock_id,
                    mode=mode, trade_type="SELL",
                    price=float(filled_price), quantity=filled_qty,
                    commission=commission, tax=tax, realized_pnl=realized_pnl,
                    strategy_name=strategy_name, reason=result.reason,
                )

                remaining = position_qty - filled_qty
                if remaining <= 0:
                    await position_crud.upsert_position(
                        db, self._stock_id, mode,
                        quantity=0, avg_price=0.0, add_buy_count=0,
                    )
                else:
                    await position_crud.upsert_position(
                        db, self._stock_id, mode,
                        quantity=remaining, avg_price=avg_price,
                        add_buy_count=add_buy_count,
                        strategy_id=strat_row.id,
                    )

                msg = (
                    f"[{strategy_name}] 매도 "
                    f"{self._ticker} {filled_qty}주 @ {filled_price:,.0f}원 "
                    f"(손익 {realized_pnl:+,.0f}원)"
                    f", {result.reason}"
                )
                logger.info(msg)
                await self._telegram.notify_signal(
                    "SELL", self._ticker, filled_price
                )
                await log_crud.create_log(
                    db, level="INFO", module="engine", message=msg,
                )
                await ws_manager.broadcast("ORDER_UPDATE", {
                    "type": "SELL", "price": filled_price,
                    "quantity": filled_qty, "signal": "SELL",
                    "strategy": strategy_name,
                    "pnl": realized_pnl,
                })
                await self._emit_order_flow(
                    "FILLED", "SELL",
                    f"체결 완료 {filled_price:,.0f}원 × {filled_qty}주, 손익 {realized_pnl:+,.0f}원",
                    price=filled_price, quantity=filled_qty,
                    strategy=strategy_name, order_id=order_id,
                )
            else:
                self._pending_order_meta[order_id] = {
                    "strategy_name": strategy_name,
                    "reason": result.reason,
                    "strategy_id": strat_row.id,
                    "ticker": self._ticker,
                }
                logger.info(
                    "SELL order %d submitted but not yet confirmed, will check periodically",
                    order_id,
                )
                await self._emit_order_flow(
                    "PENDING", "SELL",
                    f"체결 대기 중, 주기적 확인 예정 (order #{order_id})",
                    price=price, quantity=quantity,
                    strategy=strategy_name, order_id=order_id,
                )


    async def _process_pending_fills(self):
        """Check PENDING/PARTIAL orders and process any confirmed fills."""
        mode = get_settings().trading_mode.value
        if not self._order_mgr:
            return

        async with async_session_factory() as db:
            fills = await self._order_mgr.check_pending_orders(db)
            await db.commit()

        for fill in fills:
            try:
                async with async_session_factory() as fill_db:
                    await self._on_fill_confirmed(fill_db, fill, mode)
                    await fill_db.commit()
            except Exception:
                logger.exception(
                    "Error processing delayed fill for order %d",
                    fill["order_id"],
                )

    async def _on_fill_confirmed(self, db, fill: dict, mode: str):
        """Process a confirmed fill from periodic check: create trade & update position."""
        order_id = fill["order_id"]
        order_type = fill["order_type"]
        filled_qty = fill["filled_qty"]
        filled_price = fill["filled_price"]
        stock_id = fill.get("stock_id", self._stock_id)

        meta = self._pending_order_meta.pop(order_id, {})
        strategy_name = meta.get("strategy_name", "")
        reason = meta.get("reason", "체결확인(지연)")
        strategy_id = meta.get("strategy_id")
        ticker = meta.get("ticker", self._ticker)

        position = await position_crud.get_position(db, stock_id, mode)
        position_qty = position.quantity if position else 0
        avg_price = position.avg_price if position else 0.0
        add_buy_count = position.add_buy_count if position else 0

        if order_type == "BUY":
            actual_amount = filled_qty * filled_price
            commission = actual_amount * 0.00015

            new_qty = position_qty + filled_qty
            new_avg = self._position_mgr.calculate_avg_price(
                position_qty, avg_price, filled_qty, filled_price
            )

            await position_crud.upsert_position(
                db, stock_id, mode,
                quantity=new_qty, avg_price=new_avg,
                add_buy_count=add_buy_count + 1,
                strategy_id=strategy_id,
            )

            await trade_crud.create_trade(
                db, order_id=order_id, stock_id=stock_id,
                mode=mode, trade_type="BUY",
                price=float(filled_price), quantity=filled_qty,
                commission=commission, tax=0.0, realized_pnl=0.0,
                strategy_name=strategy_name, reason=reason,
            )

            await self._risk_mgr.record_buy(db, mode, actual_amount)

            ss = self._stocks.get(ticker)
            if ss:
                ss.daily_bought_amount += actual_amount

            msg = f"[체결확인] 매수 {ticker} {filled_qty}주 @ {filled_price:,.0f}원"
            logger.info(msg)
            await self._telegram.notify_signal("BUY", ticker, filled_price)
            await log_crud.create_log(db, level="INFO", module="engine", message=msg)
            await ws_manager.broadcast("ORDER_UPDATE", {
                "type": "BUY", "price": filled_price,
                "quantity": filled_qty, "signal": "BUY",
                "strategy": strategy_name,
            })
            await self._emit_order_flow(
                "FILLED", "BUY",
                f"[지연체결] {filled_price:,.0f}원 × {filled_qty}주, 수수료 {commission:,.0f}원",
                price=filled_price, quantity=filled_qty,
                strategy=strategy_name, order_id=order_id,
            )

        elif order_type == "SELL":
            sell_amount = filled_qty * filled_price
            commission = sell_amount * 0.00015
            tax = sell_amount * 0.0018
            realized_pnl = (filled_price - avg_price) * filled_qty - commission - tax

            remaining = position_qty - filled_qty
            if remaining <= 0:
                await position_crud.upsert_position(
                    db, stock_id, mode,
                    quantity=0, avg_price=0.0, add_buy_count=0,
                )
            else:
                await position_crud.upsert_position(
                    db, stock_id, mode,
                    quantity=remaining, avg_price=avg_price,
                    add_buy_count=add_buy_count,
                    strategy_id=strategy_id,
                )

            await trade_crud.create_trade(
                db, order_id=order_id, stock_id=stock_id,
                mode=mode, trade_type="SELL",
                price=float(filled_price), quantity=filled_qty,
                commission=commission, tax=tax, realized_pnl=realized_pnl,
                strategy_name=strategy_name, reason=reason,
            )

            msg = (
                f"[체결확인] 매도 {ticker} {filled_qty}주 @ {filled_price:,.0f}원 "
                f"(손익 {realized_pnl:+,.0f}원)"
            )
            logger.info(msg)
            await self._telegram.notify_signal("SELL", ticker, filled_price)
            await log_crud.create_log(db, level="INFO", module="engine", message=msg)
            await ws_manager.broadcast("ORDER_UPDATE", {
                "type": "SELL", "price": filled_price,
                "quantity": filled_qty, "signal": "SELL",
                "strategy": strategy_name,
                "pnl": realized_pnl,
            })
            await self._emit_order_flow(
                "FILLED", "SELL",
                f"[지연체결] {filled_price:,.0f}원 × {filled_qty}주, 손익 {realized_pnl:+,.0f}원",
                price=filled_price, quantity=filled_qty,
                strategy=strategy_name, order_id=order_id,
            )


    async def _persist_cooldown_state(self):
        """Serialize per-stock cooldown/daily-block state to DB (settings table)."""
        try:
            today_str = datetime.now().strftime("%Y-%m-%d")
            state = {
                "date": today_str,
                "stocks": {},
            }
            for ticker, ss in self._stocks.items():
                cooldowns = {}
                for name, (cd_time, cd_price) in ss.signal_cooldown.items():
                    cooldowns[name] = {
                        "time": cd_time.isoformat(),
                        "price": cd_price,
                    }
                state["stocks"][ticker] = {
                    "daily_buy_blocked": ss.daily_buy_blocked,
                    "daily_bought_amount": ss.daily_bought_amount,
                    "signal_cooldown": cooldowns,
                }

            from app.db.crud.settings import set_setting
            async with async_session_factory() as db:
                await set_setting(
                    db, "engine_cooldown_state", json.dumps(state),
                    description="Engine cooldown/daily-block state (auto-persisted)",
                )
                await db.commit()
        except Exception:
            logger.debug("Failed to persist cooldown state", exc_info=True)

    async def _restore_cooldown_state(self):
        """Restore per-stock cooldown state from DB on startup (today's data only)."""
        try:
            from app.db.crud.settings import get_setting
            async with async_session_factory() as db:
                raw = await get_setting(db, "engine_cooldown_state")
            if not raw:
                return

            state = json.loads(raw)
            today_str = datetime.now().strftime("%Y-%m-%d")
            if state.get("date") != today_str:
                logger.info("Cooldown state is from %s (not today), skipping restore", state.get("date"))
                return

            for ticker, ss_data in state.get("stocks", {}).items():
                ss = self._stocks.get(ticker)
                if not ss:
                    continue
                ss.daily_buy_blocked = ss_data.get("daily_buy_blocked", False)
                ss.daily_bought_amount = ss_data.get("daily_bought_amount", 0.0)
                for name, cd_data in ss_data.get("signal_cooldown", {}).items():
                    ss.signal_cooldown[name] = (
                        datetime.fromisoformat(cd_data["time"]),
                        cd_data["price"],
                    )
            logger.info("Restored cooldown state from DB (date=%s)", today_str)
        except Exception:
            logger.debug("Failed to restore cooldown state", exc_info=True)


    async def _log_execution_rejection(
        self,
        strategy_name: str,
        mode: str,
        price: int,
        rejection_reason: str,
        detail: str,
    ):
        """Log a trade execution rejection to strategy_eval_logs."""
        try:
            from app.db.crud.strategy_eval_logs import create_eval_log
            async with async_session_factory() as db:
                await create_eval_log(
                    db,
                    ticker=self._ticker,
                    mode=mode,
                    strategy_name=strategy_name,
                    signal="REJECTED",
                    reason=detail,
                    price=price,
                    position_qty=0,
                    rejection_reason=rejection_reason,
                )
                await db.commit()
        except Exception:
            logger.debug("Failed to log execution rejection", exc_info=True)


    async def _set_dynamic_daily_limit(self, *, reset_bought: bool = True):
        """Compute per-stock daily_buy_limit at market open based on allocation_pct."""
        try:
            try:
                balance = await self._balance.get_balance()
                total_assets = balance.get("total_eval", balance["available_cash"])
            except Exception:
                logger.warning("Cannot fetch balance for dynamic limit")
                return

            for ss in self._stocks.values():
                stock_budget = total_assets * ss.allocation_pct / 100
                ss.daily_buy_limit = stock_budget * 0.95  # 5% 여유
                if reset_bought:
                    ss.daily_bought_amount = 0.0
                logger.info(
                    "Daily buy limit for %s (%s): %.0f원 (%.0f%% of %.0f원)",
                    ss.name, ss.ticker, ss.daily_buy_limit,
                    ss.allocation_pct, total_assets,
                )

            self._risk_mgr.daily_buy_limit = total_assets * 0.95
            logger.info("Global daily buy limit set to %.0f", self._risk_mgr.daily_buy_limit)
        except Exception:
            logger.exception("Failed to set dynamic daily limits")

    async def reload_allocation(self, stock_id: int, new_pct: float):
        """장 중 배분 변경 시 런타임 StockState 즉시 반영 + daily limit 재계산."""
        for ss in self._stocks.values():
            if ss.stock_id == stock_id:
                old_pct = ss.allocation_pct
                ss.allocation_pct = new_pct
                logger.info(
                    "Allocation updated mid-session: %s %.0f%% → %.0f%%",
                    ss.name, old_pct, new_pct,
                )
                break
        await self._set_dynamic_daily_limit(reset_bought=False)

    async def add_stock(self, stock_id: int):
        """장 중 종목 활성화 시 엔진에 추가 + WebSocket 구독."""
        async with async_session_factory() as db:
            from sqlalchemy import select
            from app.db.models.stock import Stock
            result = await db.execute(select(Stock).where(Stock.id == stock_id))
            stock = result.scalar_one_or_none()
            if not stock or not stock.trading_enabled:
                return

            if stock.ticker in self._stocks:
                logger.info("Stock %s already in engine", stock.ticker)
                return

            ss = StockState(
                ticker=stock.ticker,
                stock_id=stock.id,
                name=stock.name,
                allocation_pct=stock.allocation_pct,
            )
            ss.mtf_runner = MtfLiveRunner(ticker=stock.ticker, stock_id=stock.id)
            self._stocks[stock.ticker] = ss

            if self._kis_ws:
                await self._kis_ws.subscribe(stock.ticker)

            logger.info("Hot-added stock: %s (%s, %.0f%%)", stock.name, stock.ticker, stock.allocation_pct)

        await self._set_dynamic_daily_limit(reset_bought=False)

    async def remove_stock(self, stock_id: int):
        """장 중 종목 비활성화 시 엔진에서 제거 + WebSocket 해제."""
        ticker_to_remove = None
        for ticker, ss in self._stocks.items():
            if ss.stock_id == stock_id:
                ticker_to_remove = ticker
                break

        if not ticker_to_remove:
            return

        ss = self._stocks.pop(ticker_to_remove)

        if self._kis_ws:
            await self._kis_ws.unsubscribe(ticker_to_remove)

        logger.info("Hot-removed stock: %s (%s)", ss.name, ss.ticker)

        await self._set_dynamic_daily_limit(reset_bought=False)


    async def _end_of_day_cleanup(self):
        """End-of-day: cancel pending orders, log summary, trigger insight generation."""
        logger.info("Running end-of-day cleanup")
        mode = get_settings().trading_mode.value

        if self._order_mgr:
            async with async_session_factory() as db:
                cancelled = await self._order_mgr.cancel_all_pending(db)
                await db.commit()

                summary = await trade_crud.get_trade_summary(db, mode)
                msg = (
                    f"장 마감 정리: 미체결 {cancelled}건 취소, "
                    f"오늘 거래 {summary['total_trades']}건, "
                    f"손익 {summary['total_pnl']:+,.0f}원"
                )
                logger.info(msg)
                await self._telegram.send(msg)
                await log_crud.create_log(
                    db, level="INFO", module="engine", message=msg,
                )
                await db.commit()

        try:
            from app.db.crud.api_logs import cleanup_old_logs
            async with async_session_factory() as db:
                deleted = await cleanup_old_logs(db, "account", keep=100)
                if deleted:
                    logger.info("Cleaned up %d old account API logs", deleted)
                await db.commit()
        except Exception:
            logger.debug("API log cleanup failed", exc_info=True)

        asyncio.create_task(self._delayed_insight_generation())

    async def _promote_insights(self):
        """Promote PENDING insights to OBSERVING at market open (all stocks)."""
        try:
            from app.strategy.insight_validator import InsightValidator
            mode = get_settings().trading_mode.value
            total = 0
            for ticker in self._stocks:
                validator = InsightValidator(ticker=ticker)
                total += await validator.promote_to_observing(mode)
            if total > 0:
                logger.info("Promoted %d insights PENDING → OBSERVING", total)
                await ws_manager.broadcast("INSIGHT_PROMOTED", {"count": total})
        except Exception:
            logger.debug("Insight promotion failed", exc_info=True)

    async def _delayed_insight_generation(self):
        """Run insight generation and validation 10 minutes after market close."""
        await asyncio.sleep(600)
        try:
            from app.strategy.insight_runner import (
                run_daily_insight_generation,
                run_insight_validation,
            )
            await run_daily_insight_generation()
            await run_insight_validation()
        except Exception:
            logger.exception("Delayed insight generation failed")

    _BROADCAST_ONLY = {"market", "realtime"}

    async def _api_log_callback(self, **kwargs):
        """Save engine's KIS API calls to api_logs and broadcast."""
        try:
            category = categorize_api_call(kwargs["path"], kwargs.get("tr_id"))
            kwargs["category"] = category

            broadcast_data = {
                "method": kwargs["method"],
                "path": kwargs["path"],
                "tr_id": kwargs.get("tr_id"),
                "status_code": kwargs["status_code"],
                "success": kwargs["success"],
                "duration_ms": kwargs["duration_ms"],
                "summary": kwargs.get("summary", ""),
                "error_msg": kwargs.get("error_msg"),
                "category": category,
            }

            if category in self._BROADCAST_ONLY:
                broadcast_data["id"] = 0
                broadcast_data["created_at"] = datetime.now().isoformat()
            else:
                async with async_session_factory() as db:
                    log = await create_api_log(db, **kwargs)
                    await db.commit()
                    broadcast_data["id"] = log.id
                    broadcast_data["created_at"] = (
                        log.created_at.isoformat() if log.created_at else None
                    )

            await ws_manager.broadcast("API_LOG", broadcast_data, channel="api_log")
        except Exception:
            logger.debug("Failed to save engine API log", exc_info=True)

    async def _flush_tick_summary_for(self, ss: StockState):
        """Save realtime tick summary for a stock to api_logs."""
        if ss.tick_count == 0:
            return
        summary = (
            f"[{ss.ticker}] 실시간 체결 {ss.tick_count}건 "
            f"(현재가 {ss.tick_last_price:,}원, "
            f"고 {ss.tick_high:,}, 저 {ss.tick_low:,})"
        )
        try:
            async with async_session_factory() as db:
                log = await create_api_log(
                    db,
                    method="WS",
                    path="/ws/realtime-tick",
                    status_code=200,
                    success=True,
                    duration_ms=0,
                    summary=summary,
                    category="realtime",
                )
                await db.commit()
                await ws_manager.broadcast("API_LOG", {
                    "id": log.id,
                    "method": "WS",
                    "path": "/ws/realtime-tick",
                    "tr_id": None,
                    "status_code": 200,
                    "success": True,
                    "duration_ms": 0,
                    "summary": summary,
                    "error_msg": None,
                    "category": "realtime",
                    "created_at": log.created_at.isoformat() if log.created_at else None,
                }, channel="api_log")
        except Exception:
            logger.debug("Failed to save tick summary", exc_info=True)
        ss.tick_count = 0
        ss.tick_high = 0
        ss.tick_low = float("inf")
        ss.tick_last_flush = datetime.now()

    async def _on_tick(self, tick: KISRealtimeTick):
        """Handle real-time price tick from KIS WebSocket (multi-ticker)."""
        ss = self._stocks.get(tick.ticker)
        if not ss:
            return

        self._state.update_price(tick.price)

        ss.tick_acc.on_tick(tick.price, tick.volume)

        candle = ss.tick_acc.pop_candle()
        if candle:
            try:
                from app.db.crud.candles import upsert_candles
                row = {
                    "stock_id": ss.stock_id,
                    "timeframe": "1m",
                    "open_time": candle["open_time"],
                    "open": candle["open"],
                    "high": candle["high"],
                    "low": candle["low"],
                    "close": candle["close"],
                    "volume": candle["volume"],
                }
                async with async_session_factory() as candle_db:
                    await upsert_candles(candle_db, [row])
                    await candle_db.commit()
            except Exception:
                logger.debug("Failed to save tick-based 1m candle", exc_info=True)

        ss.tick_count += 1
        ss.tick_last_price = tick.price
        if tick.price > ss.tick_high:
            ss.tick_high = tick.price
        if tick.price < ss.tick_low:
            ss.tick_low = tick.price

        elapsed = (datetime.now() - ss.tick_last_flush).total_seconds()
        if elapsed >= 60:
            await self._flush_tick_summary_for(ss)

        await ws_manager.broadcast(
            "PRICE_TICK",
            {
                "ticker": tick.ticker,
                "price": tick.price,
                "change": tick.change,
                "change_pct": tick.change_pct,
                "volume": tick.volume,
                "timestamp": tick.timestamp,
            },
            channel="price",
        )


trading_engine = TradingEngine()
