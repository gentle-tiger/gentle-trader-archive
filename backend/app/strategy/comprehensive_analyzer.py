"""Comprehensive technical analysis engine for SK하이닉스."""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Any

import pandas as pd

from app.config import TradingMode, get_settings
from app.kis.base_client import KISBaseClient
from app.kis.rest.auth import KISAuth
from app.kis.rest.market import KISMarket
from app.strategy.indicators import add_indicators, bollinger_bands

logger = logging.getLogger(__name__)

MINUTE_TIMEFRAMES = ["1", "5", "15", "30", "60"]


class ComprehensiveAnalyzer:
    """Run full technical analysis using KIS market data."""

    def __init__(self, ticker: str):
        self.ticker = ticker
        self._client = KISBaseClient()
        self._auth = KISAuth(self._client)
        self._market = KISMarket(self._client)

    @property
    def _delay(self) -> float:
        """Rate-limit delay: 0.6s for MOCK, 0.1s for REAL."""
        mode = get_settings().trading_mode
        return 0.6 if mode == TradingMode.MOCK else 0.1


    async def _collect_data(self) -> dict[str, pd.DataFrame]:
        """Fetch daily, weekly, and minute candles from KIS API."""
        await self._auth.ensure_token()
        frames: dict[str, pd.DataFrame] = {}

        end = datetime.now().strftime("%Y%m%d")
        start = (datetime.now() - timedelta(days=365)).strftime("%Y%m%d")

        daily = await self._market.get_daily_candles(
            self.ticker, start_date=start, end_date=end, period="D"
        )
        if daily:
            frames["D"] = pd.DataFrame(daily).sort_values("open_time").reset_index(drop=True)
        await asyncio.sleep(self._delay)

        weekly = await self._market.get_daily_candles(
            self.ticker, start_date=start, end_date=end, period="W"
        )
        if weekly:
            frames["W"] = pd.DataFrame(weekly).sort_values("open_time").reset_index(drop=True)
        await asyncio.sleep(self._delay)

        for tu in MINUTE_TIMEFRAMES:
            try:
                candles = await self._market.get_minute_candles(self.ticker, time_unit=tu)
                if candles:
                    df = pd.DataFrame(candles).sort_values("open_time").reset_index(drop=True)
                    frames[f"{tu}m"] = df
            except Exception:
                logger.warning("Failed to fetch %sm candles", tu, exc_info=True)
            await asyncio.sleep(self._delay)

        return frames


    def _analyze_support_resistance(self, frames: dict[str, pd.DataFrame]) -> dict[str, Any]:
        """Cluster swing highs/lows from daily and weekly candles."""
        levels: list[dict] = []

        for tf_key in ("D", "W"):
            df = frames.get(tf_key)
            if df is None or len(df) < 5:
                continue
            highs = df["high"].values
            lows = df["low"].values

            for i in range(2, len(df) - 2):
                if highs[i] >= max(highs[i - 2 : i]) and highs[i] >= max(highs[i + 1 : i + 3]):
                    levels.append({"price": float(highs[i]), "type": "resistance", "tf": tf_key})
                if lows[i] <= min(lows[i - 2 : i]) and lows[i] <= min(lows[i + 1 : i + 3]):
                    levels.append({"price": float(lows[i]), "type": "support", "tf": tf_key})

        if not levels:
            return {"levels": [], "summary": "데이터 부족"}

        levels.sort(key=lambda x: x["price"])
        clusters: list[dict] = []
        used = set()
        for i, lv in enumerate(levels):
            if i in used:
                continue
            cluster_prices = [lv["price"]]
            cluster_types = [lv["type"]]
            for j in range(i + 1, len(levels)):
                if j in used:
                    continue
                if abs(levels[j]["price"] - lv["price"]) / lv["price"] < 0.015:
                    cluster_prices.append(levels[j]["price"])
                    cluster_types.append(levels[j]["type"])
                    used.add(j)
            used.add(i)
            avg_price = round(sum(cluster_prices) / len(cluster_prices))
            dominant = max(set(cluster_types), key=cluster_types.count)
            clusters.append({
                "price": avg_price,
                "type": dominant,
                "strength": len(cluster_prices),
            })

        clusters.sort(key=lambda x: -x["strength"])

        support = [c for c in clusters if c["type"] == "support"]
        resistance = [c for c in clusters if c["type"] == "resistance"]

        return {
            "levels": clusters[:20],
            "top_support": support[:5] if support else [],
            "top_resistance": resistance[:5] if resistance else [],
            "summary": f"지지 {len(support)}개, 저항 {len(resistance)}개 레벨 감지",
        }

    def _analyze_ma_trend(self, frames: dict[str, pd.DataFrame]) -> dict[str, Any]:
        """Score MA5/MA20 alignment across all timeframes."""
        tf_scores: dict[str, dict] = {}
        total_score = 0
        count = 0

        for tf_key, df in frames.items():
            if len(df) < 20:
                continue
            df = add_indicators(df)
            last = df.iloc[-1]
            close = float(last["close"])
            ma5 = float(last["ma_short"]) if pd.notna(last.get("ma_short")) else None
            ma20 = float(last["ma_long"]) if pd.notna(last.get("ma_long")) else None

            if ma5 is None or ma20 is None:
                continue

            score = 0
            if close > ma5 > ma20:
                score = 1
            elif close > ma5 and ma5 <= ma20:
                score = 0.5
            elif close < ma5 < ma20:
                score = -1
            elif close < ma5 and ma5 >= ma20:
                score = -0.5

            tf_scores[tf_key] = {
                "close": close,
                "ma5": round(ma5),
                "ma20": round(ma20),
                "score": score,
                "trend": "상승" if score > 0 else ("하락" if score < 0 else "중립"),
            }
            total_score += score
            count += 1

        avg_score = round(total_score / count, 2) if count else 0

        if avg_score > 0.5:
            trend_label = "강한 상승 추세"
        elif avg_score > 0:
            trend_label = "약한 상승 추세"
        elif avg_score > -0.5:
            trend_label = "약한 하락 추세"
        else:
            trend_label = "강한 하락 추세"

        return {
            "timeframes": tf_scores,
            "avg_score": avg_score,
            "trend": trend_label,
            "summary": f"이평선 정렬 점수 {avg_score} ({trend_label}), 분석 TF {count}개",
        }

    def _analyze_bollinger(self, frames: dict[str, pd.DataFrame]) -> dict[str, Any]:
        """Detect BB squeeze and breakout across timeframes."""
        tf_results: dict[str, dict] = {}

        for tf_key, df in frames.items():
            if len(df) < 20:
                continue
            close = df["close"]
            upper, middle, lower = bollinger_bands(close)
            df = df.copy()
            df["bb_upper"] = upper
            df["bb_middle"] = middle
            df["bb_lower"] = lower
            df["bb_width"] = (upper - lower) / middle

            last = df.iloc[-1]
            if pd.isna(last["bb_width"]):
                continue

            width = float(last["bb_width"])
            price = float(last["close"])
            bb_up = float(last["bb_upper"])
            bb_lo = float(last["bb_lower"])
            bb_mid = float(last["bb_middle"])

            recent_widths = df["bb_width"].dropna().tail(50)
            percentile = (recent_widths < width).sum() / len(recent_widths) * 100

            is_squeeze = percentile < 20
            is_breakout_up = price > bb_up
            is_breakout_down = price < bb_lo

            status = "스퀴즈" if is_squeeze else ("상단돌파" if is_breakout_up else ("하단돌파" if is_breakout_down else "정상"))

            tf_results[tf_key] = {
                "width": round(width, 4),
                "percentile": round(percentile, 1),
                "price": price,
                "upper": round(bb_up),
                "middle": round(bb_mid),
                "lower": round(bb_lo),
                "status": status,
            }

        squeeze_tfs = [k for k, v in tf_results.items() if v["status"] == "스퀴즈"]
        breakout_tfs = [k for k, v in tf_results.items() if "돌파" in v["status"]]

        return {
            "timeframes": tf_results,
            "squeeze_timeframes": squeeze_tfs,
            "breakout_timeframes": breakout_tfs,
            "summary": f"스퀴즈 TF: {squeeze_tfs or '없음'}, 돌파 TF: {breakout_tfs or '없음'}",
        }

    def _analyze_volume(self, frames: dict[str, pd.DataFrame]) -> dict[str, Any]:
        """Volume MA, spike detection, price-volume correlation."""
        tf_results: dict[str, dict] = {}

        for tf_key, df in frames.items():
            if len(df) < 20 or "volume" not in df.columns:
                continue
            vol = df["volume"].astype(float)
            vol_ma20 = vol.rolling(20).mean()

            last_vol = float(vol.iloc[-1])
            last_vol_ma = float(vol_ma20.iloc[-1]) if pd.notna(vol_ma20.iloc[-1]) else None

            if last_vol_ma is None or last_vol_ma == 0:
                continue

            vol_ratio = round(last_vol / last_vol_ma, 2)
            is_spike = vol_ratio >= 2.0

            recent = df.tail(20)
            price_change = recent["close"].pct_change().dropna()
            vol_change = recent["volume"].astype(float).pct_change().dropna()
            if len(price_change) >= 5 and len(vol_change) >= 5:
                corr = round(float(price_change.corr(vol_change)), 3)
            else:
                corr = None

            spike_count = 0
            if last_vol_ma > 0:
                spike_count = int((vol.tail(20) / vol_ma20.tail(20) >= 2.0).sum())

            tf_results[tf_key] = {
                "last_volume": int(last_vol),
                "volume_ma20": int(last_vol_ma),
                "volume_ratio": vol_ratio,
                "is_spike": is_spike,
                "spike_count_20": spike_count,
                "price_vol_corr": corr,
            }

        spike_tfs = [k for k, v in tf_results.items() if v["is_spike"]]

        return {
            "timeframes": tf_results,
            "spike_timeframes": spike_tfs,
            "summary": f"거래량 스파이크 TF: {spike_tfs or '없음'}",
        }

    def _analyze_momentum(self, frames: dict[str, pd.DataFrame]) -> dict[str, Any]:
        """ROC, consecutive up/down days, price vs MA position."""
        tf_results: dict[str, dict] = {}

        for tf_key, df in frames.items():
            if len(df) < 20:
                continue
            close = df["close"].astype(float)

            roc_period = min(10, len(close) - 1)
            roc = round(float((close.iloc[-1] / close.iloc[-1 - roc_period] - 1) * 100), 2)

            changes = close.diff().dropna()
            consecutive = 0
            direction = "flat"
            for c in reversed(changes.values):
                if c > 0:
                    if direction == "flat":
                        direction = "up"
                    if direction == "up":
                        consecutive += 1
                    else:
                        break
                elif c < 0:
                    if direction == "flat":
                        direction = "down"
                    if direction == "down":
                        consecutive += 1
                    else:
                        break
                else:
                    break

            ma20 = close.rolling(20).mean()
            last_price = float(close.iloc[-1])
            last_ma20 = float(ma20.iloc[-1]) if pd.notna(ma20.iloc[-1]) else None
            position = None
            if last_ma20:
                position = round((last_price / last_ma20 - 1) * 100, 2)

            tf_results[tf_key] = {
                "roc": roc,
                "consecutive_days": consecutive,
                "consecutive_direction": direction,
                "price": last_price,
                "price_vs_ma20_pct": position,
            }

        return {
            "timeframes": tf_results,
            "summary": self._momentum_summary(tf_results),
        }

    @staticmethod
    def _momentum_summary(tf_results: dict) -> str:
        daily = tf_results.get("D")
        if daily:
            roc = daily["roc"]
            cons = daily["consecutive_days"]
            direction = "상승" if daily["consecutive_direction"] == "up" else "하락"
            return f"일봉 ROC {roc}%, 연속 {cons}일 {direction}"
        return "일봉 데이터 없음"


    async def run(self) -> dict[str, Any]:
        """Execute full analysis and return combined results."""
        frames = await self._collect_data()

        if not frames:
            return {
                "error": "데이터 수집 실패",
                "summary": "KIS API에서 데이터를 가져올 수 없습니다",
            }

        sr = self._analyze_support_resistance(frames)
        ma = self._analyze_ma_trend(frames)
        bb = self._analyze_bollinger(frames)
        vol = self._analyze_volume(frames)
        mom = self._analyze_momentum(frames)

        parts = [
            f"[추세] {ma['trend']}",
            f"[지지/저항] {sr['summary']}",
            f"[BB] {bb['summary']}",
            f"[거래량] {vol['summary']}",
            f"[모멘텀] {mom['summary']}",
        ]
        summary = " | ".join(parts)

        return {
            "support_resistance": sr,
            "ma_trend": ma,
            "bb_analysis": bb,
            "volume_analysis": vol,
            "momentum": mom,
            "timeframes_collected": list(frames.keys()),
            "summary": summary,
        }
