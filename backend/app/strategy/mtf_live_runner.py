"""Multi-timeframe live analysis runner."""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime

import pandas as pd

from app.config import TradingMode, get_settings
from app.db.base import async_session_factory
from app.db.crud.candles import upsert_candles
from app.db.crud.tf_breakdown_events import create_tf_breakdown_event
from app.kis.base_client import KISBaseClient
from app.kis.rest.auth import KISAuth
from app.kis.rest.market import KISMarket
from app.strategy.indicators import add_indicators
from app.strategy.mtf_analyzer import MtfAnalyzer, TIMEFRAMES

logger = logging.getLogger(__name__)

#   실전투자: 초당 20건 → 0.1s delay
#   모의투자: 초당 2건  → 0.6s delay (여유 포함)
_API_DELAY_REAL = 0.1
_API_DELAY_MOCK = 0.6


class MtfLiveRunner:
    """Fetches multi-TF candle data from KIS and runs MtfAnalyzer."""

    def __init__(
        self,
        ticker: str,
        ma_short: int = 5,
        ma_long: int = 20,
        stock_id: int | None = None,
    ):
        self.ticker = ticker
        self.ma_short = ma_short
        self.ma_long = ma_long
        self._stock_id = stock_id
        settings = get_settings()
        self.mode = settings.trading_mode.value

        self._client = KISBaseClient()
        self._auth = KISAuth(self._client)
        self._market = KISMarket(self._client)
        self._analyzer = MtfAnalyzer(
            ticker=ticker, mode=self.mode, source="LIVE",
            min_divergence_pct=0.5, cooldown_seconds=60,
        )
        self._latest_rows: dict[str, dict] = {}

    _TF_TO_UNIT = {
        "5m": "5",
        "10m": "10",
        "15m": "15",
        "30m": "30",
        "60m": "60",
    }

    async def _save_candles(self, candles: list[dict], timeframe: str) -> None:
        """Persist fetched candles to DB via upsert (same as engine._save_intraday_candles)."""
        if not candles or not self._stock_id:
            return
        try:
            rows = []
            for c in candles:
                open_time_str = c.get("open_time", "")
                if not open_time_str:
                    continue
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

    async def _fetch_tf_data(self, tf: str) -> pd.DataFrame | None:
        """Fetch candle data for a single timeframe from KIS API."""
        unit = self._TF_TO_UNIT.get(tf)
        if unit is None:
            return None
        try:
            raw = await self._market.get_minute_candles(self.ticker, time_unit=unit)
            if not raw:
                return None
            await self._save_candles(raw, tf)
            df = pd.DataFrame(raw)
            df["open_time"] = pd.to_datetime(df["open_time"])
            df = df.sort_values("open_time").reset_index(drop=True)
            df.index = pd.DatetimeIndex(df["open_time"])
            df = add_indicators(df, self.ma_short, self.ma_long)
            if tf == "60m":
                from app.strategy.indicators import moving_average as ma_func, rsi as rsi_func
                df["ma60"] = ma_func(df["close"], 60)
                df["rsi"] = rsi_func(df["close"], 14)
            return df
        except Exception:
            logger.exception("Failed to fetch %s candles for %s", tf, self.ticker)
            return None

    async def run_analysis(self) -> int:
        """Fetch all TF data, run analysis, save events to DB."""
        await self._auth.get_access_token()

        tf_dataframes: dict[str, pd.DataFrame] = {}
        for tf in TIMEFRAMES:
            df = await self._fetch_tf_data(tf)
            if df is not None and not df.empty:
                tf_dataframes[tf] = df
                row = df.iloc[-1]
                state: dict = {
                    "ma_short": float(row["ma_short"]) if pd.notna(row.get("ma_short")) else None,
                    "ma_long": float(row["ma_long"]) if pd.notna(row.get("ma_long")) else None,
                    "above_ma": (
                        float(row["close"]) >= float(row["ma_long"])
                        if pd.notna(row.get("ma_long")) else False
                    ),
                    "close": float(row["close"]),
                }
                if tf == "60m":
                    ma60_val = float(row["ma60"]) if pd.notna(row.get("ma60")) else None
                    state["ma60"] = ma60_val
                    state["rsi14"] = float(row["rsi"]) if pd.notna(row.get("rsi")) else None
                    state["above_ma60"] = (
                        float(row["close"]) >= ma60_val if ma60_val else None
                    )
                self._latest_rows[tf] = state
            mode = get_settings().trading_mode
            delay = _API_DELAY_MOCK if mode == TradingMode.MOCK else _API_DELAY_REAL
            await asyncio.sleep(delay)

        if len(tf_dataframes) < 2:
            logger.warning("Not enough TF data to analyze (got %d)", len(tf_dataframes))
            return 0

        events = self._analyzer.analyze_candle_set(
            tf_dataframes, event_time=datetime.now()
        )

        if not events:
            return 0

        saved = 0
        async with async_session_factory() as db:
            try:
                for ev in events:
                    await create_tf_breakdown_event(db, **ev.to_dict())
                    saved += 1
                await db.commit()
                logger.info(
                    "MTF live: saved %d events for %s", saved, self.ticker
                )
            except Exception:
                await db.rollback()
                logger.exception("Failed to save MTF events")
                saved = 0

        return saved

    def get_tf_state(self, tf: str) -> dict | None:
        """Return the latest tracked state for a given timeframe."""
        return self._latest_rows.get(tf) or self._analyzer._prev.get(tf)

    async def close(self):
        await self._client.close()
