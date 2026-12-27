from __future__ import annotations

import logging
from typing import Any

from app.kis.base_client import KISBaseClient

logger = logging.getLogger(__name__)


class KISForeign:
    """KIS foreign investor data API."""

    def __init__(self, client: KISBaseClient):
        self._client = client

    async def get_foreign_daily(self, ticker: str) -> dict[str, Any]:
        """Get foreign investor daily net buy data (confirmed previous day)."""
        data = await self._client._request(
            "GET",
            "/uapi/domestic-stock/v1/quotations/inquire-investor",
            tr_id="FHKST01010900",
            params={
                "FID_COND_MRKT_DIV_CODE": "J",
                "FID_INPUT_ISCD": ticker,
            },
        )
        items = data.get("output", [])
        result = []
        for item in items:
            result.append({
                "date": item.get("stck_bsop_date", ""),
                "foreign_net_qty": int(item.get("frgn_ntby_qty", 0)),
                "foreign_net_amount": int(item.get("frgn_ntby_tr_pbmn", 0)),
                "institution_net_qty": int(item.get("orgn_ntby_qty", 0)),
            })
        return {"ticker": ticker, "data": result}

    async def get_foreign_realtime_estimate(self, ticker: str) -> dict[str, Any]:
        """Get estimated foreign net buy during market hours."""
        data = await self._client._request(
            "GET",
            "/uapi/domestic-stock/v1/quotations/inquire-member",
            tr_id="FHKST01010600",
            params={
                "FID_COND_MRKT_DIV_CODE": "J",
                "FID_INPUT_ISCD": ticker,
            },
        )
        return {"ticker": ticker, "members": data.get("output", [])}
