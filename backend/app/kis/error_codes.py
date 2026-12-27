"""KIS Open API error codes and custom exceptions.

Total: 100 error codes
- EGW  (49): Gateway common errors
- OPSQ (24): REST API errors
- OPSP (27): WebSocket errors

Reference:
- Access token validity: 24 hours from issuance
- Token issuance: max 1 per day; frequent issuance may cause restrictions
- Customer center: 1544-5000
- Management: KIS Developers > https://apiportal.koreainvestment.com
"""

from __future__ import annotations

import logging
from enum import Enum
from typing import Any

logger = logging.getLogger(__name__)


class EGWCode(str, Enum):
    """Gateway common error codes (EGW)."""

    TEMPORARY_ERROR         = "EGW00001"  # 일시적 오류가 발생했습니다.
    SERVER_ERROR            = "EGW00002"  # 서버 에러가 발생했습니다.
    ACCESS_DENIED           = "EGW00003"  # 접근이 거부되었습니다.
    UNAUTHORIZED_CUSTOMER   = "EGW00004"  # 권한을 부여받지 않은 고객입니다.

    INVALID_REQUEST         = "EGW00101"  # 유효하지 않은 요청입니다.
    APPKEY_REQUIRED         = "EGW00102"  # AppKey는 필수입니다.
    INVALID_APPKEY          = "EGW00103"  # 유효하지 않은 AppKey입니다.
    APPSECRET_REQUIRED      = "EGW00104"  # AppSecret은 필수입니다.
    INVALID_APPSECRET       = "EGW00105"  # 유효하지 않은 AppSecret입니다.
    REDIRECT_URI_REQUIRED   = "EGW00106"  # redirect_uri는 필수입니다.
    INVALID_REDIRECT_URI    = "EGW00107"  # 유효하지 않은 redirect_uri입니다.
    INVALID_SERVICE         = "EGW00108"  # 유효하지 않은 서비스구분(service)입니다.
    SCOPE_REQUIRED          = "EGW00109"  # scope는 필수입니다.
    INVALID_SCOPE           = "EGW00110"  # 유효하지 않은 scope 입니다.
    INVALID_STATE           = "EGW00111"  # 유효하지 않은 state 입니다.
    INVALID_GRANT           = "EGW00112"  # 유효하지 않은 grant 입니다.
    RESPONSE_TYPE_REQUIRED  = "EGW00113"  # 응답구분(response_type)은 필수입니다.
    UNSUPPORTED_RESPONSE_TYPE = "EGW00114"  # 지원하지 않는 응답구분(response_type)입니다.
    GRANT_TYPE_REQUIRED     = "EGW00115"  # 권한부여 타입(grant_type)은 필수입니다.
    UNSUPPORTED_GRANT_TYPE  = "EGW00116"  # 지원하지 않는 권한부여 타입(grant_type)입니다.
    UNSUPPORTED_TOKEN_TYPE  = "EGW00117"  # 지원하지 않는 토큰 타입(token_type)입니다.
    INVALID_CODE            = "EGW00118"  # 유효하지 않은 code 입니다.
    CODE_NOT_FOUND          = "EGW00119"  # code를 찾을 수 없습니다.
    CODE_EXPIRED            = "EGW00120"  # 기간이 만료된 code 입니다.
    INVALID_TOKEN           = "EGW00121"  # 유효하지 않은 token 입니다.
    TOKEN_NOT_FOUND         = "EGW00122"  # token을 찾을 수 없습니다.
    TOKEN_EXPIRED           = "EGW00123"  # 기간이 만료된 token 입니다.
    INVALID_SESSION_KEY     = "EGW00124"  # 유효하지 않은 session_key 입니다.
    SESSION_KEY_NOT_FOUND   = "EGW00125"  # session_key를 찾을 수 없습니다.
    SESSION_KEY_EXPIRED     = "EGW00126"  # 기간이 만료된 session_key 입니다.
    INVALID_CLIENT_ID       = "EGW00127"  # 유효하지 않은 client_id 입니다.
    CLIENT_ID_NOT_FOUND     = "EGW00128"  # client_id를 찾을 수 없습니다.

    TOKEN_ISSUE_LIMIT       = "EGW00201"  # 1일 토큰 발급 허용횟수를 초과하였습니다.
    RATE_LIMITED            = "EGW00202"  # 과도한 요청에 의해 서비스가 일시 지연됩니다.
    SERVICE_NOT_SUBSCRIBED  = "EGW00203"  # 신청하지 않은 서비스입니다.
    SERVICE_TERMINATED      = "EGW00204"  # 서비스가 종료되었습니다.
    SERVICE_SUSPENDED       = "EGW00205"  # 임시 중지 서비스입니다.
    SERVICE_PERIOD_EXPIRED  = "EGW00206"  # 기간이 종료된 서비스입니다.
    SERVICE_SCOPE_EXCEEDED  = "EGW00207"  # 사용 범위를 초과한 서비스입니다.
    USER_NOT_FOUND          = "EGW00208"  # 사용자를 찾을 수 없습니다.
    TOKEN_APPKEY_MISMATCH   = "EGW00209"  # 접근토큰과 AppKey가 서로 다른 고객입니다.
    IP_NOT_ALLOWED          = "EGW00210"  # 잘못된 접근입니다 : API 호출 허용 범위가 아닙니다.
    TRANSACTION_NOT_FOUND   = "EGW00211"  # 트랜잭션이 존재하지 않습니다.
    API_CALL_LIMIT_EXCEEDED = "EGW00212"  # API 호출횟수가 초과되었습니다.

    GATEWAY_ROUTING_ERROR   = "EGW00300"  # Gateway 라우팅 오류가 발생했습니다.
    CONNECTION_TIMEOUT      = "EGW00301"  # 연결 시간이 초과되었습니다. 직전 거래를 반드시 확인하세요.
    TRANSACTION_TIMEOUT     = "EGW00302"  # 거래시간이 초과되었습니다. 직전 거래를 반드시 확인하세요.
    CORP_IP_NOT_ALLOWED     = "EGW00303"  # 법인고객에게 허용되지 않은 IP접근입니다.
    INVALID_SECKEY          = "EGW00304"  # 고객식별키가 유효하지 않습니다.


class OPSQCode(str, Enum):
    """REST API (OPSQ) error codes."""

    PREPROCESS_ERROR        = "OPSQ0001"  # 호출 전처리 오류 입니다.
    UNKNOWN_SERVICE_CODE    = "OPSQ0002"  # 없는 서비스 코드 입니다.
    CALL_ERROR              = "OPSQ0003"  # 호출 오류 입니다.
    POSTPROCESS_ERROR_4     = "OPSQ0004"  # 호출 후처리 오류 입니다.
    POSTPROCESS_ERROR_5     = "OPSQ0005"  # 호출 후처리 오류 입니다.
    POSTPROCESS_ERROR_6     = "OPSQ0006"  # 호출 후처리 오류 입니다.
    POSTPROCESS_HEADER      = "OPSQ0007"  # 호출 후처리(헤더설정) 오류 입니다.
    POSTPROCESS_MCI_SEND    = "OPSQ0008"  # 호출 후처리(MCI전송) 오류 입니다.
    POSTPROCESS_MCI_RECV    = "OPSQ0009"  # 호출 후처리(MCI수신) 오류 입니다.
    RESOURCE_SHORTAGE_10    = "OPSQ0010"  # 호출 결과처리(리소스 부족) 오류 입니다.
    RESOURCE_SHORTAGE_11    = "OPSQ0011"  # 호출 결과처리(리소스 부족) 오류 입니다.
    SESSION_CONNECT_ERROR   = "OPSQ1002"  # 세션 연결 오류
    INVALID_ACNO            = "OPSQ2000"  # ERROR : INPUT INVALID_CHECK_ACNO
    INVALID_MRKT_DIV        = "OPSQ2001"  # ERROR : INPUT INVALID_CHECK_MRKT_DIV_CODE
    INVALID_FIELD_LENGTH    = "OPSQ2002"  # ERROR : INPUT INVALID_CHECK_FIELD_LENGTH
    SET_MCI_SEND_DATA       = "OPSQ2003"  # ERROR : SET_MCI_SEND_DATA
    RESPONSE_ADD_ITEM       = "OPSQ3001"  # ERROR : RESPONSE_ADDITEMTOOBJECT
    GET_MCI_DATA_LEN        = "OPSQ3002"  # ERROR : GET_CALL_PARAM_MCI_SEND_DATA_LEN
    OUT_ARRAY_ALLOC_FAILED  = "OPSQ3004"  # ERROR : OUT_STRING_ARRAY ALLOC FAILED
    JSON_OUTPUT2_NOT_FOUND  = "OPSQ9995"  # JSON PARSING ERROR : output2 not found
    JSON_HEADER_NOT_FOUND   = "OPSQ9996"  # JSON PARSING ERROR : header not found
    JSON_INVALID_FORMAT     = "OPSQ9997"  # JSON PARSING ERROR : invalid json format
    JSON_SEQ_NO_NOT_FOUND   = "OPSQ9998"  # JSON PARSING ERROR : seq_no not found
    JSON_TR_ID_NOT_FOUND    = "OPSQ9999"  # JSON PARSING ERROR : tr_id not found


class OPSPCode(str, Enum):
    """WebSocket (OPSP) error codes."""

    SUBSCRIBE_SUCCESS       = "OPSP0000"  # SUBSCRIBE SUCCESS
    UNSUBSCRIBE_SUCCESS     = "OPSP0001"  # UNSUBSCRIBE SUCCESS
    ALREADY_SUBSCRIBED      = "OPSP0002"  # ALREADY IN SUBSCRIBE
    UNSUBSCRIBE_NOT_FOUND   = "OPSP0003"  # UNSUBSCRIBE ERROR (not found!)
    SUBSCRIBE_INTERNAL      = "OPSP0007"  # SUBSCRIBE INTERNAL ERROR
    MAX_SUBSCRIBE_OVER      = "OPSP0008"  # MAX SUBSCRIBE OVER
    SUBSCRIBE_MCI_FAILED    = "OPSP0009"  # SUBSCRIBE ERROR : mci send failed
    INVALID_APPKEY_WARN     = "OPSP0010"  # SUBSCRIBE WARNNING : invalid appkey
    APPROVAL_NOT_FOUND      = "OPSP0011"  # invalid approval(appkey) : NOT FOUND
    INVALID_TR_ID_8991      = "OPSP8991"  # SUBSCRIBE ERROR : invalid tr_id
    INVALID_TR_KEY_8992     = "OPSP8992"  # SUBSCRIBE ERROR : invalid tr_key
    JSON_INVALID_TR_KEY     = "OPSP8993"  # JSON PARSING ERROR : invalid tr_key
    JSON_NO_SECKEY_8994     = "OPSP8994"  # JSON PARSING ERROR : personalseckey not found
    JSON_NO_SECRET_8995     = "OPSP8995"  # JSON PARSING ERROR : appsecret not found
    APPKEY_IN_USE           = "OPSP8996"  # ALREADY IN USE appkey
    JSON_INVALID_TR_TYPE    = "OPSP8997"  # JSON PARSING ERROR : invalid tr_type
    JSON_INVALID_CUSTTYPE   = "OPSP8998"  # JSON PARSING ERROR : invalid custtype
    JSON_INVALID_FORMAT_8   = "OPSP8999"  # JSON PARSING ERROR : invalid json format
    JSON_NO_TR_ID           = "OPSP9991"  # JSON PARSING ERROR : tr_id not found
    JSON_NO_TR_KEY          = "OPSP9992"  # JSON PARSING ERROR : tr_key not found
    JSON_NO_SECKEY_9993     = "OPSP9993"  # JSON PARSING ERROR : personalseckey not found
    JSON_NO_SECRET_9994     = "OPSP9994"  # JSON PARSING ERROR : appsecret not found
    JSON_NO_HEADER          = "OPSP9995"  # JSON PARSING ERROR : header not found
    JSON_NO_BODY            = "OPSP9996"  # JSON PARSING ERROR : body not found
    JSON_NO_INPUT           = "OPSP9997"  # JSON PARSING ERROR : input not found
    JSON_NO_OUTPUT          = "OPSP9998"  # JSON PARSING ERROR : output not found
    JSON_INVALID_FORMAT_9   = "OPSP9999"  # JSON PARSING ERROR : invalid json format


ERROR_MESSAGES: dict[str, str] = {
    "EGW00001": "일시적 오류가 발생했습니다.",
    "EGW00002": "서버 에러가 발생했습니다.",
    "EGW00003": "접근이 거부되었습니다.",
    "EGW00004": "권한을 부여받지 않은 고객입니다.",
    "EGW00101": "유효하지 않은 요청입니다.",
    "EGW00102": "AppKey는 필수입니다.",
    "EGW00103": "유효하지 않은 AppKey입니다.",
    "EGW00104": "AppSecret은 필수입니다.",
    "EGW00105": "유효하지 않은 AppSecret입니다.",
    "EGW00106": "redirect_uri는 필수입니다.",
    "EGW00107": "유효하지 않은 redirect_uri입니다.",
    "EGW00108": "유효하지 않은 서비스구분(service)입니다.",
    "EGW00109": "scope는 필수입니다.",
    "EGW00110": "유효하지 않은 scope 입니다.",
    "EGW00111": "유효하지 않은 state 입니다.",
    "EGW00112": "유효하지 않은 grant 입니다.",
    "EGW00113": "응답구분(response_type)은 필수입니다.",
    "EGW00114": "지원하지 않는 응답구분(response_type)입니다.",
    "EGW00115": "권한부여 타입(grant_type)은 필수입니다.",
    "EGW00116": "지원하지 않는 권한부여 타입(grant_type)입니다.",
    "EGW00117": "지원하지 않는 토큰 타입(token_type)입니다.",
    "EGW00118": "유효하지 않은 code 입니다.",
    "EGW00119": "code를 찾을 수 없습니다.",
    "EGW00120": "기간이 만료된 code 입니다.",
    "EGW00121": "유효하지 않은 token 입니다.",
    "EGW00122": "token을 찾을 수 없습니다.",
    "EGW00123": "기간이 만료된 token 입니다.",
    "EGW00124": "유효하지 않은 session_key 입니다.",
    "EGW00125": "session_key를 찾을 수 없습니다.",
    "EGW00126": "기간이 만료된 session_key 입니다.",
    "EGW00127": "유효하지 않은 client_id 입니다.",
    "EGW00128": "client_id를 찾을 수 없습니다.",
    "EGW00201": "1일 토큰 발급 허용횟수를 초과하였습니다.",
    "EGW00202": "과도한 요청에 의해 서비스가 일시 지연됩니다.",
    "EGW00203": "신청하지 않은 서비스입니다.",
    "EGW00204": "서비스가 종료되었습니다.",
    "EGW00205": "임시 중지 서비스입니다.",
    "EGW00206": "기간이 종료된 서비스입니다.",
    "EGW00207": "사용 범위를 초과한 서비스입니다.",
    "EGW00208": "사용자를 찾을 수 없습니다.",
    "EGW00209": "접근토큰과 AppKey가 서로 다른 고객입니다.",
    "EGW00210": "잘못된 접근입니다 : API 호출 허용 범위가 아닙니다.",
    "EGW00211": "트랜잭션이 존재하지 않습니다.",
    "EGW00212": "API 호출횟수가 초과되었습니다.",
    "EGW00300": "Gateway 라우팅 오류가 발생했습니다.",
    "EGW00301": "연결 시간이 초과되었습니다. 직전 거래를 반드시 확인하세요.",
    "EGW00302": "거래시간이 초과되었습니다. 직전 거래를 반드시 확인하세요.",
    "EGW00303": "법인고객에게 허용되지 않은 IP접근입니다.",
    "EGW00304": "고객식별키가 유효하지 않습니다.",
    "OPSQ0001": "호출 전처리 오류 입니다.",
    "OPSQ0002": "없는 서비스 코드 입니다.",
    "OPSQ0003": "호출 오류 입니다.",
    "OPSQ0004": "호출 후처리 오류 입니다.",
    "OPSQ0005": "호출 후처리 오류 입니다.",
    "OPSQ0006": "호출 후처리 오류 입니다.",
    "OPSQ0007": "호출 후처리(헤더설정) 오류 입니다.",
    "OPSQ0008": "호출 후처리(MCI전송) 오류 입니다.",
    "OPSQ0009": "호출 후처리(MCI수신) 오류 입니다.",
    "OPSQ0010": "호출 결과처리(리소스 부족) 오류 입니다.",
    "OPSQ0011": "호출 결과처리(리소스 부족) 오류 입니다.",
    "OPSQ1002": "세션 연결 오류",
    "OPSQ2000": "ERROR : INPUT INVALID_CHECK_ACNO",
    "OPSQ2001": "ERROR : INPUT INVALID_CHECK_MRKT_DIV_CODE",
    "OPSQ2002": "ERROR : INPUT INVALID_CHECK_FIELD_LENGTH",
    "OPSQ2003": "ERROR : SET_MCI_SEND_DATA",
    "OPSQ3001": "ERROR : RESPONSE_ADDITEMTOOBJECT",
    "OPSQ3002": "ERROR : GET_CALL_PARAM_MCI_SEND_DATA_LEN",
    "OPSQ3004": "ERROR : OUT_STRING_ARRAY ALLOC FAILED",
    "OPSQ9995": "JSON PARSING ERROR : output2 not found",
    "OPSQ9996": "JSON PARSING ERROR : header not found",
    "OPSQ9997": "JSON PARSING ERROR : invalid json format",
    "OPSQ9998": "JSON PARSING ERROR : seq_no not found",
    "OPSQ9999": "JSON PARSING ERROR : tr_id not found",
    "OPSP0000": "SUBSCRIBE SUCCESS",
    "OPSP0001": "UNSUBSCRIBE SUCCESS",
    "OPSP0002": "ALREADY IN SUBSCRIBE",
    "OPSP0003": "UNSUBSCRIBE ERROR (not found!)",
    "OPSP0007": "SUBSCRIBE INTERNAL ERROR",
    "OPSP0008": "MAX SUBSCRIBE OVER",
    "OPSP0009": "SUBSCRIBE ERROR : mci send failed",
    "OPSP0010": "SUBSCRIBE WARNNING : invalid appkey",
    "OPSP0011": "invalid approval(appkey) : NOT FOUND",
    "OPSP8991": "SUBSCRIBE ERROR : invalid tr_id",
    "OPSP8992": "SUBSCRIBE ERROR : invalid tr_key",
    "OPSP8993": "JSON PARSING ERROR : invalid tr_key",
    "OPSP8994": "JSON PARSING ERROR : personalseckey not found",
    "OPSP8995": "JSON PARSING ERROR : appsecret not found",
    "OPSP8996": "ALREADY IN USE appkey",
    "OPSP8997": "JSON PARSING ERROR : invalid tr_type",
    "OPSP8998": "JSON PARSING ERROR : invalid custtype",
    "OPSP8999": "JSON PARSING ERROR : invalid json format",
    "OPSP9991": "JSON PARSING ERROR : tr_id not found",
    "OPSP9992": "JSON PARSING ERROR : tr_key not found",
    "OPSP9993": "JSON PARSING ERROR : personalseckey not found",
    "OPSP9994": "JSON PARSING ERROR : appsecret not found",
    "OPSP9995": "JSON PARSING ERROR : header not found",
    "OPSP9996": "JSON PARSING ERROR : body not found",
    "OPSP9997": "JSON PARSING ERROR : input not found",
    "OPSP9998": "JSON PARSING ERROR : output not found",
    "OPSP9999": "JSON PARSING ERROR : invalid json format",
}


def get_error_message(code: str) -> str:
    """Return the Korean/English message for a KIS error code."""
    return ERROR_MESSAGES.get(code, f"알 수 없는 오류 ({code})")


TOKEN_REFRESH_CODES: set[str] = {
    EGWCode.TOKEN_EXPIRED.value,       # EGW00123
    EGWCode.INVALID_TOKEN.value,       # EGW00121
    EGWCode.TOKEN_NOT_FOUND.value,     # EGW00122
    EGWCode.SESSION_KEY_EXPIRED.value, # EGW00126
}

RATE_LIMIT_CODES: set[str] = {
    EGWCode.TOKEN_ISSUE_LIMIT.value,       # EGW00201, 초당 거래건수 초과
    EGWCode.RATE_LIMITED.value,            # EGW00202
    EGWCode.API_CALL_LIMIT_EXCEEDED.value, # EGW00212
}

TIMEOUT_CODES: set[str] = {
    EGWCode.CONNECTION_TIMEOUT.value,    # EGW00301
    EGWCode.TRANSACTION_TIMEOUT.value,   # EGW00302
}

FATAL_CODES: set[str] = {
    EGWCode.ACCESS_DENIED.value,         # EGW00003
    EGWCode.UNAUTHORIZED_CUSTOMER.value, # EGW00004
    EGWCode.SERVICE_NOT_SUBSCRIBED.value,# EGW00203
    EGWCode.SERVICE_TERMINATED.value,    # EGW00204
    EGWCode.TOKEN_APPKEY_MISMATCH.value, # EGW00209
    EGWCode.IP_NOT_ALLOWED.value,        # EGW00210
    EGWCode.CORP_IP_NOT_ALLOWED.value,   # EGW00303
    EGWCode.INVALID_SECKEY.value,        # EGW00304
}

WS_SUCCESS_CODES: set[str] = {
    OPSPCode.SUBSCRIBE_SUCCESS.value,    # OPSP0000
    OPSPCode.UNSUBSCRIBE_SUCCESS.value,  # OPSP0001
    OPSPCode.ALREADY_SUBSCRIBED.value,   # OPSP0002
}


class KISAPIError(Exception):
    """Base exception for KIS API errors with structured error code."""

    def __init__(self, code: str, message: str = "", response_data: dict[str, Any] | None = None):
        self.code = code
        self.message = message or get_error_message(code)
        self.response_data = response_data or {}
        super().__init__(f"[{self.code}] {self.message}")

    @property
    def is_token_error(self) -> bool:
        return self.code in TOKEN_REFRESH_CODES

    @property
    def is_rate_limited(self) -> bool:
        return self.code in RATE_LIMIT_CODES

    @property
    def is_timeout(self) -> bool:
        return self.code in TIMEOUT_CODES

    @property
    def is_fatal(self) -> bool:
        return self.code in FATAL_CODES

    @property
    def is_retryable(self) -> bool:
        """Token errors and rate limits are retryable (with different strategies)."""
        return self.is_token_error or self.is_rate_limited


class KISTokenExpiredError(KISAPIError):
    """Token has expired: auto-refresh and retry."""

    def __init__(self, code: str = EGWCode.TOKEN_EXPIRED.value, **kwargs):
        super().__init__(code, **kwargs)


class KISRateLimitError(KISAPIError):
    """API call limit exceeded: wait and retry."""

    def __init__(self, code: str = EGWCode.API_CALL_LIMIT_EXCEEDED.value, **kwargs):
        super().__init__(code, **kwargs)


class KISTimeoutError(KISAPIError):
    """Connection or transaction timeout: verify previous order before retry."""

    def __init__(self, code: str = EGWCode.CONNECTION_TIMEOUT.value, **kwargs):
        super().__init__(code, **kwargs)


class KISFatalError(KISAPIError):
    """Fatal error: do not retry, requires manual intervention."""
    pass


def raise_kis_error(code: str, message: str = "", response_data: dict | None = None) -> None:
    """Raise the appropriate KISAPIError subclass based on error code."""
    if code in TOKEN_REFRESH_CODES:
        raise KISTokenExpiredError(code=code, message=message, response_data=response_data)
    if code in RATE_LIMIT_CODES:
        raise KISRateLimitError(code=code, message=message, response_data=response_data)
    if code in TIMEOUT_CODES:
        raise KISTimeoutError(code=code, message=message, response_data=response_data)
    if code in FATAL_CODES:
        raise KISFatalError(code=code, message=message, response_data=response_data)
    raise KISAPIError(code=code, message=message, response_data=response_data)
