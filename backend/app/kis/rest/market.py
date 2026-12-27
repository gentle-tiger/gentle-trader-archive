from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any

from app.config import TradingMode, get_settings
from app.kis.base_client import KISBaseClient

logger = logging.getLogger(__name__)


class KISMarket:
    """KIS market data API (price, candles, etc.)."""

    def __init__(self, client: KISBaseClient):
        self._client = client

    def _tr_id(self, real_id: str, mock_id: str) -> str:
        mode = get_settings().trading_mode
        return mock_id if mode == TradingMode.MOCK else real_id

    async def get_current_price(self, ticker: str) -> dict[str, Any]:
        """Get current stock price."""
        data = await self._client._request(
            "GET",
            "/uapi/domestic-stock/v1/quotations/inquire-price",
            tr_id=self._tr_id("FHKST01010100", "FHKST01010100"),
            params={
                "FID_COND_MRKT_DIV_CODE": "J",
                "FID_INPUT_ISCD": ticker,
            },
        )
        output = data.get("output", {})
        return {
            "ticker": ticker,
            "price": int(output.get("stck_prpr", 0)),
            "change": int(output.get("prdy_vrss", 0)),
            "change_pct": float(output.get("prdy_ctrt", 0)),
            "volume": int(output.get("acml_vol", 0)),
            "high": int(output.get("stck_hgpr", 0)),
            "low": int(output.get("stck_lwpr", 0)),
            "open": int(output.get("stck_oprc", 0)),
        }

    async def get_daily_candles(
        self,
        ticker: str,
        end_date: str = "",
        start_date: str = "",
        period: str = "D",
        adjust: bool = True,
    ) -> list[dict]:
        """Get daily OHLCV candles. period: D=day, W=week, M=month."""
        if not end_date:
            end_date = datetime.now().strftime("%Y%m%d")
        if not start_date:
            start_date = (datetime.now() - timedelta(days=100)).strftime("%Y%m%d")

        data = await self._client._request(
            "GET",
            "/uapi/domestic-stock/v1/quotations/inquire-daily-itemchartprice",
            tr_id=self._tr_id("FHKST03010100", "FHKST03010100"),
            params={
                "FID_COND_MRKT_DIV_CODE": "J",
                "FID_INPUT_ISCD": ticker,
                "FID_INPUT_DATE_1": start_date,
                "FID_INPUT_DATE_2": end_date,
                "FID_PERIOD_DIV_CODE": period,
                "FID_ORG_ADJ_PRC": "0" if adjust else "1",
            },
        )
        candles = []
        for item in data.get("output2", []):
            if not item.get("stck_bsop_date"):
                continue
            candles.append({
                "open_time": datetime.strptime(item["stck_bsop_date"], "%Y%m%d"),
                "open": float(item.get("stck_oprc", 0)),
                "high": float(item.get("stck_hgpr", 0)),
                "low": float(item.get("stck_lwpr", 0)),
                "close": float(item.get("stck_clpr", 0)),
                "volume": int(item.get("acml_vol", 0)),
            })
        return candles

    async def get_minute_candles(
        self,
        ticker: str,
        time_unit: str = "1",
        input_hour: str = "",
    ) -> list[dict]:
        """Get intraday minute candles. time_unit: 1,5,15,30,60."""
        if not input_hour:
            input_hour = datetime.now().strftime("%H%M%S")

        data = await self._client._request(
            "GET",
            "/uapi/domestic-stock/v1/quotations/inquire-time-itemchartprice",
            tr_id=self._tr_id("FHKST03010200", "FHKST03010200"),
            params={
                "FID_COND_MRKT_DIV_CODE": "J",
                "FID_INPUT_ISCD": ticker,
                "FID_ETC_CLS_CODE": "",
                "FID_INPUT_HOUR_1": input_hour,
                "FID_PW_DATA_INCU_YN": "Y",
            },
        )
        candles = []
        today = datetime.now().strftime("%Y%m%d")
        for item in data.get("output2", []):
            time_str = item.get("stck_cntg_hour", "")
            if not time_str:
                continue
            dt = datetime.strptime(f"{today}{time_str}", "%Y%m%d%H%M%S")
            candles.append({
                "open_time": dt,
                "open": float(item.get("stck_oprc", 0)),
                "high": float(item.get("stck_hgpr", 0)),
                "low": float(item.get("stck_lwpr", 0)),
                "close": float(item.get("stck_prpr", 0)),
                "volume": int(item.get("cntg_vol", 0)),
            })
        return candles
