import type {
  DailyReviewResponse,
  EvalTimelineEntry,
} from '../types/review';
import type { StrategyInsight } from '../types/insight';

const STRATEGY_RULES_TEXT = `═══ 공통 전략 프레임워크 ═══
어떤 종목에도 적용 가능. 수치는 종목별 재보정 필요.

[확신도 등급 시스템]
S등급: 장기 우상향 확신. 교과서 반전 규칙 허용 (예: MA20 아래 매수, MACD DC = 매수 준비). 물타기 자금 한도 내 무제한.
A등급: 중립. 교과서 규칙 적용, 물타기 1회 제한.
B등급: 확신 부족. 소량 매매 or 매매 금지.

[매수 환경 판단]
ATR 변동성 필터: 저변동 양수율 84.2% vs 고변동 43.8% ※ 출처 불명, 검증 필요
BB폭 < 8% (저변동 환경) → conviction_scalper.py bb_width_min
갭 필터: +2% 이상 금지, -0.5~-1% 유리 → conviction_scalper.py gap_up_limit_pct
셀링 클라이맥스: 거래량 2.5배+ 음봉 → 다음날 양봉 확인 후 진입

[방어 로직]
캔들 마감 기준 실행: 즉시 실행 금지
MTF 크로스체크: 5분 ↔ 60분 불일치 시 매도 보류
VKOSPI 급등 시 매매 중지
Anti-Manipulation: 스푸핑·불트랩·베어트랩 감지 ※ 구현 불가: 틱 데이터 필요

[물타기 구조]
2단계: -7% → 1차, -15% → 2차 → conviction_scalper.py add_buy_level_1/2_pct
A등급: 1회 제한 / S등급: 자금 한도 내 무제한
※ 충돌: "S등급 무제한 물타기" vs "20일선 아래 물타기 금지": 등급이 규칙보다 상위 우선순위임을 명시 필요

[로그 기반 파라미터 학습]
strategy_insights PARAM_TUNE 타입으로 파라미터 변경 근거 기록·추적

═══ SK하이닉스 (000660) ═══

[핵심 전제]
"하이닉스의 압도적 상승 편향이 교과서적 기술적 분석을 무력화한다"
※ 이 전제가 깨지면 아래 규칙 전부 무효

[S등급 전용, 교과서 반전 규칙]
MA20 아래 매수 허용: 양수율 57% > MA20 위 51.3%
주봉 MACD DC = 매수 준비: DC 후 12주 +9.64%
이격도 15%+ = 최강 매수: 양수율 68.2%
RSI 70+ / BB상단 매도 폐기: 24H 추가 상승 67%
아래꼬리 = 경계: MA20 근처 양수율 32.3%
라운드넘버 지지 폐기: 10만원 단위 37.8%

--- 기간별 세분화 ---

[분봉 매매, 장중 스캘핑/초단타]

시간대 규칙:
09:30~10:30: 1차 집중 구간 (개장 초반 변동성)
13:30~14:30: 2차 집중 구간
14:30~15:00: 매수 유리 구간 → conviction_scalper.py 시간대 체크

진입 조건:
60m MA60 ±0.3% 터치 + RSI 30~50 → conviction_scalper.py ma60_touch_pct, rsi_*
120MA 위 (장기 추세 확인)
BB폭 < 8% (저변동 환경)

익절:
목표: +1.5% (데이트레이드 기준) → conviction_scalper.py day_take_profit_pct

방어:
갭 +2% 이상 → 당일 매매 금지
거래량 폭증 홀드 (모멘텀 유지)

[단타, 당일 매매]

진입:
MA5 이하 + 5분봉 반등 확인 → dca_scalping.py MA5 조건 + intraday recovery
갭하락 -0.5~-1% → 장중 매수 유리

익절:
+2.5% → dca_scalping.py take_profit_pct

특수:
거래량 폭증 시 익절 지연 → dca_scalping.py hold_on_surge

[단기 스윙, 1~5일]

진입:
60m MA20 이탈 + 일봉 MA5 > MA20 → mtf_cascade.py 60m_dip trigger
5분봉 반등 확인 후 매수
※ MA20 MTF 기준선 부적합: 가장 약한 이평선, 대안 검토 필요

익절:
+3% → mtf_cascade.py take_profit_pct

손절:
일봉 MA20 이탈 → 전량 매도 (STANDBY 전환) → mtf_cascade.py standby_exit
데드크로스 (MA5 < MA20) → 전량 매도 → mtf_cascade.py dead_cross

모드 시스템:
AGGRESSIVE: 일봉+주봉 MA20 위 → 공격적
DEFENSIVE: 일봉만 MA20 위 → 소량
STANDBY: 일봉 MA20 아래 → 매수 금지

[중기, 1~4주]
주봉 MACD DC = 매수 준비: DC 후 12주 +9.64%
이격도 15%+ = 최강 매수 조건
물타기 -7% / -15% 적용

[장기, ~6개월, S등급 전용]
손절 없음 원칙: 장기 우상향 확신 전제
※ 충돌: "손실매도 금지" vs 레이어4 "다음 지지까지 거리 멀면 매도": 우선순위 명시 필요
물타기 자금 별도 확보
RSI 70+ / BB상단 매도 트리거 폐기
데드크로스 50% 이상 → 일부 매도 (전량 아님) → conviction_scalper.py swing_take_profit_pct, dead_cross_sell_pct`;

function fmtPrice(v: number): string {
  return v.toLocaleString('ko-KR');
}

function fmtTime(iso: string | null): string {
  if (!iso) return '-';
  const d = new Date(iso);
  return d.toLocaleTimeString('ko-KR', { hour: '2-digit', minute: '2-digit', second: '2-digit' });
}

function fmtKRW(v: number): string {
  if (v === 0) return '0원';
  return (v > 0 ? '+' : '') + v.toLocaleString('ko-KR') + '원';
}

function mtfStr(mtf: EvalTimelineEntry['mtf_summary']): string {
  if (!mtf) return '-';
  const parts: string[] = [];
  if (mtf.daily_above_ma20 !== null) parts.push(`일봉${mtf.daily_above_ma20 ? '↑' : '↓'}MA20`);
  if (mtf['60m_above_ma20'] !== null) parts.push(`60m${mtf['60m_above_ma20'] ? '↑' : '↓'}MA20`);
  if (mtf['5m_above_ma5'] !== null) parts.push(`5m${mtf['5m_above_ma5'] ? '↑' : '↓'}MA5`);
  return parts.length > 0 ? parts.join(' ') : '-';
}

function mtfKey(mtf: EvalTimelineEntry['mtf_summary']): string {
  if (!mtf) return '';
  return `${mtf.daily_above_ma20}|${mtf['60m_above_ma20']}|${mtf['5m_above_ma5']}`;
}

function extractHoldTransitions(evals: EvalTimelineEntry[]): EvalTimelineEntry[] {
  const holds = evals.filter(e => e.signal === 'HOLD');
  if (holds.length === 0) return [];

  const result: EvalTimelineEntry[] = [];
  let prevMtfKey = '';
  let prevPrice = 0;
  let prevTime = 0;

  for (const ev of holds) {
    const curMtfKey = mtfKey(ev.mtf_summary);
    const curTime = ev.time ? new Date(ev.time).getTime() : 0;
    let include = false;

    if (curMtfKey !== prevMtfKey && prevMtfKey !== '') {
      include = true;
    }

    if (prevPrice > 0 && Math.abs(ev.price - prevPrice) / prevPrice >= 0.005) {
      include = true;
    }

    if (ev.volume_surge === true) {
      include = true;
    }

    if (prevTime > 0 && curTime - prevTime >= 30 * 60 * 1000) {
      include = true;
    }

    if (prevMtfKey === '' && prevPrice === 0) {
      include = true;
    }

    if (include) {
      result.push(ev);
      prevTime = curTime;
    }

    prevMtfKey = curMtfKey;
    prevPrice = ev.price;
  }

  return result;
}

const VALIDATION_LABELS: Record<string, string> = {
  PENDING: '대기',
  OBSERVING: '관찰중',
  VALIDATED: '적중',
  INVALIDATED: '미적중',
  REVERTED: '되돌림',
};

export interface FeedbackSummary {
  date: string;
  thread: { role: 'user' | 'ai'; content: string }[];
  conclusion: string | null;
}

export interface MarkdownGenerateOptions {
  recentChanges?: StrategyInsight[];
  feedbackThread?: { role: 'user' | 'ai'; content: string }[];
  previousFeedbacks?: FeedbackSummary[];
}

interface AutoQuestion {
  category: string;
  question: string;
  context: string;
}

function generateAutoQuestions(
  data: DailyReviewResponse,
  options?: MarkdownGenerateOptions,
): AutoQuestion[] {
  const { summary, eval_timeline, trades, tf_events } = data;
  const questions: AutoQuestion[] = [];

  const evalsByStrategy: Record<string, EvalTimelineEntry[]> = {};
  for (const ev of eval_timeline) {
    if (!evalsByStrategy[ev.strategy]) evalsByStrategy[ev.strategy] = [];
    evalsByStrategy[ev.strategy].push(ev);
  }

  for (const [strat, evals] of Object.entries(evalsByStrategy)) {
    const nonHold = evals.filter(e => e.signal !== 'HOLD');
    const holdPct = evals.length > 0 ? ((evals.length - nonHold.length) / evals.length * 100) : 0;
    if (holdPct >= 95 && evals.length > 50) {
      const reasons: Record<string, number> = {};
      for (const e of evals.filter(e => e.signal === 'HOLD' && e.reason)) {
        const key = e.reason!.slice(0, 40);
        reasons[key] = (reasons[key] || 0) + 1;
      }
      const topReason = Object.entries(reasons).sort((a, b) => b[1] - a[1])[0];
      const reasonStr = topReason ? `주요 사유: "${topReason[0]}" (${topReason[1]}건)` : '';

      questions.push({
        category: '전략 비활성',
        question: `${strat}이 ${evals.length}건 평가 중 ${nonHold.length}건만 BUY/SELL을 발생시켰다 (HOLD ${holdPct.toFixed(0)}%). 이 전략의 진입 조건이 현재 시장 상황에 맞지 않는 것인지, 아니면 파라미터 조정으로 해결 가능한지 분석해주세요.`,
        context: reasonStr,
      });
    }
  }

  for (const [strat, evals] of Object.entries(evalsByStrategy)) {
    const buys = evals.filter(e => e.signal === 'BUY');
    if (buys.length >= 20) {
      const executed = trades.filter(t => t.type === 'BUY');
      const unexecuted = buys.length - executed.length;
      if (unexecuted > 10) {
        const firstPrice = fmtPrice(buys[0].price);
        const lastPrice = fmtPrice(buys[buys.length - 1].price);
        questions.push({
          category: '시그널 폭주',
          question: `${strat}에서 BUY 시그널 ${buys.length}건이 발생했으나 실제 체결은 ${executed.length}건뿐이다. ${unexecuted}건이 미체결된 원인은 무엇이며, 시그널 쿨다운이나 실패 시 억제 로직이 필요한가?`,
          context: `가격 범위: ${firstPrice} ~ ${lastPrice}`,
        });
      }
    }
  }

  if (summary.price_high > 0 && summary.price_low > 0) {
    const rangePct = (summary.price_high - summary.price_low) / summary.price_low * 100;
    const theoreticalMax = summary.price_high - summary.price_low;
    const actualPnl = summary.total_pnl;
    if (rangePct >= 3 && theoreticalMax > 0) {
      const captureRate = Math.min(100, Math.max(0, actualPnl / theoreticalMax * 100));
      if (captureRate < 60) {
        questions.push({
          category: '수익 효율',
          question: `당일 레인지 ${rangePct.toFixed(1)}% (${fmtPrice(summary.price_low)}~${fmtPrice(summary.price_high)})에서 이론적 최대 수익의 ${captureRate.toFixed(0)}%만 실현했다. 수익 포착률을 높이려면 TP/진입 타이밍/재진입 전략 중 어디를 개선해야 하는가?`,
          context: `실현 손익: ${fmtKRW(actualPnl)}, 이론적 최대(1주): ${fmtKRW(theoreticalMax)}`,
        });
      }
    }
  }

  const sells = trades.filter(t => t.type === 'SELL');
  const buys = trades.filter(t => t.type === 'BUY');
  for (const sell of sells) {
    if (!sell.time) continue;
    const sellTime = new Date(sell.time).getTime();
    const nextBuy = buys.find(b => b.time && new Date(b.time).getTime() > sellTime);
    if (nextBuy && nextBuy.time) {
      const gap = (new Date(nextBuy.time).getTime() - sellTime) / 1000;
      if (gap < 60) {
        const priceDiff = nextBuy.price - sell.price;
        if (priceDiff > 0) {
          questions.push({
            category: '재진입 타이밍',
            question: `${fmtTime(sell.time)} 매도(${fmtPrice(sell.price)}) 후 ${gap.toFixed(0)}초 만에 ${fmtPrice(nextBuy.price)}에 재매수했다. 매도가보다 ${fmtKRW(priceDiff)} 높은 가격이다. 매도 직후 즉시 재진입하는 것이 적절한지, 쿨다운을 두고 저점을 기다리는 것이 나은지 분석해주세요.`,
            context: `가격 차이: ${fmtKRW(priceDiff)} (${(priceDiff/sell.price*100).toFixed(2)}%)`,
          });
        }
      }
    }
    if (!nextBuy) {
      const afterSellBuySignals = eval_timeline.filter(e =>
        e.signal === 'BUY' && e.time && new Date(e.time).getTime() > sellTime
      );
      if (afterSellBuySignals.length >= 5) {
        questions.push({
          category: '재진입 실패',
          question: `${fmtTime(sell.time)} 매도 이후 BUY 시그널이 ${afterSellBuySignals.length}건 발생했으나 재진입이 실행되지 않았다. 매도 후 재진입이 차단된 원인(일일 매수 한도, 자금 부족, 리스크 체크 등)을 확인하고, 같은 상황이 반복되지 않으려면 어떤 설정을 변경해야 하는가?`,
          context: `미체결 BUY 시그널: ${afterSellBuySignals.length}건, 가격 ${fmtPrice(afterSellBuySignals[0].price)}~${fmtPrice(afterSellBuySignals[afterSellBuySignals.length-1].price)}`,
        });
      }
    }
  }

  for (const sell of sells) {
    if (!sell.time || sell.pnl <= 0) continue;
    const sellTime = new Date(sell.time).getTime();
    const afterSellHolds = eval_timeline.filter(e =>
      e.time && new Date(e.time).getTime() > sellTime && e.signal === 'HOLD'
    );
    if (afterSellHolds.length > 0) {
      const maxPriceAfter = Math.max(...afterSellHolds.map(e => e.price));
      const additionalPct = (maxPriceAfter - sell.price) / sell.price * 100;
      if (additionalPct >= 1.5) {
        questions.push({
          category: 'TP 최적화',
          question: `${fmtTime(sell.time)} 익절(${fmtPrice(sell.price)}) 후 가격이 ${fmtPrice(maxPriceAfter)}까지 상승했다(+${additionalPct.toFixed(1)}% 추가 상승). 현재 TP 설정이 보수적인 것인지, 아니면 트레일링 스탑이나 부분 익절로 전환해야 하는지 분석해주세요.`,
          context: `놓친 추가 수익(1주): ~${fmtKRW(Math.round(maxPriceAfter - sell.price))}`,
        });
      }
    }
  }

  if (tf_events.length > 0) {
    const gcEvents = tf_events.filter(e => e.event_type.includes('CROSS') && e.event_subtype === 'GOLDEN');
    const dcEvents = tf_events.filter(e => e.event_type.includes('CROSS') && e.event_subtype === 'DEAD');

    for (let i = 0; i < gcEvents.length; i++) {
      const gcTime = new Date(gcEvents[i].time).getTime();
      const cluster = gcEvents.filter(e => Math.abs(new Date(e.time).getTime() - gcTime) < 5 * 60 * 1000);
      if (cluster.length >= 3) {
        const tfs = [...new Set(cluster.map(e => e.trigger_tf))].join(', ');
        questions.push({
          category: 'TF 동시 이벤트',
          question: `${fmtTime(gcEvents[i].time)} 부근에서 ${cluster.length}개 타임프레임(${tfs})이 동시에 GC를 발생시켰다. 이 강한 상승 시그널에 전략이 적절히 반응했는가? 전 TF 동시 GC 시 TP 상향이나 포지션 확대를 적용해야 하는가?`,
          context: `가격: ${fmtPrice(gcEvents[i].price)}`,
        });
        break;
      }
    }

    const crossEvents = tf_events.filter(e => e.event_type.includes('CROSS'));
    if (crossEvents.length > 30) {
      questions.push({
        category: 'TF 노이즈',
        question: `TF MA 크로스 이벤트가 ${crossEvents.length}건으로 과다하다. 이격도 필터나 쿨다운이 충분히 작동하고 있는가? 노이즈와 유의미한 시그널을 더 잘 구분할 방법은?`,
        context: `GC ${gcEvents.length}건 / DC ${dcEvents.length}건`,
      });
    }
  }

  const recentChanges = options?.recentChanges || [];
  const todayDate = data.date;
  for (const change of recentChanges) {
    if (change.validate_after && change.trade_date < todayDate && change.validation_status === 'PENDING') {
      const paramStr = change.expected_outcome
        ? `${change.expected_outcome.param_name}: ${change.expected_outcome.old_value} → ${change.expected_outcome.new_value}`
        : change.title;
      questions.push({
        category: '변경 검증',
        question: `[${change.trade_date}] "${change.title}" 변경 후 오늘 결과에서 효과가 확인되는가? 데이터 기반으로 검증하고, VALIDATED/INVALIDATED 판정을 내려주세요.`,
        context: `파라미터: ${paramStr}`,
      });
    }
  }

  if (trades.length === 0 && eval_timeline.length > 50) {
    questions.push({
      category: '무거래',
      question: `평가 ${eval_timeline.length}회가 실행됐으나 단 한 건의 체결도 없었다. 모든 전략의 진입 조건이 동시에 충족되지 않은 것인지, 구조적 문제(자금 부족, 한도 초과 등)로 매매가 차단된 것인지 분석해주세요.`,
      context: `시그널 분포: ${Object.entries(summary.signal_counts).map(([k,v]) => `${k} ${v}`).join(', ')}`,
    });
  }

  const stratNames = Object.keys(evalsByStrategy);
  if (stratNames.length >= 2) {
    for (let i = 0; i < stratNames.length; i++) {
      for (let j = i + 1; j < stratNames.length; j++) {
        const aBuys = evalsByStrategy[stratNames[i]].filter(e => e.signal === 'BUY');
        const bHolds = evalsByStrategy[stratNames[j]].filter(e => e.signal === 'HOLD');
        if (aBuys.length > 0 && bHolds.length > aBuys.length * 10) {
          questions.push({
            category: '전략 간 비효율',
            question: `${stratNames[i]}은 BUY ${aBuys.length}건을 발생시킨 반면, ${stratNames[j]}은 종일 HOLD만 반복했다. 두 전략의 역할 분담이 의도대로 작동하고 있는가? ${stratNames[j]}의 진입 조건을 ${stratNames[i]}과 보완적으로 조정해야 하는가?`,
            context: `${stratNames[i]} BUY: ${aBuys.length}건 / ${stratNames[j]} HOLD: ${bHolds.length}건`,
          });
          break;
        }
      }
    }
  }

  return questions;
}

export function generateReviewMarkdown(data: DailyReviewResponse, options?: MarkdownGenerateOptions): string {
  const { date, mode, data_source, summary, eval_timeline, trades, insights, tf_events, strategy_params } = data;
  const now = new Date().toLocaleString('ko-KR');
  const lines: string[] = [];

  lines.push(`# Gentle Trader 일일 복기 ${date}`);
  lines.push('');
  lines.push(`> Mode: ${mode} | Data Source: ${data_source} | Generated: ${now}`);
  lines.push('');
  lines.push('---');
  lines.push('');

  lines.push('## 1. 현재 매매 규칙');
  lines.push('');

  lines.push('### 1.1 활성 전략 DB 파라미터');
  lines.push('');
  if (strategy_params.length === 0) {
    lines.push('(활성 전략 없음)');
  } else {
    lines.push('| 전략 | 타입 | 상태 | 파라미터 |');
    lines.push('|------|------|------|----------|');
    for (const s of strategy_params) {
      const paramStr = Object.entries(s.params)
        .map(([k, v]) => `${k}=${JSON.stringify(v)}`)
        .join(', ');
      lines.push(`| ${s.name} | ${s.strategy_type} | ${s.status} | ${paramStr} |`);
    }
  }
  lines.push('');

  lines.push('### 1.2 전략 규칙 레퍼런스');
  lines.push('');
  lines.push('```');
  lines.push(STRATEGY_RULES_TEXT);
  lines.push('```');
  lines.push('');
  lines.push('---');
  lines.push('');

  lines.push('## 2. 당일 요약');
  lines.push('');
  const priceChange = summary.price_close - summary.price_open;
  const priceChangePct = summary.price_open > 0
    ? (priceChange / summary.price_open * 100).toFixed(2)
    : '0';
  const rangePct = summary.price_low > 0
    ? ((summary.price_high - summary.price_low) / summary.price_low * 100).toFixed(2)
    : '0';

  lines.push(`- **날짜**: ${date}`);
  lines.push(`- **가격**: ${fmtPrice(summary.price_open)} → ${fmtPrice(summary.price_close)} (${priceChange >= 0 ? '+' : ''}${priceChangePct}%)`);
  lines.push(`- **레인지**: 고 ${fmtPrice(summary.price_high)} / 저 ${fmtPrice(summary.price_low)} (${rangePct}%)`);
  lines.push(`- **거래**: 매수 ${summary.buy_count}건 / 매도 ${summary.sell_count}건 (총 ${summary.total_trades}건)`);
  lines.push(`- **손익**: ${fmtKRW(summary.total_pnl)} (수수료 ${fmtPrice(summary.total_commission)}원 + 세금 ${fmtPrice(summary.total_tax)}원)`);
  lines.push(`- **순이익**: ${fmtKRW(summary.net_profit)}`);
  lines.push('');
  lines.push('---');
  lines.push('');

  lines.push('## 3. 전략 평가 요약');
  lines.push('');
  const signalDist = Object.entries(summary.signal_counts)
    .map(([sig, cnt]) => `${sig} ${cnt}`)
    .join(' / ');
  lines.push(`- 총 평가 ${summary.total_evals}회`);
  lines.push(`- 시그널 분포: ${signalDist || '-'}`);

  if (eval_timeline.length > 0) {
    const times = eval_timeline.filter(e => e.time).map(e => e.time!);
    if (times.length > 0) {
      lines.push(`- 평가 시간 범위: ${fmtTime(times[0])} ~ ${fmtTime(times[times.length - 1])}`);
    }
  }
  lines.push('');

  const nonHold = eval_timeline.filter(e => e.signal !== 'HOLD');
  lines.push('### 3.1 BUY/SELL 시그널 (전체 상세)');
  lines.push('');
  if (nonHold.length === 0) {
    lines.push('(BUY/SELL 시그널 없음)');
  } else {
    lines.push('| 시간 | 전략 | 시그널 | 가격 | MTF | 보유 | 수익률 | 사유 |');
    lines.push('|------|------|--------|------|-----|------|--------|------|');
    for (const ev of nonHold) {
      const label = ev.signal === 'BUY' ? '매수' : '매도';
      const posStr = ev.position_qty > 0 ? `${ev.position_qty}주` : '-';
      const pnlStr = ev.pnl_pct !== null ? `${ev.pnl_pct > 0 ? '+' : ''}${ev.pnl_pct}%` : '-';
      const reason = ev.reason ? ev.reason.replace(/\|/g, '/') : '-';
      lines.push(`| ${fmtTime(ev.time)} | ${ev.strategy} | ${label} | ${fmtPrice(ev.price)} | ${mtfStr(ev.mtf_summary)} | ${posStr} | ${pnlStr} | ${reason} |`);
    }
  }
  lines.push('');

  const holdTransitions = extractHoldTransitions(eval_timeline);
  lines.push('### 3.2 주요 상태 변화 (HOLD 중 MTF 전환, 가격 급변, 볼륨 서지)');
  lines.push('');
  if (holdTransitions.length === 0) {
    lines.push('(HOLD 상태 변화 없음)');
  } else {
    lines.push(`> ${eval_timeline.filter(e => e.signal === 'HOLD').length}건 HOLD → ${holdTransitions.length}건 요약`);
    lines.push('');
    lines.push('| 시간 | 전략 | 가격 | MTF | 보유 | 수익률 | 거래량폭증 | 사유 |');
    lines.push('|------|------|------|-----|------|--------|-----------|------|');
    for (const ev of holdTransitions) {
      const posStr = ev.position_qty > 0 ? `${ev.position_qty}주` : '-';
      const pnlStr = ev.pnl_pct !== null ? `${ev.pnl_pct > 0 ? '+' : ''}${ev.pnl_pct}%` : '-';
      const surgeStr = ev.volume_surge ? 'Y' : '-';
      const reason = ev.reason ? ev.reason.replace(/\|/g, '/').slice(0, 80) : '-';
      lines.push(`| ${fmtTime(ev.time)} | ${ev.strategy} | ${fmtPrice(ev.price)} | ${mtfStr(ev.mtf_summary)} | ${posStr} | ${pnlStr} | ${surgeStr} | ${reason} |`);
    }
  }
  lines.push('');
  lines.push('---');
  lines.push('');

  lines.push('## 4. 체결 내역');
  lines.push('');
  if (trades.length === 0) {
    lines.push('(당일 체결 없음)');
  } else {
    lines.push('| 시간 | 유형 | 가격 | 수량 | 수수료+세금 | 손익 |');
    lines.push('|------|------|------|------|-------------|------|');
    for (const t of trades) {
      const typeStr = t.type === 'BUY' ? '매수' : '매도';
      const costStr = fmtPrice(Math.round(t.commission + t.tax));
      const pnlStr = t.type === 'SELL' ? fmtKRW(t.pnl) : '-';
      lines.push(`| ${fmtTime(t.time)} | ${typeStr} | ${fmtPrice(t.price)} | ${t.quantity}주 | ${costStr}원 | ${pnlStr} |`);
    }
  }
  lines.push('');
  lines.push('---');
  lines.push('');

  lines.push('## 5. 인사이트 저널');
  lines.push('');
  if (insights.length === 0) {
    lines.push('(당일 인사이트 없음)');
  } else {
    for (const ins of insights) {
      lines.push(`### ${ins.type}: ${ins.title}`);
      lines.push(`- **신뢰도**: ${ins.confidence}% | **검증**: ${ins.validation_status}`);
      if (ins.description) lines.push(`- **설명**: ${ins.description}`);
      if (ins.hypothesis) lines.push(`- **가설**: ${ins.hypothesis}`);
      if (ins.ideal_scenario) {
        lines.push(`- **이상적 시나리오**: ${fmtPrice(ins.ideal_scenario.entry_price)} → ${fmtPrice(ins.ideal_scenario.exit_price)} (${fmtKRW(ins.ideal_scenario.pnl)})`);
      }
      if (ins.expected_outcome) {
        lines.push(`- **파라미터 제안**: ${ins.expected_outcome.param_name}: ${ins.expected_outcome.old_value} → ${ins.expected_outcome.new_value}`);
      }
      if (ins.gap_amount !== null && ins.gap_amount > 0) {
        lines.push(`- **Gap**: ${fmtKRW(ins.gap_amount)}`);
      }
      lines.push('');
    }
  }
  lines.push('---');
  lines.push('');

  lines.push('## 6. TF MA 이벤트 요약');
  lines.push('');
  if (tf_events.length === 0) {
    lines.push('(TF 이벤트 없음)');
  } else {
    const typeCounts: Record<string, number> = {};
    for (const e of tf_events) {
      typeCounts[e.event_type] = (typeCounts[e.event_type] || 0) + 1;
    }
    const countStr = Object.entries(typeCounts)
      .map(([t, c]) => `${t} ${c}건`)
      .join(' / ');
    lines.push(`총 ${tf_events.length}건: ${countStr}`);
    lines.push('');

    const significant = tf_events.filter(e =>
      e.event_type.includes('BREAK') ||
      e.event_type.includes('BOUNCE') ||
      e.event_type.includes('CROSS')
    );

    if (significant.length > 0) {
      lines.push('| 시간 | TF | 이벤트 | 서브타입 | 가격 | MA값 |');
      lines.push('|------|-----|--------|----------|------|------|');
      for (const e of significant) {
        const maStr = e.ma_short_val != null ? fmtPrice(Math.round(e.ma_short_val)) : '-';
        lines.push(`| ${fmtTime(e.time)} | ${e.trigger_tf} | ${e.event_type} | ${e.event_subtype || '-'} | ${fmtPrice(e.price)} | ${maStr} |`);
      }
    } else {
      lines.push('(BREAK/BOUNCE/CROSS 이벤트 없음, HOLD_ABOVE/HOLD_BELOW만 발생)');
    }
  }
  lines.push('');
  lines.push('---');
  lines.push('');

  const recentChanges = options?.recentChanges || [];
  lines.push('## 7. 최근 전략 변경 이력');
  lines.push('');
  if (recentChanges.length === 0) {
    lines.push('(최근 전략 변경 없음)');
  } else {
    lines.push(`> 최근 ${recentChanges.length}건의 전략 변경`);
    lines.push('');
    lines.push('| 날짜 | 제목 | 파라미터 변경 | 상태 |');
    lines.push('|------|------|---------------|------|');
    for (const c of recentChanges) {
      const paramStr = c.expected_outcome
        ? `${c.expected_outcome.param_name}: ${c.expected_outcome.old_value} → ${c.expected_outcome.new_value}`
        : '-';
      const status = VALIDATION_LABELS[c.validation_status] || c.validation_status;
      lines.push(`| ${c.trade_date} | ${c.title} | ${paramStr} | ${status} |`);
    }
    lines.push('');
    for (const c of recentChanges) {
      const status = VALIDATION_LABELS[c.validation_status] || c.validation_status;
      lines.push(`### [${c.trade_date}] ${c.title} (${status})`);
      if (c.description) lines.push(`- **변경 내용**: ${c.description}`);
      if (c.hypothesis) lines.push(`- **변경 근거**: ${c.hypothesis}`);
      if (c.expected_outcome) {
        lines.push(`- **파라미터**: ${c.expected_outcome.param_name}: ${c.expected_outcome.old_value} → ${c.expected_outcome.new_value}`);
        if (c.expected_outcome.expected_pnl_diff) {
          lines.push(`- **예상 손익 변화**: ${fmtKRW(c.expected_outcome.expected_pnl_diff)}`);
        }
      }
      lines.push('');
    }
  }
  lines.push('---');
  lines.push('');

  const previousFeedbacks = options?.previousFeedbacks || [];
  if (previousFeedbacks.length > 0) {
    lines.push('## 8. 이전 피드백 요약 (최근 7일)');
    lines.push('');
    lines.push(`> ${previousFeedbacks.length}일간의 전략 피드백 논의 이력`);
    lines.push('');
    for (const fb of previousFeedbacks) {
      lines.push(`### ${fb.date}`);
      lines.push('');
      if (fb.conclusion) {
        lines.push(`**확정 사항:** ${fb.conclusion}`);
        lines.push('');
      }
      for (const msg of fb.thread) {
        const label = msg.role === 'user' ? '피드백' : '검토';
        lines.push(`**[${label}]**`);
        lines.push(msg.content);
        lines.push('');
      }
      lines.push('');
    }
    lines.push('---');
    lines.push('');
  }

  const autoQuestions = generateAutoQuestions(data, options);
  const sectionNum = previousFeedbacks.length > 0 ? 9 : 8;

  lines.push(`## ${sectionNum}. 분석 요청`);
  lines.push('');

  if (autoQuestions.length > 0) {
    lines.push(`### ${sectionNum}.1 오늘 데이터 기반 핵심 질문`);
    lines.push('');
    lines.push(`> 당일 데이터 패턴에서 자동 도출된 ${autoQuestions.length}개 질문. 우선순위 순.`);
    lines.push('');
    for (let i = 0; i < autoQuestions.length; i++) {
      lines.push(`**Q${i + 1}. [${autoQuestions[i].category}]** ${autoQuestions[i].question}`);
      if (autoQuestions[i].context) {
        lines.push(`- _${autoQuestions[i].context}_`);
      }
      lines.push('');
    }
  }

  const feedbackThread = options?.feedbackThread;
  if (feedbackThread && feedbackThread.length > 0) {
    lines.push(`### ${sectionNum}.2 전략 피드백 논의 내용`);
    lines.push('');
    lines.push('> 당일 전략 피드백 페이지에서의 의견 교류 내용');
    lines.push('');
    for (const msg of feedbackThread) {
      const label = msg.role === 'user' ? '피드백' : '검토';
      lines.push(`**[${label}]**`);
      lines.push(msg.content);
      lines.push('');
    }
    lines.push('---');
    lines.push('');
  }

  const fwSubNum = (autoQuestions.length > 0 ? 3 : 1);
  lines.push(`### ${sectionNum}.${fwSubNum} 기본 분석 프레임워크`);
  lines.push('');
  lines.push('**피드백 원칙**: 객관적(수치 기반) / 구체적(시간·가격·지표 명시) / 구조적 원인 분석 / 실행 가능한 제안(파일명, 파라미터, 수치)');
  lines.push('');
  lines.push('위 질문에 답한 뒤, 추가로 다음도 검토해주세요:');
  lines.push('');
  lines.push('1. BUY/SELL 타이밍 적절성');
  lines.push('2. HOLD 패턴에서의 진입 기회 누락');
  lines.push('3. TF MA 이벤트와 전략 반응의 상관관계');
  lines.push('4. 현재 규칙과 시장 움직임 간 모순');
  lines.push('5. 구체적 파라미터 변경 제안 (근거 포함)');
  lines.push('6. 이전 전략 변경의 효과 검증');
  lines.push('7. 전략 간 충돌/비효율');
  lines.push('');

  return lines.join('\n');
}

export function downloadMarkdown(content: string, filename: string): void {
  const blob = new Blob([content], { type: 'text/markdown;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

export function generateReviewMarkdownFiles(
  data: DailyReviewResponse,
  options?: MarkdownGenerateOptions,
): { filename: string; content: string }[] {
  const full = generateReviewMarkdown(data, options);
  const SPLIT_THRESHOLD = 12000;

  const base = `gentle-trader-review-${data.date}`;

  if (full.length <= SPLIT_THRESHOLD) {
    return [{ filename: `${base}.md`, content: full }];
  }

  const parts = full.split(/(?=^## \d+\.)/m);
  const header = parts[0];
  const group1: string[] = [header];
  const group2: string[] = [];
  const group3: string[] = [];

  for (let i = 1; i < parts.length; i++) {
    const match = parts[i].match(/^## (\d+)\./);
    if (!match) { group1.push(parts[i]); continue; }
    const num = parseInt(match[1]);
    if (num <= 2) group1.push(parts[i]);
    else if (num <= 6) group2.push(parts[i]);
    else group3.push(parts[i]);
  }

  const headerLine = `# Gentle Trader 일일 복기 ${data.date}\n\n> Mode: ${data.mode} | Data Source: ${data.data_source}\n\n---\n\n`;
  const files: { filename: string; content: string }[] = [];

  if (group1.join('').trim()) {
    files.push({ filename: `${base}-1-규칙-요약.md`, content: group1.join('') });
  }
  if (group2.length > 0) {
    files.push({ filename: `${base}-2-평가-거래.md`, content: headerLine + group2.join('') });
  }
  if (group3.length > 0) {
    files.push({ filename: `${base}-3-피드백-분석.md`, content: headerLine + group3.join('') });
  }

  return files.length > 0 ? files : [{ filename: `${base}.md`, content: full }];
}

export function downloadMarkdownFiles(files: { filename: string; content: string }[]): void {
  files.forEach((file, i) => {
    setTimeout(() => {
      downloadMarkdown(file.content, file.filename);
    }, i * 300);
  });
}
