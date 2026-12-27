from __future__ import annotations

import logging
from typing import Any

from app.config import TradingMode, get_settings
from app.kis.base_client import KISBaseClient

logger = logging.getLogger(__name__)


class KISBalance:
    """KIS account balance API."""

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

    async def get_balance(self) -> dict[str, Any]:
        """Get account balance and holdings."""
        data = await self._client._request(
            "GET",
            "/uapi/domestic-stock/v1/trading/inquire-balance",
            tr_id=self._tr_id("TTTC8434R", "VTTC8434R"),
            params={
                "CANO": self._account_no,
                "ACNT_PRDT_CD": self._account_prod,
                "AFHR_FLPR_YN": "N",
                "OFL_YN": "",
                "INQR_DVSN": "02",
                "UNPR_DVSN": "01",
                "FUND_STTL_ICLD_YN": "N",
                "FNCG_AMT_AUTO_RDPT_YN": "N",
                "PRCS_DVSN": "01",
                "CTX_AREA_FK100": "",
                "CTX_AREA_NK100": "",
            },
        )

        holdings = []
        for item in data.get("output1", []):
            hldg_qty = int(item.get("hldg_qty", 0))
            ord_psbl_qty = int(item.get("ord_psbl_qty", 0))
            evlu_amt = float(item.get("evlu_amt", 0))

            # 보유 중이거나, 매도 주문 걸려서 hldg_qty=0이지만 평가금액 있는 경우
            if hldg_qty > 0 or evlu_amt > 0:
                # 매도 예약 수량: 보유 - 주문가능
                sell_order_qty = max(0, hldg_qty - ord_psbl_qty)
                holdings.append({
                    "ticker": item.get("pdno", ""),
                    "name": item.get("prdt_name", ""),
                    "quantity": hldg_qty,
                    "avg_price": float(item.get("pchs_avg_pric", 0)),
                    "current_price": int(item.get("prpr", 0)),
                    "pnl": float(item.get("evlu_pfls_amt", 0)),
                    "pnl_pct": float(item.get("evlu_pfls_rt", 0)),
                    "sell_order_qty": sell_order_qty,
                })

        summary = data.get("output2", [{}])
        account_info = summary[0] if summary else {}

        return {
            "holdings": holdings,
            "total_eval": float(account_info.get("tot_evlu_amt", 0)),
            "total_pnl": float(account_info.get("evlu_pfls_smtl_amt", 0)),
            "available_cash": float(account_info.get("dnca_tot_amt", 0)),
        }
