from __future__ import annotations

import logging
from typing import Any

from app.config import TradingMode, get_settings
from app.kis.base_client import KISBaseClient

logger = logging.getLogger(__name__)


class KISOrder:
    """KIS order API (buy, sell, cancel, unfilled)."""

    def __init__(self, client: KISBaseClient):
        self._client = client

    def _tr_id(self, real_id: str, mock_id: str) -> str:
        mode = get_settings().trading_mode
        return mock_id if mode == TradingMode.MOCK else real_id

    @property
    def _account_no(self) -> str:
        return get_settings().kis.kis_account_no

    @property
    def _account_prod(self) -> str:
        return get_settings().kis.kis_account_product

    async def buy_market(self, ticker: str, quantity: int) -> dict[str, Any]:
        """Place a market buy order (시장가 매수)."""
        data = await self._client._request(
            "POST",
            "/uapi/domestic-stock/v1/trading/order-cash",
            tr_id=self._tr_id("TTTC0802U", "VTTC0802U"),
            json_body={
                "CANO": self._account_no,
                "ACNT_PRDT_CD": self._account_prod,
                "PDNO": ticker,
                "ORD_DVSN": "01",
                "ORD_QTY": str(quantity),
                "ORD_UNPR": "0",
            },
        )
        output = data.get("output", {})
        order_no = output.get("ODNO", "")
        logger.info("BUY MARKET order placed: %s x %d (order_no=%s)", ticker, quantity, order_no)
        return {"order_no": order_no, "raw": output}

    async def sell_market(self, ticker: str, quantity: int) -> dict[str, Any]:
        """Place a market sell order (시장가 매도)."""
        data = await self._client._request(
            "POST",
            "/uapi/domestic-stock/v1/trading/order-cash",
            tr_id=self._tr_id("TTTC0801U", "VTTC0801U"),
            json_body={
                "CANO": self._account_no,
                "ACNT_PRDT_CD": self._account_prod,
                "PDNO": ticker,
                "ORD_DVSN": "01",
                "ORD_QTY": str(quantity),
                "ORD_UNPR": "0",
            },
        )
        output = data.get("output", {})
        order_no = output.get("ODNO", "")
        logger.info("SELL MARKET order placed: %s x %d (order_no=%s)", ticker, quantity, order_no)
        return {"order_no": order_no, "raw": output}

    async def cancel_order(self, order_no: str, ticker: str, quantity: int) -> dict[str, Any]:
        """Cancel an existing order."""
        data = await self._client._request(
            "POST",
            "/uapi/domestic-stock/v1/trading/order-rvsecncl",
            tr_id=self._tr_id("TTTC0803U", "VTTC0803U"),
            json_body={
                "CANO": self._account_no,
                "ACNT_PRDT_CD": self._account_prod,
                "KRX_FWDG_ORD_ORGNO": "",
                "ORGN_ODNO": order_no,
                "ORD_DVSN": "00",
                "RVSE_CNCL_DVSN_CD": "02",
                "ORD_QTY": str(quantity),
                "ORD_UNPR": "0",
                "QTY_ALL_ORD_YN": "Y",
            },
        )
        logger.info("Order cancelled: %s", order_no)
        return data.get("output", {})

    async def check_order_filled(self, order_no: str) -> dict[str, Any] | None:
        """Check if a specific order has been filled via 체결조회."""
        import datetime
        today = datetime.date.today().strftime("%Y%m%d")

        data = await self._client._request(
            "GET",
            "/uapi/domestic-stock/v1/trading/inquire-daily-ccld",
            tr_id=self._tr_id("TTTC8001R", "VTTC8001R"),
            params={
                "CANO": self._account_no,
                "ACNT_PRDT_CD": self._account_prod,
                "INQR_STRT_DT": today,
                "INQR_END_DT": today,
                "SLL_BUY_DVSN_CD": "00",
                "INQR_DVSN": "00",
                "PDNO": "",
                "CCLD_DVSN": "01",
                "ORD_GNO_BRNO": "",
                "ODNO": order_no,
                "INQR_DVSN_3": "00",
                "INQR_DVSN_1": "",
                "CTX_AREA_FK100": "",
                "CTX_AREA_NK100": "",
            },
        )

        for item in data.get("output1", []):
            if item.get("odno") == order_no:
                filled_qty = int(item.get("tot_ccld_qty", 0))
                filled_price = float(item.get("avg_prvs", 0))
                if filled_qty > 0:
                    logger.info(
                        "Order %s filled: %d주 @ %s원",
                        order_no, filled_qty, f"{filled_price:,.0f}",
                    )
                    return {
                        "filled_qty": filled_qty,
                        "filled_price": filled_price,
                        "ticker": item.get("pdno", ""),
                        "order_type": "BUY" if item.get("sll_buy_dvsn_cd") == "02" else "SELL",
                    }
        return None

    async def get_unfilled_orders(self) -> list[dict]:
        """Get list of unfilled orders."""
        data = await self._client._request(
            "GET",
            "/uapi/domestic-stock/v1/trading/inquire-psbl-rvsecncl",
            tr_id=self._tr_id("TTTC8036R", "VTTC8036R"),
            params={
                "CANO": self._account_no,
                "ACNT_PRDT_CD": self._account_prod,
                "CTX_AREA_FK100": "",
                "CTX_AREA_NK100": "",
                "INQR_DVSN_1": "0",
                "INQR_DVSN_2": "0",
            },
        )
        return data.get("output", [])
