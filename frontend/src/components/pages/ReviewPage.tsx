import { useEffect, useState, useCallback, useMemo, useRef } from 'react';
import { api } from '../../api/client';
import { generateReviewMarkdownFiles, downloadMarkdownFiles } from '../../utils/reviewMarkdownGenerator';
import type { FeedbackSummary } from '../../utils/reviewMarkdownGenerator';
import { isReviewDone, setReviewDone, loadReviewDoneMap } from '../../utils/reviewStatus';
import type {
  DailyReviewResponse,
  EvalTimelineEntry,
  ReviewTrade,
  ReviewInsight,
  TfEventDetail,
  StrategyParam,
  ReviewDateEntry,
} from '../../types/review';

function formatTime(iso: string | null): string {
  if (!iso) return '-';
  const d = new Date(iso);
  return d.toLocaleTimeString('ko-KR', { hour: '2-digit', minute: '2-digit', second: '2-digit' });
}

function formatShortTime(iso: string | null): string {
  if (!iso) return '-';
  const d = new Date(iso);
  return d.toLocaleTimeString('ko-KR', { hour: '2-digit', minute: '2-digit' });
}

function formatKRW(v: number): string {
  if (v === 0) return '0원';
  return (v > 0 ? '+' : '') + v.toLocaleString('ko-KR') + '원';
}

function formatPrice(v: number): string {
  return v.toLocaleString('ko-KR');
}

const SIGNAL_STYLES: Record<string, { bg: string; text: string; label: string }> = {
  BUY: { bg: 'bg-red-500/20', text: 'text-red-400', label: '매수' },
  SELL: { bg: 'bg-blue-500/20', text: 'text-blue-400', label: '매도' },
  HOLD: { bg: 'bg-zinc-700/30', text: 'text-zinc-500', label: '대기' },
};

const INSIGHT_TYPE_LABELS: Record<string, { label: string; color: string }> = {
  MISSED_BUY: { label: '놓친매수', color: 'bg-orange-500/20 text-orange-400' },
  EARLY_EXIT: { label: '빠른익절', color: 'bg-yellow-500/20 text-yellow-400' },
  LATE_ENTRY: { label: '늦은진입', color: 'bg-blue-500/20 text-blue-400' },
  GOOD_CALL: { label: '적중', color: 'bg-green-500/20 text-green-400' },
  PARAM_TUNE: { label: '파라미터', color: 'bg-purple-500/20 text-purple-400' },
};

const VALIDATION_ICONS: Record<string, string> = {
  PENDING: '?', OBSERVING: '~', VALIDATED: 'V', INVALIDATED: 'X', REVERTED: 'R',
};

const TF_EVENT_COLORS: Record<string, string> = {
  MA_BREAK_DOWN: 'text-red-400',
  MA_BOUNCE: 'text-green-400',
  GOLDEN_CROSS: 'text-yellow-400',
  DEAD_CROSS: 'text-purple-400',
  MA_HOLD_ABOVE: 'text-green-500/60',
  MA_HOLD_BELOW: 'text-red-500/60',
};

function DataSourceBadge({ source, tfCount }: { source: string; tfCount: number }) {
  if (source === 'eval_logs') {
    return (
      <span className="px-2 py-0.5 text-[10px] rounded bg-green-500/20 text-green-400 font-medium">
        eval_logs 기반
      </span>
    );
  }
  if (source === 'tf_breakdown_events') {
    return (
      <span className="px-2 py-0.5 text-[10px] rounded bg-amber-500/20 text-amber-400 font-medium">
        TF 이벤트 복원 ({tfCount}건)
      </span>
    );
  }
  return (
    <span className="px-2 py-0.5 text-[10px] rounded bg-zinc-700/30 text-zinc-500 font-medium">
      데이터 없음
    </span>
  );
}

function NoEvalWarning({ source }: { source: string }) {
  if (source !== 'tf_breakdown_events') return null;
  return (
    <div className="bg-amber-500/10 border border-amber-500/30 rounded-xl px-4 py-3 text-xs text-amber-400 flex items-start gap-2">
      <span className="text-amber-500 font-bold text-sm flex-shrink-0">!</span>
      <div>
        <span className="font-medium">eval_logs 없음</span>, 전략 평가 기록이 이 날짜에 없어 TF 이벤트에서 가격을 복원했습니다.
        엔진 재시작 후 내일부터 eval_logs가 정상 기록됩니다.
      </div>
    </div>
  );
}

function SummaryCards({ summary, date, dataSource }: {
  summary: DailyReviewResponse['summary'];
  date: string;
  dataSource: string;
}) {
  const priceChange = summary.price_close - summary.price_open;
  const priceChangePct = summary.price_open > 0
    ? (priceChange / summary.price_open * 100).toFixed(2)
    : '0';

  return (
    <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
      <div className="bg-[#1a1b23] rounded-xl border border-zinc-800 p-4">
        <div className="text-[10px] text-zinc-600 uppercase mb-1 flex items-center gap-1.5">
          날짜 <DataSourceBadge source={dataSource} tfCount={summary.tf_event_count} />
        </div>
        <div className="text-lg font-bold text-white">{date}</div>
        <div className="text-xs text-zinc-500 mt-1">
          {formatPrice(summary.price_open)} → {formatPrice(summary.price_close)}
          <span className={`ml-1 ${priceChange >= 0 ? 'text-red-400' : 'text-blue-400'}`}>
            ({priceChange > 0 ? '+' : ''}{priceChangePct}%)
          </span>
        </div>
      </div>

      <div className="bg-[#1a1b23] rounded-xl border border-zinc-800 p-4">
        <div className="text-[10px] text-zinc-600 uppercase mb-1">가격 범위</div>
        <div className="text-sm font-mono text-zinc-300">
          <span className="text-red-400">{formatPrice(summary.price_high)}</span>
          <span className="text-zinc-600"> ~ </span>
          <span className="text-blue-400">{formatPrice(summary.price_low)}</span>
        </div>
        <div className="text-xs text-zinc-500 mt-1">
          범위 {summary.price_low > 0 ? ((summary.price_high - summary.price_low) / summary.price_low * 100).toFixed(2) : 0}%
        </div>
      </div>

      <div className="bg-[#1a1b23] rounded-xl border border-zinc-800 p-4">
        <div className="text-[10px] text-zinc-600 uppercase mb-1">거래</div>
        <div className="text-lg font-bold text-white">{summary.total_trades}건</div>
        <div className="text-xs text-zinc-500 mt-1">
          <span className="text-red-400">매수 {summary.buy_count}</span>
          <span className="text-zinc-600"> / </span>
          <span className="text-blue-400">매도 {summary.sell_count}</span>
        </div>
      </div>

      <div className="bg-[#1a1b23] rounded-xl border border-zinc-800 p-4">
        <div className="text-[10px] text-zinc-600 uppercase mb-1">손익</div>
        <div className={`text-lg font-bold ${summary.total_pnl >= 0 ? 'text-green-400' : 'text-red-400'}`}>
          {formatKRW(summary.total_pnl)}
        </div>
        <div className="text-xs text-zinc-500 mt-1">
          수수료 {formatPrice(summary.total_commission)}원 + 세금 {formatPrice(summary.total_tax)}원
        </div>
      </div>

      <div className="bg-[#1a1b23] rounded-xl border border-zinc-800 p-4">
        <div className="text-[10px] text-zinc-600 uppercase mb-1">전략 평가</div>
        <div className="text-lg font-bold text-white">
          {summary.total_evals > 0 ? `${summary.total_evals}회` : '-'}
        </div>
        <div className="text-xs text-zinc-500 mt-1 flex gap-2 flex-wrap">
          {Object.entries(summary.signal_counts).map(([sig, cnt]) => (
            <span key={sig} className={SIGNAL_STYLES[sig]?.text || 'text-zinc-500'}>
              {SIGNAL_STYLES[sig]?.label || sig} {cnt}
            </span>
          ))}
          {summary.tf_event_count > 0 && (
            <span className="text-amber-400">TF {summary.tf_event_count}</span>
          )}
        </div>
      </div>
    </div>
  );
}

function PriceTimeline({ evals, trades, tfEvents }: {
  evals: EvalTimelineEntry[];
  trades: ReviewTrade[];
  tfEvents: TfEventDetail[];
}) {
  const evalPoints: { time: string | null; price: number }[] = evals.length > 0
    ? evals.map(e => ({ time: e.time, price: e.price }))
    : tfEvents
        .filter(e => e.price > 0)
        .map(e => ({ time: e.time, price: e.price }));

  const tradePoints: { time: string | null; price: number }[] = trades
    .filter(t => t.time && t.price > 0)
    .map(t => ({ time: t.time, price: t.price }));

  const combinedPoints = [...evalPoints, ...tradePoints];

  if (combinedPoints.filter(p => p.time).length === 0) {
    return (
      <div className="bg-[#1a1b23] rounded-xl border border-zinc-800 p-6 text-center text-zinc-600 text-sm">
        가격 데이터가 없습니다. 엔진이 실행된 후 데이터가 쌓입니다.
      </div>
    );
  }

  const sorted = combinedPoints
    .filter(p => p.time)
    .sort((a, b) => new Date(a.time!).getTime() - new Date(b.time!).getTime());

  const seen = new Set<string>();
  const deduped = sorted.filter(p => {
    const key = p.time!.slice(0, 16);
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  });

  const allPrices = deduped.map(e => e.price);
  const minP = Math.min(...allPrices);
  const maxP = Math.max(...allPrices);
  const range = maxP - minP || 1;

  const W = 900;
  const H = 140;
  const pad = 36;
  const chartW = W - pad * 2;
  const chartH = H - 30;

  const times = deduped.map(p => new Date(p.time!).getTime());
  const timeMin = Math.min(...times);
  const timeMax = Math.max(...times);
  const timeRange = timeMax - timeMin || 1;

  const toX = (t: number) => pad + Math.max(0, Math.min(1, (t - timeMin) / timeRange)) * chartW;
  const toY = (price: number) => 15 + chartH - ((price - minP) / range) * chartH;

  const points = deduped.map(ev => {
    const t = new Date(ev.time!).getTime();
    return { x: toX(t), y: toY(ev.price), ...ev };
  });

  const pathD = points.map((p, i) => `${i === 0 ? 'M' : 'L'}${p.x},${p.y}`).join(' ');

  const tradeMarkers = trades.map(t => {
    if (!t.time) return null;
    const tMs = new Date(t.time).getTime();
    return { x: toX(tMs), y: toY(t.price), trade: t };
  }).filter(Boolean) as { x: number; y: number; trade: ReviewTrade }[];

  const signalMarkers = evals.length > 0
    ? evals
        .filter(ev => ev.signal !== 'HOLD' && ev.time)
        .map(ev => ({
          x: toX(new Date(ev.time!).getTime()),
          y: toY(ev.price),
          signal: ev.signal,
        }))
    : [];

  const tfMarkers = evals.length === 0
    ? tfEvents
        .filter(e => e.event_type.includes('BREAK') || e.event_type.includes('BOUNCE') || e.event_type.includes('CROSS'))
        .map(e => ({
          x: toX(new Date(e.time).getTime()),
          y: toY(e.price),
          event: e,
        }))
    : [];

  return (
    <div className="bg-[#1a1b23] rounded-xl border border-zinc-800 overflow-hidden">
      <div className="px-4 py-3 border-b border-zinc-800">
        <h4 className="text-xs font-medium text-zinc-500 uppercase tracking-wider">
          장중 가격 흐름 + 매매 타이밍
        </h4>
      </div>
      <div className="p-4 overflow-x-auto">
        <svg viewBox={`0 0 ${W} ${H}`} className="w-full" style={{ minWidth: 600, height: 160 }}>
          {[0, 0.25, 0.5, 0.75, 1].map(pct => {
            const y = 15 + chartH - pct * chartH;
            const price = minP + pct * range;
            return (
              <g key={pct}>
                <line x1={pad} y1={y} x2={W - pad} y2={y} stroke="#27272a" strokeWidth={0.5} />
                <text x={pad - 4} y={y + 3} textAnchor="end" fontSize={8} fill="#52525b">
                  {formatPrice(Math.round(price))}
                </text>
              </g>
            );
          })}

          <path d={pathD} fill="none" stroke="#3b82f6" strokeWidth={1.5} />

          {tfMarkers.map((m, i) => (
            <g key={`tf-${i}`}>
              <line x1={m.x} y1={15} x2={m.x} y2={15 + chartH} stroke="#52525b" strokeWidth={0.5} strokeDasharray="2,2" />
              <text x={m.x} y={H - 2} textAnchor="middle" fontSize={7} fill="#71717a">
                {m.event.event_type.replace('MA_', '')}
              </text>
            </g>
          ))}

          {signalMarkers.map((m, i) => (
            <circle
              key={`sig-${i}`}
              cx={m.x} cy={m.y} r={3}
              fill={m.signal === 'BUY' ? '#ef4444' : '#3b82f6'}
              opacity={0.6}
            />
          ))}

          {tradeMarkers.map((m, i) => {
            const color = m.trade.type === 'BUY' ? '#ef4444' : '#3b82f6';
            return (
              <g key={`trade-${i}`}>
                <circle cx={m.x} cy={m.y} r={6}
                  fill="none" stroke={color} strokeWidth={2} />
                <circle cx={m.x} cy={m.y} r={2} fill={color} />
                <text x={m.x} y={m.y - 10}
                  textAnchor="middle" fontSize={8}
                  fill={color} fontWeight="bold"
                >
                  {m.trade.type === 'BUY' ? '매수' : '매도'} {formatPrice(m.trade.price)}
                </text>
              </g>
            );
          })}
        </svg>
      </div>
      <div className="px-4 py-2 border-t border-zinc-800/50 flex gap-4 text-[10px] text-zinc-600">
        <span className="flex items-center gap-1">
          <span className="w-2 h-2 rounded-full bg-red-500/60" /> 매수
        </span>
        <span className="flex items-center gap-1">
          <span className="w-2 h-2 rounded-full bg-blue-500/60" /> 매도
        </span>
        <span className="flex items-center gap-1">
          <span className="w-6 h-0.5 bg-blue-500 inline-block" /> 가격
        </span>
        {tfMarkers.length > 0 && (
          <span className="flex items-center gap-1">
            <span className="w-4 h-0 border-t border-dashed border-zinc-500 inline-block" /> MA 이벤트
          </span>
        )}
      </div>
    </div>
  );
}

function EvalTimeline({ evals }: { evals: EvalTimelineEntry[] }) {
  const [showHold, setShowHold] = useState(false);
  const filtered = showHold ? evals : evals.filter(e => e.signal !== 'HOLD');

  return (
    <div className="bg-[#1a1b23] rounded-xl border border-zinc-800 overflow-hidden">
      <div className="px-4 py-3 border-b border-zinc-800 flex items-center justify-between">
        <h4 className="text-xs font-medium text-zinc-500 uppercase tracking-wider">
          전략 판단 타임라인
          <span className="ml-2 text-zinc-600">({evals.length}회)</span>
        </h4>
        <button
          onClick={() => setShowHold(!showHold)}
          className={`px-2.5 py-1 text-[10px] rounded transition-colors ${
            showHold ? 'bg-[#2563eb] text-white' : 'bg-zinc-800 text-zinc-500'
          }`}
        >
          HOLD 포함 ({showHold ? 'ON' : 'OFF'})
        </button>
      </div>
      <div className="overflow-y-auto max-h-[500px] divide-y divide-zinc-800/30">
        {filtered.length === 0 ? (
          <div className="flex items-center justify-center h-20 text-zinc-600 text-sm">
            {evals.length === 0 ? '평가 기록 없음' : 'BUY/SELL 시그널 없음 (HOLD만 발생)'}
          </div>
        ) : (
          filtered.map((ev, i) => {
            const style = SIGNAL_STYLES[ev.signal] || SIGNAL_STYLES.HOLD;
            const mtf = ev.mtf_summary;
            const isTfSource = ev.metadata?.source === 'tf_breakdown_event';
            return (
              <div key={i} className={`px-4 py-2.5 ${
                ev.signal !== 'HOLD' ? 'bg-zinc-800/20' : 'hover:bg-zinc-800/10'
              }`}>
                <div className="flex items-center gap-2 mb-1">
                  <span className="text-[10px] text-zinc-600 font-mono w-[60px] flex-shrink-0">
                    {formatTime(ev.time)}
                  </span>
                  <span className="text-[11px] text-zinc-400 font-medium">
                    {ev.strategy}
                  </span>
                  <span className={`text-[10px] font-bold px-1.5 py-0.5 rounded ${style.bg} ${style.text}`}>
                    {style.label}
                  </span>
                  {isTfSource && (
                    <span className="text-[9px] px-1 py-0.5 rounded bg-amber-500/10 text-amber-500">
                      TF
                    </span>
                  )}
                  <span className="text-[10px] text-zinc-600 ml-auto font-mono">
                    {formatPrice(ev.price)}원
                  </span>
                </div>
                {ev.reason && (
                  <div className="text-[11px] text-zinc-400 ml-[60px] mb-1 leading-relaxed">
                    {ev.reason}
                  </div>
                )}
                <div className="flex items-center gap-1.5 ml-[60px] flex-wrap text-[10px]">
                  {mtf && (
                    <>
                      {mtf.daily_above_ma20 !== null && (
                        <span className={mtf.daily_above_ma20 ? 'text-green-500' : 'text-red-400'}>
                          일봉{mtf.daily_above_ma20 ? '↑' : '↓'}MA20
                        </span>
                      )}
                      {mtf['60m_above_ma20'] !== null && (
                        <span className={mtf['60m_above_ma20'] ? 'text-green-500' : 'text-red-400'}>
                          60m{mtf['60m_above_ma20'] ? '↑' : '↓'}MA20
                        </span>
                      )}
                      {mtf['5m_above_ma5'] !== null && (
                        <span className={mtf['5m_above_ma5'] ? 'text-green-500' : 'text-red-400'}>
                          5m{mtf['5m_above_ma5'] ? '↑' : '↓'}MA5
                        </span>
                      )}
                    </>
                  )}
                  {ev.position_qty > 0 && (
                    <span className="text-zinc-500 ml-1">
                      보유 {ev.position_qty}주
                      {ev.pnl_pct !== null && (
                        <span className={ev.pnl_pct >= 0 ? 'text-green-500' : 'text-red-400'}>
                          {' '}{ev.pnl_pct > 0 ? '+' : ''}{ev.pnl_pct}%
                        </span>
                      )}
                    </span>
                  )}
                  {ev.volume_surge && (
                    <span className="text-amber-400 font-bold">거래량 폭증</span>
                  )}
                </div>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}

function TfEventTimeline({ events }: { events: TfEventDetail[] }) {
  const [collapsed, setCollapsed] = useState(true);

  if (events.length === 0) return null;

  const typeCounts: Record<string, number> = {};
  for (const e of events) {
    typeCounts[e.event_type] = (typeCounts[e.event_type] || 0) + 1;
  }

  const displayed = collapsed ? events.slice(0, 20) : events;

  return (
    <div className="bg-[#1a1b23] rounded-xl border border-zinc-800 overflow-hidden">
      <div className="px-4 py-3 border-b border-zinc-800 flex items-center justify-between">
        <h4 className="text-xs font-medium text-zinc-500 uppercase tracking-wider">
          TF MA 이벤트
          <span className="ml-2 text-zinc-600">({events.length}건)</span>
        </h4>
        <div className="flex gap-2 text-[10px]">
          {Object.entries(typeCounts).map(([type, cnt]) => (
            <span key={type} className={TF_EVENT_COLORS[type] || 'text-zinc-500'}>
              {type.replace('MA_', '')} {cnt}
            </span>
          ))}
        </div>
      </div>
      <div className="overflow-y-auto max-h-[400px] divide-y divide-zinc-800/20">
        {displayed.map((ev, i) => (
          <div key={i} className="px-4 py-1.5 flex items-center gap-2 text-[10px] hover:bg-zinc-800/10">
            <span className="text-zinc-600 font-mono w-[50px] flex-shrink-0">
              {formatShortTime(ev.time)}
            </span>
            <span className="text-zinc-500 w-[30px]">{ev.trigger_tf}</span>
            <span className={`font-medium ${TF_EVENT_COLORS[ev.event_type] || 'text-zinc-400'}`}>
              {ev.event_type.replace('MA_', '')}
            </span>
            {ev.event_subtype && (
              <span className="text-zinc-600">({ev.event_subtype})</span>
            )}
            <span className="ml-auto font-mono text-zinc-400">{formatPrice(ev.price)}</span>
            {ev.ma_short_val != null && (
              <span className="text-zinc-600 font-mono">
                MA{ev.trigger_tf === '30m' ? '20' : '5'}:{formatPrice(Math.round(ev.ma_short_val))}
              </span>
            )}
          </div>
        ))}
      </div>
      {events.length > 20 && (
        <div className="px-4 py-2 border-t border-zinc-800/50 text-center">
          <button
            onClick={() => setCollapsed(!collapsed)}
            className="text-[10px] text-zinc-500 hover:text-zinc-300 transition-colors"
          >
            {collapsed ? `+${events.length - 20}개 더 보기` : '접기'}
          </button>
        </div>
      )}
    </div>
  );
}

function StrategyParamsList({ params }: { params: StrategyParam[] }) {
  if (params.length === 0) return null;

  return (
    <div className="bg-[#1a1b23] rounded-xl border border-zinc-800 overflow-hidden">
      <div className="px-4 py-3 border-b border-zinc-800">
        <h4 className="text-xs font-medium text-zinc-500 uppercase tracking-wider">
          활성 전략 파라미터
        </h4>
      </div>
      <div className="divide-y divide-zinc-800/30">
        {params.map(s => (
          <div key={s.id} className="px-4 py-3">
            <div className="flex items-center gap-2 mb-2">
              <span className="text-xs font-medium text-zinc-300">{s.name}</span>
              <span className="text-[10px] px-1.5 py-0.5 rounded bg-zinc-700/30 text-zinc-500">
                {s.strategy_type}
              </span>
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-1.5">
              {Object.entries(s.params).map(([key, val]) => (
                <div key={key} className="text-[10px] flex gap-1">
                  <span className="text-zinc-600">{key}:</span>
                  <span className="text-zinc-400 font-mono">{String(val)}</span>
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function TradeList({ trades }: { trades: ReviewTrade[] }) {
  if (trades.length === 0) {
    return (
      <div className="bg-[#1a1b23] rounded-xl border border-zinc-800 p-6 text-center text-zinc-600 text-sm">
        당일 거래 없음
      </div>
    );
  }

  return (
    <div className="bg-[#1a1b23] rounded-xl border border-zinc-800 overflow-hidden">
      <div className="px-4 py-3 border-b border-zinc-800">
        <h4 className="text-xs font-medium text-zinc-500 uppercase tracking-wider">
          실제 거래 내역
        </h4>
      </div>
      <table className="w-full text-xs">
        <thead className="bg-[#1a1b23]">
          <tr className="text-zinc-600 border-b border-zinc-800">
            <th className="text-left px-4 py-2">시간</th>
            <th className="text-left px-4 py-2">유형</th>
            <th className="text-right px-4 py-2">가격</th>
            <th className="text-right px-4 py-2">수량</th>
            <th className="text-right px-4 py-2">수수료+세금</th>
            <th className="text-right px-4 py-2">손익</th>
          </tr>
        </thead>
        <tbody>
          {trades.map((t) => (
            <tr key={t.id} className="border-b border-zinc-800/30 hover:bg-zinc-800/20">
              <td className="px-4 py-2 text-zinc-500 font-mono">{formatShortTime(t.time)}</td>
              <td className="px-4 py-2">
                <span className={`px-1.5 py-0.5 rounded text-[10px] font-bold ${
                  t.type === 'BUY' ? 'bg-red-500/20 text-red-400' : 'bg-blue-500/20 text-blue-400'
                }`}>
                  {t.type === 'BUY' ? '매수' : '매도'}
                </span>
              </td>
              <td className="px-4 py-2 text-right text-zinc-300 font-mono">{formatPrice(t.price)}</td>
              <td className="px-4 py-2 text-right text-zinc-300 font-mono">{t.quantity}주</td>
              <td className="px-4 py-2 text-right text-zinc-500 font-mono">
                {formatPrice(Math.round(t.commission + t.tax))}
              </td>
              <td className={`px-4 py-2 text-right font-mono font-medium ${
                t.pnl > 0 ? 'text-green-400' : t.pnl < 0 ? 'text-red-400' : 'text-zinc-500'
              }`}>
                {t.type === 'SELL' ? formatKRW(t.pnl) : '-'}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function InsightList({ insights }: { insights: ReviewInsight[] }) {
  const [expandedId, setExpandedId] = useState<number | null>(null);

  if (insights.length === 0) {
    return (
      <div className="bg-[#1a1b23] rounded-xl border border-zinc-800 p-6 text-center text-zinc-600 text-sm">
        당일 인사이트 없음, 장 마감 후 자동 생성됩니다
      </div>
    );
  }

  return (
    <div className="bg-[#1a1b23] rounded-xl border border-zinc-800 overflow-hidden">
      <div className="px-4 py-3 border-b border-zinc-800">
        <h4 className="text-xs font-medium text-zinc-500 uppercase tracking-wider">
          인사이트, 놓친 것, 잘한 것, 개선점
          <span className="ml-2 text-zinc-600">({insights.length}건)</span>
        </h4>
      </div>
      <div className="divide-y divide-zinc-800/30">
        {insights.map((ins) => {
          const meta = INSIGHT_TYPE_LABELS[ins.type] || { label: ins.type, color: 'bg-zinc-500/20 text-zinc-400' };
          const isExpanded = expandedId === ins.id;
          return (
            <div
              key={ins.id}
              className="px-4 py-3 hover:bg-zinc-800/10 cursor-pointer"
              onClick={() => setExpandedId(isExpanded ? null : ins.id)}
            >
              <div className="flex items-center gap-2 mb-1">
                <span className={`px-1.5 py-0.5 rounded text-[10px] font-medium ${meta.color}`}>
                  {meta.label}
                </span>
                <span className="text-xs text-zinc-300 flex-1">{ins.title}</span>
                <span className="text-[10px] text-zinc-500">
                  신뢰 {ins.confidence}%
                </span>
                <span title={ins.validation_status}>
                  {VALIDATION_ICONS[ins.validation_status] || '?'}
                </span>
              </div>

              {isExpanded && (
                <div className="mt-2 ml-2 space-y-1.5 text-[11px]">
                  {ins.description && (
                    <p className="text-zinc-400 leading-relaxed">{ins.description}</p>
                  )}
                  {ins.hypothesis && (
                    <div>
                      <span className="text-zinc-600">가설: </span>
                      <span className="text-cyan-400">{ins.hypothesis}</span>
                    </div>
                  )}
                  {ins.expected_outcome && (
                    <div>
                      <span className="text-zinc-600">파라미터 제안: </span>
                      <span className="text-zinc-300 font-mono">
                        {ins.expected_outcome.param_name}: {ins.expected_outcome.old_value} → {ins.expected_outcome.new_value}
                      </span>
                    </div>
                  )}
                  {ins.ideal_scenario && (
                    <div>
                      <span className="text-zinc-600">이상 시나리오: </span>
                      <span className="text-zinc-300 font-mono">
                        {formatPrice(ins.ideal_scenario.entry_price)} → {formatPrice(ins.ideal_scenario.exit_price)}
                      </span>
                      <span className="text-green-400 font-mono ml-2">
                        (+{formatPrice(ins.ideal_scenario.pnl)}원)
                      </span>
                    </div>
                  )}
                  {ins.gap_amount !== null && ins.gap_amount > 0 && (
                    <div>
                      <span className="text-zinc-600">놓친 금액: </span>
                      <span className="text-amber-400 font-mono font-medium">
                        {formatKRW(ins.gap_amount)}
                      </span>
                    </div>
                  )}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

export default function ReviewPage() {
  const [data, setData] = useState<DailyReviewResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [selectedDate, setSelectedDate] = useState<string>(() => {
    const d = new Date();
    return d.toISOString().slice(0, 10);
  });
  const [availableDates, setAvailableDates] = useState<ReviewDateEntry[]>([]);
  const [reviewTicker, setReviewTicker] = useState<string | null>(null);
  const [reviewDone, setReviewDoneState] = useState(false);

  const currentDateTickers = useMemo(() => {
    const entry = availableDates.find(d => d.date === selectedDate);
    return entry?.tickers ?? [];
  }, [availableDates, selectedDate]);

  useEffect(() => {
    loadReviewDoneMap().then(() => {
      setReviewDoneState(isReviewDone(selectedDate));
    });
  }, []);

  useEffect(() => {
    setReviewDoneState(isReviewDone(selectedDate));
  }, [selectedDate]);

  const toggleReviewDone = async () => {
    if (reviewDone) {
      if (!window.confirm(`${selectedDate} 복기 완료를 취소하시겠습니까?`)) return;
    }
    const prev = reviewDone;
    const next = !prev;
    setReviewDoneState(next);
    try {
      await setReviewDone(selectedDate, next);
    } catch {
      setReviewDoneState(prev);
      alert('복기 완료 상태 저장에 실패했습니다. 백엔드 서버를 확인해주세요.');
    }
  };

  const fetchIdRef = useRef(0);
  const fetchReview = useCallback(async (dt: string) => {
    const fetchId = ++fetchIdRef.current;
    setLoading(true);
    try {
      const review = await api.getDailyReview(dt, reviewTicker ?? undefined);
      if (fetchId !== fetchIdRef.current) return;
      setData(review);
    } catch {
      if (fetchId !== fetchIdRef.current) return;
      setData(null);
    } finally {
      if (fetchId === fetchIdRef.current) setLoading(false);
    }
  }, [reviewTicker]);

  useEffect(() => {
    fetchReview(selectedDate);
  }, [selectedDate, fetchReview]);

  useEffect(() => {
    api.getReviewDates(30).then(res => {
      const filtered = res.dates.filter((d: ReviewDateEntry) => d.date >= '2026-02-23');
      setAvailableDates(filtered);
    }).catch(() => {});
  }, []);

  useEffect(() => {
    if (currentDateTickers.length === 0) {
      setReviewTicker(null);
      return;
    }
    if (reviewTicker && currentDateTickers.some(t => t.ticker === reviewTicker)) {
      return;
    }
    setReviewTicker(currentDateTickers[0].ticker);
  }, [currentDateTickers]);

  const [showPromptModal, setShowPromptModal] = useState(false);
  const [promptText, setPromptText] = useState('');

  const handleDownloadMarkdown = async () => {
    if (!data) return;
    let recentChanges: import('../../types/insight').StrategyInsight[] = [];
    let feedbackThread: { role: 'user' | 'ai'; content: string }[] = [];
    const dlTicker = reviewTicker ?? undefined;
    try {
      const res = await api.getInsights({ type: 'PARAM_TUNE', ticker: dlTicker, limit: 10 });
      recentChanges = res.items;
    } catch { /* ignore */ }
    let previousFeedbacks: FeedbackSummary[] = [];
    try {
      const fbRes = await api.getInsights({ type: 'FEEDBACK', ticker: dlTicker, limit: 200 });
      const allFeedbacks = fbRes.items;

      const todayFbs = allFeedbacks.filter(i => i.trade_date === data.date);
      for (const fb of todayFbs) {
        if (fb.description) feedbackThread.push({ role: 'user', content: fb.description });
        if (fb.ai_review) feedbackThread.push({ role: 'ai', content: fb.ai_review });
      }

      const prevFbs = allFeedbacks.filter(i => i.trade_date !== data.date);
      const byDate: Record<string, import('../../types/insight').StrategyInsight[]> = {};
      for (const fb of prevFbs) {
        if (!byDate[fb.trade_date]) byDate[fb.trade_date] = [];
        byDate[fb.trade_date].push(fb);
      }
      const sortedDates = Object.keys(byDate).sort((a, b) => b.localeCompare(a)).slice(0, 7);
      for (const d of sortedDates) {
        const entries = byDate[d];
        const thread: { role: 'user' | 'ai'; content: string }[] = [];
        let conclusion: string | null = null;
        for (const e of entries) {
          if (e.description) thread.push({ role: 'user', content: e.description });
          if (e.ai_review) thread.push({ role: 'ai', content: e.ai_review });
          if (e.conclusion) conclusion = e.conclusion;
        }
        if (thread.length > 0) {
          previousFeedbacks.push({ date: d, thread, conclusion });
        }
      }
    } catch { /* ignore */ }
    const files = generateReviewMarkdownFiles(data, { recentChanges, feedbackThread, previousFeedbacks });
    downloadMarkdownFiles(files);

    const autoQCount = files.reduce((acc, f) => {
      const matches = f.content.match(/\*\*Q\d+\./g);
      return acc + (matches ? matches.length : 0);
    }, 0);
    const analysisSec = previousFeedbacks.length > 0 ? 9 : 8;
    const prompt = autoQCount > 0
      ? `첨부된 ${data.date} 복기 파일을 분석해줘. Section ${analysisSec}.1의 ${autoQCount}개 자동 질문에 우선 답하고, ${analysisSec}.${autoQCount > 0 ? 3 : 1} 기본 분석 프레임워크도 같이 검토해줘.${previousFeedbacks.length > 0 ? ` Section 8의 이전 피드백 맥락도 참고해줘.` : ''} 각 질문에 데이터 근거를 포함해서 구체적으로 답변해줘.`
      : `첨부된 ${data.date} 복기 파일을 분석해줘. Section ${analysisSec}의 분석 프레임워크에 따라 7개 항목을 구체적으로 검토해줘.${previousFeedbacks.length > 0 ? ` Section 8의 이전 피드백 맥락도 참고해줘.` : ''}`;
    setPromptText(prompt);
    setShowPromptModal(true);
  };

  return (
    <div className="flex gap-4">
      <div className="w-40 flex-shrink-0 space-y-2">
        <h2 className="text-sm font-bold text-white px-1">복기</h2>
        <input
          type="date"
          value={selectedDate}
          onChange={(e) => setSelectedDate(e.target.value)}
          className="w-full bg-zinc-800 border border-zinc-700 rounded px-2 py-1.5 text-xs text-zinc-300 focus:outline-none focus:border-[#2563eb]"
        />
        <div className="overflow-y-auto max-h-[calc(100vh-180px)] space-y-0.5">
          {availableDates.map(d => (
            <button
              key={d.date}
              onClick={() => setSelectedDate(d.date)}
              className={`w-full text-left px-2.5 py-2 rounded-lg transition-colors flex items-center gap-1.5 ${
                selectedDate === d.date
                  ? 'bg-[#2563eb] text-white'
                  : 'text-zinc-400 hover:bg-zinc-800 hover:text-zinc-200'
              }`}
            >
              <div className="flex-1 min-w-0">
                <div className="text-xs font-medium">
                  {d.date.slice(5)}
                  {d.tickers && d.tickers.length > 0 && (
                    <span className="ml-1 text-[10px] opacity-60">{d.tickers.length}종목</span>
                  )}
                </div>
                <div className="text-[10px] opacity-70 mt-0.5">
                  {d.eval_count > 0 ? `평가 ${d.eval_count}` : ''}
                  {d.eval_count > 0 && d.tf_event_count && d.tf_event_count > 0 ? ' / ' : ''}
                  {d.tf_event_count && d.tf_event_count > 0 ? `TF ${d.tf_event_count}` : ''}
                  {!d.eval_count && !(d.tf_event_count && d.tf_event_count > 0) ? '데이터 없음' : ''}
                </div>
              </div>
              {isReviewDone(d.date) && (
                <svg className="w-4 h-4 flex-shrink-0 relative z-10" viewBox="0 0 20 20" fill="none" style={{ filter: 'drop-shadow(0 0 4px #39ff14)' }}>
                  <circle cx="10" cy="10" r="9" fill="#39ff14" opacity="0.25" stroke="#39ff14" strokeWidth="1.5" />
                  <path d="M6 10.5l2.5 2.5L14 8" stroke="#39ff14" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
              )}
            </button>
          ))}
        </div>
      </div>

      <div className="flex-1 min-w-0 space-y-4">
        <div className="flex items-center gap-2">
          <span className="text-xs text-zinc-500 flex-shrink-0">{selectedDate}</span>

          {currentDateTickers.length > 0 && (
            <div className="flex gap-1">
              {currentDateTickers.map(s => (
                <button
                  key={s.ticker}
                  onClick={() => setReviewTicker(s.ticker)}
                  className={`px-2.5 py-1 text-[11px] rounded transition-colors font-medium ${
                    reviewTicker === s.ticker
                      ? 'bg-[#2563eb] text-white'
                      : 'bg-zinc-800 text-zinc-400 hover:text-zinc-200'
                  }`}
                >
                  {s.name}
                </button>
              ))}
            </div>
          )}

          <div className="flex gap-1.5 ml-auto">
            <button
              onClick={toggleReviewDone}
              className={`px-3 py-1.5 text-xs rounded transition-colors ${
                reviewDone
                  ? 'bg-green-500/20 text-green-400 hover:bg-green-500/30'
                  : 'bg-zinc-800 text-zinc-400 hover:text-zinc-200'
              }`}
            >
              {reviewDone ? '\u2713 복기 완료' : '복기 완료'}
            </button>
            <button
              onClick={handleDownloadMarkdown}
              disabled={!data || loading}
              className="px-3 py-1.5 text-xs rounded bg-zinc-800 text-zinc-400 hover:text-zinc-200 disabled:opacity-50 transition-colors"
            >
              MD 다운로드
            </button>
          </div>
        </div>

        {loading ? (
          <div className="flex items-center justify-center h-40 text-zinc-600">
            <div className="flex items-center gap-2">
              <div className="w-4 h-4 border-2 border-zinc-600 border-t-blue-500 rounded-full animate-spin" />
              데이터 로딩 중...
            </div>
          </div>
        ) : !data ? (
          <div className="text-center text-zinc-600 py-16">
            해당 날짜의 데이터가 없습니다
          </div>
        ) : (
          <>
            <NoEvalWarning source={data.data_source} />

            <SummaryCards summary={data.summary} date={data.date} dataSource={data.data_source} />

            <PriceTimeline
              evals={data.eval_timeline}
              trades={data.trades}
              tfEvents={data.tf_events}
            />

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <div className="space-y-4">
                <EvalTimeline evals={data.eval_timeline} />
                {data.tf_events.length > 0 && (
                  <TfEventTimeline events={data.tf_events} />
                )}
              </div>
              <div className="space-y-4">
                <TradeList trades={data.trades} />
                <InsightList insights={data.insights} />
                {data.strategy_params.length > 0 && (
                  <StrategyParamsList params={data.strategy_params} />
                )}
              </div>
            </div>

          </>
        )}
      </div>

      {showPromptModal && (
        <div className="fixed inset-0 bg-black/60 flex items-center justify-center z-50" onClick={() => setShowPromptModal(false)}>
          <div className="bg-[#1a1b23] border border-zinc-700 rounded-xl p-5 max-w-lg w-full mx-4 space-y-3" onClick={e => e.stopPropagation()}>
            <h3 className="text-sm font-bold text-white">복기 문서와 함께 쓸 질문</h3>
            <div className="bg-[#0f1117] border border-zinc-800 rounded-lg p-3 max-h-[200px] overflow-y-auto">
              <pre className="text-xs text-zinc-300 whitespace-pre-wrap">{promptText.split('---\n')[1] || promptText}</pre>
            </div>
            <div className="flex gap-2 justify-end">
              <button
                onClick={() => {
                  navigator.clipboard.writeText(promptText.split('---\n')[1] || promptText);
                }}
                className="px-4 py-1.5 text-xs font-medium rounded-lg bg-[#2563eb] text-white hover:bg-[#1d4ed8] transition-colors"
              >
                복사
              </button>
              <button
                onClick={() => setShowPromptModal(false)}
                className="px-4 py-1.5 text-xs font-medium rounded-lg bg-zinc-800 text-zinc-300 hover:bg-zinc-700 transition-colors"
              >
                닫기
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
