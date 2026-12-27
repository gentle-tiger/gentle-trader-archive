import { useEffect, useState, useCallback, useRef } from 'react';
import { api } from '../../api/client';
import { useStore } from '../../store';
import type { StrategyInsight, InsightSummaryResponse } from '../../types/insight';

const TYPE_TABS = [
  { key: '', label: '전체' },
  { key: 'MISSED_BUY', label: '놓친매수' },
  { key: 'EARLY_EXIT', label: '빠른익절' },
  { key: 'LATE_ENTRY', label: '늦은진입' },
  { key: 'GOOD_CALL', label: '적중' },
  { key: 'PARAM_TUNE', label: '파라미터' },
] as const;

const STATUS_TABS = [
  { key: '', label: '전체' },
  { key: 'PENDING', label: '대기' },
  { key: 'OBSERVING', label: '관찰중' },
  { key: 'VALIDATED', label: '적중' },
  { key: 'INVALIDATED', label: '미적중' },
  { key: 'REVERTED', label: '되돌림' },
] as const;

const TYPE_COLORS: Record<string, string> = {
  MISSED_BUY: 'bg-orange-500/20 text-orange-400',
  EARLY_EXIT: 'bg-yellow-500/20 text-yellow-400',
  LATE_ENTRY: 'bg-blue-500/20 text-blue-400',
  GOOD_CALL: 'bg-green-500/20 text-green-400',
  PARAM_TUNE: 'bg-purple-500/20 text-purple-400',
};

const TYPE_LABELS: Record<string, string> = {
  MISSED_BUY: '놓친매수',
  EARLY_EXIT: '빠른익절',
  LATE_ENTRY: '늦은진입',
  GOOD_CALL: '적중',
  PARAM_TUNE: '파라미터',
};

const VALIDATION_LABELS: Record<string, string> = {
  PENDING: '대기',
  OBSERVING: '관찰중',
  VALIDATED: '적중',
  INVALIDATED: '미적중',
  REVERTED: '되돌림',
};

function formatDate(iso: string): string {
  return iso.slice(5, 10).replace('-', '/');
}

function formatKRW(v: number | null): string {
  if (v === null || v === undefined) return '-';
  return v.toLocaleString('ko-KR') + '원';
}

function formatTime(d: Date): string {
  return d.toLocaleTimeString('ko-KR', { hour: '2-digit', minute: '2-digit' });
}

function isMarketHours(): boolean {
  const now = new Date();
  const day = now.getDay();
  if (day === 0 || day === 6) return false;
  const h = now.getHours();
  const m = now.getMinutes();
  const t = h * 60 + m;
  return t >= 540 && t <= 930;
}

function isPostMarketWindow(): boolean {
  const now = new Date();
  const day = now.getDay();
  if (day === 0 || day === 6) return false;
  const h = now.getHours();
  const m = now.getMinutes();
  const t = h * 60 + m;
  return t >= 920 && t <= 940;
}

function LiveStatusBanner({ lastPoll, observingCount }: {
  lastPoll: Date | null;
  observingCount: number;
}) {
  const [, setTick] = useState(0);
  useEffect(() => {
    const id = setInterval(() => setTick(t => t + 1), 10000);
    return () => clearInterval(id);
  }, []);

  const marketOpen = isMarketHours();
  const postMarket = isPostMarketWindow();

  if (!marketOpen && !postMarket) return null;

  return (
    <div className="px-4 py-1.5 border-b border-zinc-800/50 flex items-center gap-2 text-[10px]">
      {marketOpen && (
        <>
          <span className="relative flex h-2 w-2">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-green-400 opacity-75" />
            <span className="relative inline-flex rounded-full h-2 w-2 bg-green-500" />
          </span>
          <span className="text-green-400 font-medium">장중 수집</span>
          {observingCount > 0 && (
            <span className="text-blue-400">{observingCount}건 관찰중</span>
          )}
          <span className="text-zinc-600 ml-auto">
            {lastPoll ? `${formatTime(lastPoll)} 갱신` : ''}
            &middot; 장 종료 후 자동 생성
          </span>
        </>
      )}
      {postMarket && !marketOpen && (
        <>
          <span className="relative flex h-2 w-2">
            <span className="animate-pulse absolute inline-flex h-full w-full rounded-full bg-amber-400 opacity-75" />
            <span className="relative inline-flex rounded-full h-2 w-2 bg-amber-500" />
          </span>
          <span className="text-amber-400 font-medium">인사이트 자동 생성 대기...</span>
          <span className="text-zinc-600 ml-auto">약 15:30 이후 실행</span>
        </>
      )}
    </div>
  );
}

export default function InsightJournal() {
  const ticker = useStore(s => s.selectedStock?.ticker);
  const [insights, setInsights] = useState<StrategyInsight[]>([]);
  const [total, setTotal] = useState(0);
  const [summary, setSummary] = useState<InsightSummaryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [typeFilter, setTypeFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [expandedId, setExpandedId] = useState<number | null>(null);
  const [generating, setGenerating] = useState(false);
  const [lastPoll, setLastPoll] = useState<Date | null>(null);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const fetchData = useCallback(async () => {
    try {
      const [listData, summaryData] = await Promise.all([
        api.getInsights({
          type: typeFilter || undefined,
          exclude_type: 'FEEDBACK',
          ticker: ticker || undefined,
          status: statusFilter || undefined,
          limit: 50,
        }),
        api.getInsightSummary(),
      ]);
      setInsights(listData.items);
      setTotal(listData.total);
      setSummary(summaryData);
      setLastPoll(new Date());
    } catch {
      // ignore
    } finally {
      setLoading(false);
    }
  }, [typeFilter, statusFilter, ticker]);

  useEffect(() => {
    fetchData();
    pollRef.current = setInterval(fetchData, 30000);
    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
    };
  }, [fetchData]);

  const handleGenerate = async () => {
    setGenerating(true);
    try {
      await api.triggerInsightGeneration();
      setTimeout(fetchData, 3000);
    } catch {
      // ignore
    } finally {
      setGenerating(false);
    }
  };

  const handleValidate = async () => {
    try {
      await api.triggerInsightValidation();
      setTimeout(fetchData, 3000);
    } catch {
      // ignore
    }
  };

  const observingCount = summary?.observing ?? 0;

  return (
    <div className="bg-[#1a1b23] rounded-xl border border-zinc-800 overflow-hidden h-full flex flex-col">
      <div className="px-4 py-3 border-b border-zinc-800 flex items-center justify-between">
        <h4 className="text-xs font-medium text-zinc-500 uppercase tracking-wider flex items-center gap-2">
          Strategy Insight Journal
          {total > 0 && <span className="text-zinc-600">({total}건)</span>}
        </h4>
        <div className="flex gap-1.5">
          <button
            onClick={handleGenerate}
            disabled={generating}
            className="px-2.5 py-1 text-[10px] rounded bg-[#2563eb]/20 text-[#2563eb] hover:bg-[#2563eb]/30 disabled:opacity-50 transition-colors"
          >
            {generating ? '생성중...' : '인사이트 생성'}
          </button>
          <button
            onClick={handleValidate}
            className="px-2.5 py-1 text-[10px] rounded bg-green-500/20 text-green-400 hover:bg-green-500/30 transition-colors"
          >
            검증 실행
          </button>
        </div>
      </div>

      <LiveStatusBanner lastPoll={lastPoll} observingCount={observingCount} />

      {summary && summary.total > 0 && (
        <div className="px-4 py-2 border-b border-zinc-800/50 flex gap-4 text-[11px]">
          <span className="text-zinc-500">
            적중률: <span className="text-green-400 font-medium">{summary.hit_rate}%</span>
          </span>
          <span className="text-zinc-500">
            평균 갭: <span className="text-amber-400 font-medium">{formatKRW(summary.avg_gap)}</span>
          </span>
          <span className="text-zinc-500">
            검증완료: <span className="text-zinc-300 font-medium">
              {summary.validated + summary.invalidated + summary.reverted}/{summary.total - summary.pending - summary.observing}
            </span>
          </span>
        </div>
      )}

      <div className="px-4 py-2 border-b border-zinc-800/50 flex gap-1 overflow-x-auto">
        {TYPE_TABS.map((tab) => (
          <button
            key={tab.key}
            onClick={() => setTypeFilter(tab.key)}
            className={`px-3 py-1 text-xs rounded-full transition-colors whitespace-nowrap ${
              typeFilter === tab.key
                ? 'bg-[#2563eb] text-white'
                : 'bg-zinc-800 text-zinc-500 hover:text-zinc-300'
            }`}
          >
            {tab.label}
          </button>
        ))}
        <div className="w-px bg-zinc-700 mx-1" />
        {STATUS_TABS.map((tab) => (
          <button
            key={tab.key}
            onClick={() => setStatusFilter(tab.key)}
            className={`px-3 py-1 text-xs rounded-full transition-colors whitespace-nowrap ${
              statusFilter === tab.key
                ? 'bg-[#2563eb] text-white'
                : 'bg-zinc-800 text-zinc-500 hover:text-zinc-300'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      <div className="overflow-y-auto scrollbar-thin flex-1 min-h-0">
        {loading ? (
          <div className="flex items-center justify-center h-24 text-zinc-600 text-sm">
            로딩 중...
          </div>
        ) : insights.length === 0 ? (
          <div className="flex items-center justify-center h-24 text-zinc-600 text-sm">
            인사이트가 없습니다
          </div>
        ) : (
          <table className="w-full text-xs">
            <thead className="sticky top-0 bg-[#1a1b23]">
              <tr className="text-zinc-600 border-b border-zinc-800">
                <th className="text-left px-3 py-1.5">날짜</th>
                <th className="text-left px-3 py-1.5">유형</th>
                <th className="text-left px-3 py-1.5">제목</th>
                <th className="text-right px-3 py-1.5">갭</th>
                <th className="text-center px-3 py-1.5">신뢰도</th>
                <th className="text-center px-3 py-1.5">검증</th>
              </tr>
            </thead>
            <tbody>
              {insights.map((ins) => {
                const isExpanded = expandedId === ins.id;
                return (
                  <tr
                    key={ins.id}
                    className={`border-b border-zinc-800/30 hover:bg-zinc-800/20 cursor-pointer ${
                      isExpanded ? 'bg-zinc-800/10' : ''
                    }`}
                    onClick={() => setExpandedId(isExpanded ? null : ins.id)}
                  >
                    <td className="px-3 py-1.5 text-zinc-500 font-mono whitespace-nowrap">
                      {formatDate(ins.trade_date)}
                    </td>
                    <td className="px-3 py-1.5">
                      <span className={`px-1.5 py-0.5 rounded text-[10px] font-medium ${
                        TYPE_COLORS[ins.insight_type] || 'bg-zinc-500/20 text-zinc-400'
                      }`}>
                        {TYPE_LABELS[ins.insight_type] || ins.insight_type}
                      </span>
                    </td>
                    <td className="px-3 py-1.5 text-zinc-300 max-w-[300px] truncate">
                      {ins.title}
                    </td>
                    <td className="px-3 py-1.5 text-right text-amber-400 font-mono whitespace-nowrap">
                      {ins.gap_amount ? `${ins.gap_amount > 0 ? '+' : ''}${ins.gap_amount.toLocaleString('ko-KR')}` : '-'}
                    </td>
                    <td className="px-3 py-1.5 text-center">
                      <span className={`font-mono ${
                        ins.confidence >= 70 ? 'text-green-400' :
                        ins.confidence >= 40 ? 'text-amber-400' : 'text-zinc-500'
                      }`}>
                        {ins.confidence}%
                      </span>
                    </td>
                    <td className="px-3 py-1.5 text-center whitespace-nowrap">
                      <span className="text-zinc-500">
                        {VALIDATION_LABELS[ins.validation_status]}
                      </span>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}

        {expandedId && (() => {
          const ins = insights.find((i) => i.id === expandedId);
          if (!ins) return null;
          return (
            <div className="px-4 py-3 bg-zinc-900/50 border-t border-zinc-800 text-xs space-y-2">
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
                <div className="flex gap-4">
                  <span className="text-zinc-600">파라미터: </span>
                  <span className="text-zinc-300 font-mono">
                    {ins.expected_outcome.param_name}: {ins.expected_outcome.old_value} → {ins.expected_outcome.new_value}
                  </span>
                  <span className="text-amber-400 font-mono">
                    (예상 차이: {formatKRW(ins.expected_outcome.expected_pnl_diff)})
                  </span>
                </div>
              )}
              {ins.ideal_scenario && (
                <div className="flex gap-4">
                  <span className="text-zinc-600">이상 시나리오: </span>
                  <span className="text-zinc-300 font-mono">
                    {ins.ideal_scenario.entry_price?.toLocaleString('ko-KR')} → {ins.ideal_scenario.exit_price?.toLocaleString('ko-KR')}
                  </span>
                  <span className="text-green-400 font-mono">
                    (이익: {formatKRW(ins.ideal_scenario.pnl)})
                  </span>
                </div>
              )}
              {ins.validation_result && (
                <div>
                  <span className="text-zinc-600">검증 결과: </span>
                  <span className="text-zinc-400">
                    {(ins.validation_result as { reason?: string }).reason || JSON.stringify(ins.validation_result)}
                  </span>
                </div>
              )}
              {ins.day_summary && (
                <div className="flex gap-3 text-zinc-500">
                  <span>시가 {ins.day_summary.open.toLocaleString('ko-KR')}</span>
                  <span>고가 {ins.day_summary.high.toLocaleString('ko-KR')}</span>
                  <span>저가 {ins.day_summary.low.toLocaleString('ko-KR')}</span>
                  <span>종가 {ins.day_summary.close.toLocaleString('ko-KR')}</span>
                  <span>범위 {ins.day_summary.range_pct}%</span>
                </div>
              )}
            </div>
          );
        })()}
      </div>
    </div>
  );
}
