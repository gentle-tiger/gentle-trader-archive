# Gentle Trader

한국투자증권 API로 만든 개인용 주식 자동매매 실험 프로젝트입니다.
시세 수집, 전략 판단, 주문, 복기를 한 화면에서 다루려고 만들었습니다.

> **보관용 저장소입니다.** 2026년 2~3월에 개발했고 지금은 쓰지 않습니다.
> 실제 돈으로 쓰지 마세요. 투자 권유가 아니며, 알려진 결함이 남아 있습니다.

![메인 대시보드](docs/images/dashboard.png)

*화면의 종목명, 가격, 자산, 손익은 모두 지어낸 예시입니다.*

## 왜 만들었나

저는 원래 중장기 투자자입니다.
포트폴리오의 일부는 현금으로 두면서, 그 안에서 단타와 스윙을 가볍게 곁들이고 싶었습니다.

다만 아무 때나 같은 방식으로 사고팔고 싶지는 않았습니다.
**시장을 보는 관점이 먼저 있고, 상황에 따라 매매 방식을 바꾸는 것**이 목표였습니다.
그래서 전략을 여러 개 두고 바꿔 끼울 수 있게 만들었습니다.

## 무엇을 할 수 있나

| 화면 | 하는 일 |
|---|---|
| 종목 대시보드 | 시세, 신호, 자산, 손익, 차트, 주문 흐름을 한 번에 보기 |
| 반도체 섹터 | 섹터 종목의 차트와 이동평균선 비교 |
| 매매전략 | 종목별 자산 배분과 전략 값 조정 |
| 복기 | 하루 동안의 판단과 거래를 날짜별로 보기, 마크다운으로 받기 |
| 전략 피드백 | 전략을 바꾼 이유와 확정한 내용 기록 |
| 종목 관리 | 종목 등록, 매매 켜기와 끄기 |

## 매매 기준은 어떻게 바뀌었나

이 프로젝트에서 가장 많이 고민한 부분입니다.

### 1. 처음 계획: 크게 먹고 버틴다

전체 내용은 [초기 계획](docs/initial-plan.md)에 있습니다.

- 매수: 골든크로스 + 외국인 연속 순매수 + 장기 이평선 위
- 추가매수: -5%마다, 비중은 20% → 30% → 50%
- 매도: +10%에 절반, +15%에 나머지
- 현금 30% 유지, 손절 없음

### 2. 실제로 만든 전략 세 가지

| 전략 | 매수 | 매도 |
|---|---|---|
| **DCA Scalping** | 기준가보다 0.7% 빠진 뒤 단기 반등 | +1.5% 익절, 거래량이 터지면 보류 |
| **MTF Cascade** | 60분봉 20이평 이탈 뒤 단기 반등 | 익절, 일봉 20이평 이탈, 데드크로스 |
| **Conviction Scalper** | 60분봉 60이평 근접 + RSI 30~50 + 일봉 120이평 위 | 당일 +1.5%, 스윙 +5%, 데드크로스 때 절반 |

Conviction Scalper는 구현까지만 했고 모의투자 검증은 하지 못했습니다.

### 3. 확신에 따라 규칙을 다르게

같은 규칙을 모든 종목에 쓰지 않고 확신도를 나눴습니다.

- **S등급**: 장기 우상향을 확신하는 종목. 이평선 아래 매수와 추가매수를 허용
- **A등급**: 중립. 교과서 규칙을 따르고 추가매수는 1회
- **B등급**: 확신 부족. 소량만 하거나 매매하지 않음

### 4. 부딪힌 문제

- **382번 연속 대기**: 5일 이평선을 매수 기준으로 쓰니 갭상승한 날에는 조건이 맞을 수 없었습니다.
  기준을 「전일 종가와 당일 시가 중 낮은 값」으로 고정해 풀었습니다.
- **규칙끼리 충돌**: 「손절하지 않는다」와 「지지선이 멀면 판다」가 부딪혔습니다.
  어느 쪽을 우선할지 끝내 정하지 못했습니다.
- **맞지 않던 기준선**: 20이평은 살펴본 이평선 중 가장 약해서 대안이 필요하다고 적어 뒀습니다.

### 5. 복기할 때 지킨 규칙

- 감상이 아니라 수치로 말한다
- 원인을 모르면 단정하지 않고 가능성을 늘어놓는다
- 설정을 바꾸면 20일 이상 백테스트한 뒤 적용한다
- 바꾼 이유와 결과를 남기고, 효과가 없으면 되돌린다

## 실전에서 돌려보고 알게 된 것

### 결과

소액으로 한 달 정도 돌려 약 5~7% 수익을 냈고, 손해를 본 기억은 없습니다.
거래 기록이 남아 있지 않아 기억에 의존한 숫자입니다.

이 결과만으로 전략이 좋았다고 보지는 않습니다.
사면 오르고, 팔면 더 오르던 상승장이었습니다. 일부 전략은 손실 중에 팔지 않도록 만들기도 했습니다.

### 어려웠던 점

- **과적합**: 조건을 과거 데이터에 맞출수록 매매가 지나치게 잦아졌습니다. 이 점을 살피며 조건을 조정했습니다.
- **투자 아이디어를 규칙으로 옮기기**: 시장을 보는 관점은 숫자 조건으로 잘 바뀌지 않았습니다.

### 멈춘 이유

- 상승장에서는 짧게 사고파는 것보다 들고 있는 편이 나았습니다.
- 일이 바빠졌습니다.
- 여기에 쓸 시간에 산업과 회사를 공부해 장기 투자할 곳을 고르는 편이 저에게 더 맞았습니다.

매매 자체는 나쁘지 않았습니다. 그래도 **자동화할 수 있는 것과 내가 시간을 써야 하는 것은 다르다**는 점을 배웠습니다.

## 구조

```mermaid
flowchart LR
    KIS[한국투자증권]
    subgraph P[FastAPI 프로세스, 이벤트 루프 1개]
        WS[시세 수신<br/>websockets] --> ENG[TradingEngine<br/>10초 주기]
        ENG --> OM[OrderManager]
        API[REST 라우터]
        HUB[ConnectionManager]
        ENG --> HUB
        WS --> HUB
    end
    KIS -- H0STCNT0 체결가 --> WS
    ENG -- 캔들, 잔고 --> KIS
    OM -- 주문, 체결 조회 --> KIS
    P <-- asyncpg --> DB[(PostgreSQL)]
    HUB -- 이벤트 push --> UI[React]
    UI -- 조회, 설정 --> API
```

API 서버, 매매 엔진, 시세 수신이 **한 프로세스의 이벤트 루프 하나**를 공유합니다.
엔진과 시세 수신은 `asyncio.create_task()`로 띄운 백그라운드 태스크입니다.

혼자 쓰는 프로그램이라 메시지 큐나 별도 워커 없이 메모리의 상태를 바로 공유하는 쪽을 골랐습니다.
대신 호출 제한기, 락, 종목별 상태가 모두 프로세스 메모리에 있어 **워커를 2개 이상 띄울 수 없습니다.**

### 매매 루프

`TradingEngine._main_loop()`가 장중에 아래 순서를 반복하고, 끝나면 10초 쉽니다.

1. 5분 넘은 `PENDING`, `PARTIAL` 주문 취소 (15:25에는 전부 취소)
2. 종목을 차례로 돌며 활성 전략의 `evaluate(ctx)` 호출. 한 종목에서 난 예외는 다음 종목에 영향을 주지 않음
3. `BUY`면 쿨다운, 일일 한도, 현금 비율, 종목별 할당 한도를 차례로 검사
4. 통과하면 주문을 넣고 3초 간격으로 최대 2번 체결 조회
5. 그때까지 체결되지 않은 주문은 다음 주기에 다시 조회

거절된 신호도 `DAILY_LIMIT_EXCEEDED`, `SIGNAL_SUPPRESSED`, `CASH_RESERVE_LOW` 같은 사유 코드와 함께 저장합니다.
사지 않은 이유까지 남아야 나중에 조건이 맞았는지 복기할 수 있기 때문입니다.

## 기술 선택

| 선택 | 이유 | 대가 |
|---|---|---|
| FastAPI | 작업 대부분이 증권사, DB, 소켓 응답을 기다리는 I/O. REST와 WebSocket을 한 앱에서 처리하고 지표 계산은 pandas를 그대로 사용 | CPU 연산이 길어지면 이벤트 루프 전체가 멈춤 |
| 시세는 WebSocket, 판단은 REST 폴링 | 전략이 분봉과 일봉 기준이라 틱마다 판단할 필요가 없음. 소켓이 끊겨도 판단은 계속됨 | 급변할 때 반응이 10초 이상 늦을 수 있음 |
| PostgreSQL | 캔들 upsert(`ON CONFLICT`), 종목별 최근 N개 조회(`ROW_NUMBER`) | 로컬 실행에 Docker 필요 |
| SQLAlchemy async + asyncpg | DB 대기 중에도 시세 수신이 멈추지 않음 | 세션과 트랜잭션 범위를 직접 관리해야 함 |

## 구현하면서 다룬 문제

### 1. 증권사 호출 제한

KIS API는 초당 호출 수를 제한합니다. 모의투자 2건, 실전 20건으로 잡았습니다.

`_RateLimiter`는 모듈 전역에 하나만 두어 엔진과 화면 요청이 같은 한도를 나눠 씁니다.
마지막 호출 시각을 `asyncio.Lock` 안에서 확인하고, 최소 간격(모의 500ms, 실전 50ms)이 될 때까지 기다립니다.

```python
async with self._lock:
    elapsed = time.monotonic() - self._last_call
    if elapsed < min_interval:
        await asyncio.sleep(min_interval - elapsed)
    self._last_call = time.monotonic()
```

락을 쥔 채로 `sleep`하므로 대기 중인 요청이 한꺼번에 풀리지 않습니다.
다만 우선순위가 없어서 화면의 조회 요청이 밀려 있으면 주문도 그 뒤에서 기다립니다.

[`kis/base_client.py`](backend/app/kis/base_client.py)

### 2. 오류마다 다른 재시도

KIS 오류 코드를 예외 클래스로 나누고, 종류에 따라 다르게 처리합니다.

| 예외 | 처리 |
|---|---|
| `KISTokenExpiredError` | 토큰을 다시 얻어 1회 재시도 |
| `KISRateLimitError` | 잠시 기다린 뒤 1회 재시도 |
| `KISTimeoutError`, 네트워크 오류 | 주문일 때만 1초, 2초로 간격을 늘리며 최대 3회 시도 |
| `KISFatalError` (권한, IP, 앱키) | 재시도하지 않음 |

[`kis/error_codes.py`](backend/app/kis/error_codes.py), [`trading/order_manager.py`](backend/app/trading/order_manager.py)

### 3. 토큰 동시 발급

토큰이 없을 때 여러 코루틴이 함께 들어오면 발급 요청이 겹칩니다. 락 앞뒤에서 두 번 확인합니다.

```python
if self.is_token_valid:
    return self._token
async with self._lock:
    if self.is_token_valid:              # 기다리는 사이 다른 코루틴이 발급한 경우
        return self._token
    if await self._load_token_from_db(): # 서버를 다시 켠 경우
        return self._token
    ...                                  # 여기서만 발급
```

발급에 실패하면 5분 동안 다시 시도하지 않습니다.
락은 `KISAuth` 인스턴스마다 있습니다. 엔진과 API가 인스턴스를 따로 만들기 때문에, 인스턴스 사이에서는 DB에 저장한 토큰을 함께 쓰는 것으로 중복 발급을 줄입니다.

[`kis/rest/auth.py`](backend/app/kis/rest/auth.py)

### 4. 웹소켓 재연결과 구독 복구

연결이 새로 열리면 서버는 이전 구독을 기억하지 못합니다.
구독 목록을 클라이언트가 `_subscriptions`에 들고 있다가, 다시 연결될 때마다 전부 재등록합니다.
연결 전에 들어온 구독 요청은 `_pending_subscriptions`에 모아 두었다가 연결 직후 보냅니다.

KIS는 표준 ping 프레임과 별도로 `PINGPONG` 텍스트 메시지를 보냅니다. 받은 내용을 그대로 돌려보냅니다.

[`kis/websocket/client.py`](backend/app/kis/websocket/client.py)

### 5. 틱으로 거래량 급증 감지

`TickAccumulator`가 체결 틱을 60초 창으로 모읍니다.
현재 창의 거래량이 직전 최대 10개 창 평균의 2.5배를 넘으면 급증으로 봅니다.
이력은 `deque(maxlen=10)`에 담아 메모리 사용량이 늘지 않습니다. 같은 창에서 1분봉도 함께 만듭니다.

[`strategy/tick_accumulator.py`](backend/app/strategy/tick_accumulator.py)

### 6. 신호가 자주 뒤집히는 문제

가격이 이동평균선 근처에 있으면 위아래 판정이 계속 바뀌어 매매가 잦아집니다. 두 단계로 막습니다.

- **디바운스**: 60분봉의 20선 위아래 판정은 30분 동안 유지돼야 바꿉니다.
- **쿨다운**: 같은 전략의 매수 신호는 5분 동안 막습니다. 1분이 지났고 가격이 1% 이상 움직였으면 허용합니다.

쿨다운과 당일 매수 금액은 60초마다 DB에 저장하고, 서버를 다시 켜면 당일 값만 복원합니다.

[`trading/engine.py`](backend/app/trading/engine.py)

### 7. 진행 중인 캔들

아직 끝나지 않은 봉은 조회할 때마다 값이 바뀌고, REST와 틱 양쪽에서 같은 1분봉이 들어올 수 있습니다.
`(stock_id, timeframe, open_time)`에 유니크 제약을 두고 `INSERT ... ON CONFLICT DO UPDATE`로 덮어씁니다.

[`db/crud/candles.py`](backend/app/db/crud/candles.py)

### 8. 전략 교체

전략은 `BaseStrategy.evaluate(ctx) -> StrategyResult`만 구현합니다.
전략은 시세와 보유 상태를 받아 `BUY`, `SELL`, `HOLD`만 돌려주고, 한도 검사와 주문은 엔진이 맡습니다.
파라미터는 DB에 JSON으로 두고 전략을 만들 때 Pydantic으로 검증합니다. 그래서 다시 배포하지 않고 값을 조정할 수 있습니다.

[`strategy/base_strategy.py`](backend/app/strategy/base_strategy.py), [`strategy/strategy_registry.py`](backend/app/strategy/strategy_registry.py)

## 화면만 둘러보기

증권사 키와 DB 없이 예시 데이터로 볼 수 있습니다. Node.js 20.19 이상이 필요합니다.

터미널 1:

```bash
node demo/mock-server.mjs
```

터미널 2:

```bash
cd frontend
npm ci
npm run dev
```

브라우저에서 `http://localhost:5173`을 엽니다.
예시 서버는 읽기만 되므로 저장과 매매 버튼은 동작하지 않습니다.

## 모의투자로 실행하기

Python 3.11 이상, Poetry, Docker, 한국투자증권 모의투자 API 키가 필요합니다.

1. 설정 파일을 복사하고 `.env.mock`에 모의투자 키를 넣습니다.

   ```bash
   cp .env.shared.example .env.shared
   cp .env.mock.example .env.mock
   ```

2. DB를 켜고 테이블을 만듭니다.

   ```bash
   docker compose up -d
   cd backend
   poetry install
   poetry run alembic upgrade head
   ```

3. 서버를 켭니다.

   ```bash
   poetry run uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```

4. 다른 터미널에서 `frontend` 폴더의 `npm run dev`를 실행합니다.

DB 비밀번호를 바꾸려면 `POSTGRES_PASSWORD`, `.env.shared`, `backend/alembic.ini`를 같은 값으로 맞춥니다.

## 주의할 점

- `TRADING_MODE=REAL`이면 **실제 주문이 나갑니다.** 기본값은 `MOCK`입니다.
- `AUTO_START_TRADING=true`면 장 시간에 매매가 스스로 시작됩니다. 기본값은 `false`입니다.
- 화면과 API에 로그인이 없습니다. 외부에서 접속할 수 있게 열지 마세요.
- `.env.*` 파일에는 키와 계좌번호가 들어가므로 커밋하지 마세요.

## 알려진 결함

보관하면서 코드를 다시 읽고 찾은 문제입니다. 재현 테스트는 하지 않았고, 고치지 않은 채 원인과 방향만 남깁니다.

### 시간 초과 뒤 재시도로 중복 주문

`_submit_with_retry()`는 응답 시간 초과도 재시도합니다. 증권사가 첫 주문을 접수하고 응답만 늦었다면 주문이 두 번 들어갑니다.
`idempotency_key`는 로컬 DB에만 저장되고 증권사에는 보내지 않으므로 이를 막지 못합니다.
세 번 모두 실패하면 `CANCELLED`로 기록하기 때문에, 실제로 접수된 주문이 있어도 다시 조회하지 않습니다.

→ 시간 초과는 「실패」가 아니라 「알 수 없음」으로 두고, 당일 주문 내역을 조회해 접수 여부를 확인한 뒤 재시도해야 합니다.

### 부분 체결 수량 중복 합산

체결 조회는 누적 체결 수량을 돌려주는데, `_on_fill_confirmed()`는 이를 새로 체결된 수량으로 보고 보유 수량에 더합니다.
10주 중 3주가 체결된 뒤 나머지가 체결되면 3 + 10 = 13주로 기록됩니다. 그 사이 조회할 때마다 3주씩 더 늘어납니다.

→ `orders.filled_quantity`에 저장된 이전 값과의 차이만 반영해야 합니다.

### 주문 기록이 늦게 커밋됨

주문 행 생성, 증권사 주문, 최대 6초의 체결 확인이 한 트랜잭션입니다.
주문이 접수된 뒤 커밋 전에 프로세스가 죽으면 DB에 주문이 남지 않습니다. 서버를 다시 켤 때 하는 미체결 확인도 이 주문을 찾지 못합니다.

→ 주문을 보내기 전에 행을 먼저 커밋하고, 시작할 때 증권사 잔고와 DB를 대조해야 합니다.

### 이벤트 루프를 막는 계산

백테스트를 `asyncio.create_task()`로 띄우지만 계산 자체는 동기 코드라 같은 루프를 점유합니다. 그동안 매매 판단과 시세 수신이 멈춥니다.

→ `ProcessPoolExecutor`로 분리해야 합니다.

### 테스트 범위

테스트 49개는 지표, 신호, 필터, 포지션 계산, 백테스트를 다룹니다. 주문, 체결, 재연결처럼 위의 결함이 있는 부분에는 테스트가 없습니다.

## 기술 구성

| 구분 | 사용 기술 |
|---|---|
| 서버 | Python, FastAPI, pandas |
| DB | PostgreSQL, SQLAlchemy(asyncpg), Alembic |
| 화면 | React, TypeScript, Vite, Tailwind CSS, Lightweight Charts |
| 연동 | 한국투자증권 REST API(httpx)와 WebSocket(websockets), 텔레그램 알림 |

```
backend/    매매 엔진, 전략, 증권사 연동, API
frontend/   대시보드 화면
demo/       화면 확인용 예시 서버
docs/       초기 계획과 이미지
```
