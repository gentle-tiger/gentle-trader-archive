"""실전 계좌 API 연동 테스트 - 토큰 발급 - 현재가 조회 - 잔고/자산 조회"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.kis.base_client import KISBaseClient
from app.config import KISSettings

PROJECT_ROOT = Path(__file__).resolve().parents[2]


async def main():
    kis_settings = KISSettings(_env_file=str(PROJECT_ROOT / ".env.real"))
    print("=" * 60)
    print("실전 계좌 API 테스트")
    print("=" * 60)
    print(f"  Base URL : {kis_settings.kis_base_url}")
    print(f"  계좌번호  : {kis_settings.kis_account_no}-{kis_settings.kis_account_product}")
    print(f"  App Key  : {kis_settings.kis_app_key[:8]}...")
    print()

    client = KISBaseClient(kis=kis_settings)

    print("[1] 토큰 발급 시도...")
    try:
        token_data = await client._request(
            "POST",
            "/oauth2/tokenP",
            json_body={
                "grant_type": "client_credentials",
                "appkey": kis_settings.kis_app_key,
                "appsecret": kis_settings.kis_app_secret,
            },
        )
        token = token_data["access_token"]
        client._access_token = token
        print(f"  OK - 토큰 발급 성공 (token: {token[:20]}...)")
    except Exception as e:
        print(f"  FAIL - 토큰 발급 실패: {e}")
        await client.close()
        return

    print("\n[2] SK하이닉스 현재가 조회...")
    try:
        price_data = await client._request(
            "GET",
            "/uapi/domestic-stock/v1/quotations/inquire-price",
            tr_id="FHKST01010100",
            params={
                "FID_COND_MRKT_DIV_CODE": "J",
                "FID_INPUT_ISCD": "000660",
            },
        )
        out = price_data.get("output", {})
        price = int(out.get("stck_prpr", 0))
        change = int(out.get("prdy_vrss", 0))
        change_pct = float(out.get("prdy_ctrt", 0))
        volume = int(out.get("acml_vol", 0))
        print(f"  OK - 현재가: {price:,}원 (전일비: {change:+,}원, {change_pct:+.2f}%)")
        print(f"       거래량: {volume:,}주")
    except Exception as e:
        print(f"  FAIL - 현재가 조회 실패: {e}")

    print("\n[3] 실전 계좌 잔고 조회...")
    try:
        balance_data = await client._request(
            "GET",
            "/uapi/domestic-stock/v1/trading/inquire-balance",
            tr_id="TTTC8434R",
            params={
                "CANO": kis_settings.kis_account_no,
                "ACNT_PRDT_CD": kis_settings.kis_account_product,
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

        holdings = balance_data.get("output1", [])
        print("\n  [보유 종목]")
        if holdings:
            for item in holdings:
                qty = int(item.get("hldg_qty", 0))
                if qty > 0:
                    name = item.get("prdt_name", "?")
                    ticker = item.get("pdno", "?")
                    avg_price = float(item.get("pchs_avg_pric", 0))
                    cur_price = int(item.get("prpr", 0))
                    pnl = float(item.get("evlu_pfls_amt", 0))
                    pnl_pct = float(item.get("evlu_pfls_rt", 0))
                    print(f"    {name}({ticker}): {qty}주 / 평균 {avg_price:,.0f}원 / 현재 {cur_price:,}원 / 손익 {pnl:+,.0f}원 ({pnl_pct:+.2f}%)")
        else:
            print("    보유 종목 없음")

        summary = balance_data.get("output2", [{}])
        info = summary[0] if summary else {}
        total_eval = float(info.get("tot_evlu_amt", 0))
        total_pnl = float(info.get("evlu_pfls_smtl_amt", 0))
        cash = float(info.get("dnca_tot_amt", 0))
        stock_eval = float(info.get("scts_evlu_amt", 0))

        print("\n  [계좌 요약]")
        print(f"    예수금(현금)  : {cash:>15,.0f}원")
        print(f"    주식 평가액   : {stock_eval:>15,.0f}원")
        print(f"    총 평가액     : {total_eval:>15,.0f}원")
        print(f"    평가 손익     : {total_pnl:>+15,.0f}원")

    except Exception as e:
        print(f"  FAIL - 잔고 조회 실패: {e}")

    await client.close()
    print("\n" + "=" * 60)
    print("실전 계좌 테스트 완료")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
