import { useEffect, useState, useRef, useCallback } from 'react';
import { useStore } from '../../store';
import type { TfBreakdownEvent, TfBreakdownEventListResponse } from '../../types/tfBreakdown';

const BASE = '/api/v1';

async function fetchEvents(
  limit: number,
  source?: string,
  eventType?: string,
  ticker?: string,
): Promise<TfBreakdownEventListResponse> {
  const params = new URLSearchParams({ limit: String(limit) });
  if (source) params.set('source', source);
  if (eventType) params.set('event_type', eventType);
  if (ticker) params.set('ticker', ticker);
  const res = await fetch(`${BASE}/tf-breakdown?${params}`, {
    headers: { 'Content-Type': 'application/json' },
  });
  if (!res.ok) throw new Error(`API ${res.status}`);
  return res.json();
}

const TIMEFRAMES = ['5m', '10m', '15m', '30m', '60m'] as const;

const SOURCE_TABS = [
  { key: '', label: '전체' },
  { key: 'LIVE', label: '실시간' },
  { key: 'BACKTEST', label: '백테스트' },
] as const;

const EVENT_TABS = [
  { key: '', label: '전체' },
  { key: 'MA_BREAK_DOWN', label: 'MA이탈' },
  { key: 'MA_BOUNCE', label: 'MA반등' },
  { key: 'GOLDEN_CROSS', label: '골든크로스' },
  { key: 'DEAD_CROSS', label: '데드크로스' },
] as const;

const EVENT_COLORS: Record<string, string> = {
  MA_BREAK_DOWN: 'bg-red-500/20 text-red-400',
  MA_BOUNCE: 'bg-green-500/20 text-green-400',
  GOLDEN_CROSS: 'bg-amber-500/20 text-amber-400',
  DEAD_CROSS: 'bg-purple-500/20 text-purple-400',
};

const STATUS_COLORS: Record<string, string> = {
  BREAK: 'text-red-400',
  HOLD: 'text-green-400',
  RECOVER: 'text-blue-400',
};

const STATUS_LABELS: Record<string, string> = {
  BREAK: '이탈',
  HOLD: '지지',
  RECOVER: '회복',
};

function formatTime(iso: string | null): string {
  if (!iso) return '-';
  const d = new Date(iso);
  return d.toLocaleTimeString('ko-KR', { hour: '2-digit', minute: '2-digit', second: '2-digit' });
}

function formatPrice(v: number): string {
  return v.toLocaleString('ko-KR');
}

function formatPct(v: number | null): string {
  if (v === null || v === undefined) return '-';
  const sign = v >= 0 ? '+' : '';
  return `${sign}${v.toFixed(2)}%`;
}

export default function TfBreakdownTable() {
  const ticker = useStore(s => s.selectedStock?.ticker);
  const [events, setEvents] = useState<TfBreakdownEvent[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [source, setSource] = useState('');
  const [eventType, setEventType] = useState('');
  const [expandedId, setExpandedId] = useState<number | null>(null);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const fetchData = useCallback(async () => {
    try {
      const data = await fetchEvents(100, source || undefined, eventType || undefined, ticker || undefined);
      setEvents(data.items);
      setTotal(data.total);
    } catch {
      // ignore
    } finally {
      setLoading(false);
    }
  }, [source, eventType, ticker]);

  useEffect(() => {
    fetchData();
    pollRef.current = setInterval(fetchData, 5000);
    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
    };
  }, [fetchData]);

  const displayed = [...events].reverse();

  return (
    <div className="bg-[#1a1b23] rounded-xl border border-zinc-800 overflow-hidden">
      <div className="px-4 py-3 border-b border-zinc-800">
        <h4 className="text-xs font-medium text-zinc-500 uppercase tracking-wider">
          MTF MA 이탈/지지 분석
          {total > 0 && <span className="ml-2 text-zinc-600">({total}건)</span>}
        </h4>
      </div>

      <div className="px-4 py-2 border-b border-zinc-800/50 flex gap-1 overflow-x-auto">
        {SOURCE_TABS.map((tab) => (
          <button
            key={tab.key}
            onClick={() => setSource(tab.key)}
            className={`px-3 py-1 text-xs rounded-full transition-colors whitespace-nowrap ${
              source === tab.key
                ? 'bg-[#2563eb] text-white'
                : 'bg-zinc-800 text-zinc-500 hover:text-zinc-300'
            }`}
          >
            {tab.label}
          </button>
        ))}
        <div className="w-px bg-zinc-700 mx-1" />
        {EVENT_TABS.map((tab) => (
          <button
            key={tab.key}
            onClick={() => setEventType(tab.key)}
            className={`px-3 py-1 text-xs rounded-full transition-colors whitespace-nowrap ${
              eventType === tab.key
                ? 'bg-[#2563eb] text-white'
                : 'bg-zinc-800 text-zinc-500 hover:text-zinc-300'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      <div className="overflow-y-auto max-h-[360px] scrollbar-thin">
        {loading ? (
          <div className="flex items-center justify-center h-24 text-zinc-600 text-sm">
            로딩 중...
          </div>
        ) : displayed.length === 0 ? (
          <div className="flex items-center justify-center h-24 text-zinc-600 text-sm">
            분석 이벤트가 없습니다
          </div>
        ) : (
          <table className="w-full text-xs">
            <thead className="sticky top-0 bg-[#1a1b23]">
              <tr className="text-zinc-600 border-b border-zinc-800">
                <th className="text-left px-3 py-1.5">시간</th>
                <th className="text-left px-3 py-1.5">TF</th>
                <th className="text-left px-3 py-1.5">이벤트</th>
                <th className="text-right px-3 py-1.5">현재가</th>
                {TIMEFRAMES.map((tf) => (
                  <th key={tf} className="text-center px-2 py-1.5">{tf}</th>
                ))}
                <th className="text-center px-2 py-1.5">이탈/지지</th>
                <th className="text-left px-3 py-1.5">반등점</th>
              </tr>
            </thead>
            <tbody>
              {displayed.map((e) => {
                const isExpanded = expandedId === e.id;
                return (
                  <tr
                    key={e.id}
                    className="border-b border-zinc-800/30 hover:bg-zinc-800/20 cursor-pointer"
                    onClick={() => setExpandedId(isExpanded ? null : e.id)}
                  >
                    <td className="px-3 py-1.5 text-zinc-500 font-mono whitespace-nowrap">
                      {formatTime(e.event_at)}
                    </td>
                    <td className="px-3 py-1.5 text-zinc-300 font-mono">
                      {e.trigger_tf}
                    </td>
                    <td className="px-3 py-1.5">
                      <span className={`px-1.5 py-0.5 rounded text-[10px] font-medium ${
                        EVENT_COLORS[e.event_type] || 'bg-zinc-500/20 text-zinc-400'
                      }`}>
                        {EVENT_TABS.find((t) => t.key === e.event_type)?.label || e.event_type}
                      </span>
                    </td>
                    <td className="px-3 py-1.5 text-right text-zinc-200 font-mono whitespace-nowrap">
                      {formatPrice(e.price)}
                    </td>
                    {TIMEFRAMES.map((tf) => {
                      const s = e.tf_status_json?.[tf];
                      if (!s) return <td key={tf} className="text-center px-2 py-1.5 text-zinc-700">-</td>;
                      return (
                        <td key={tf} className={`text-center px-2 py-1.5 font-medium ${STATUS_COLORS[s.status] || 'text-zinc-500'}`}>
                          {STATUS_LABELS[s.status] || s.status}
                        </td>
                      );
                    })}
                    <td className="text-center px-2 py-1.5 font-mono">
                      <span className="text-red-400">{e.break_count}</span>
                      <span className="text-zinc-600">/</span>
                      <span className="text-green-400">{e.hold_count}</span>
                    </td>
                    <td className="px-3 py-1.5 text-cyan-400 font-mono">
                      {e.bounce_tf || '-'}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}

        {expandedId && (() => {
          const e = events.find((ev) => ev.id === expandedId);
          if (!e) return null;
          return (
            <div className="px-4 py-3 bg-zinc-900/50 border-t border-zinc-800 text-xs">
              <div className="grid grid-cols-2 gap-3 mb-2">
                <div>
                  <span className="text-zinc-600">MA5: </span>
                  <span className="text-zinc-300 font-mono">
                    {e.ma_short_val ? formatPrice(e.ma_short_val) : '-'}
                  </span>
                  <span className="text-zinc-600 ml-2">괴리율: </span>
                  <span className={`font-mono ${(e.price_vs_ma_short_pct ?? 0) < 0 ? 'text-red-400' : 'text-green-400'}`}>
                    {formatPct(e.price_vs_ma_short_pct)}
                  </span>
                </div>
                <div>
                  <span className="text-zinc-600">MA20: </span>
                  <span className="text-zinc-300 font-mono">
                    {e.ma_long_val ? formatPrice(e.ma_long_val) : '-'}
                  </span>
                  <span className="text-zinc-600 ml-2">괴리율: </span>
                  <span className={`font-mono ${(e.price_vs_ma_long_pct ?? 0) < 0 ? 'text-red-400' : 'text-green-400'}`}>
                    {formatPct(e.price_vs_ma_long_pct)}
                  </span>
                </div>
              </div>
              {e.event_subtype && (
                <div className="mb-1">
                  <span className="text-zinc-600">서브타입: </span>
                  <span className="text-zinc-400">{e.event_subtype}</span>
                </div>
              )}
              {e.memo && (
                <div className="text-zinc-500 mt-1 leading-relaxed break-all">{e.memo}</div>
              )}
            </div>
          );
        })()}
      </div>
    </div>
  );
}
