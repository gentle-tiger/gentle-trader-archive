import { useMemo } from 'react';
import { useStore } from '../../store';

function getMarketPhase(): 'pre' | 'open' | 'closed' {
  const now = new Date();
  const h = now.getHours();
  const m = now.getMinutes();
  const t = h * 60 + m;
  if (t < 9 * 60) return 'pre';
  if (t < 15 * 60 + 30) return 'open';
  return 'closed';
}

const PHASE_TEXT: Record<string, { label: string; color: string }> = {
  pre: { label: '장 준비 중', color: 'text-amber-400' },
  open: { label: '장 운영 중', color: 'text-green-400' },
  closed: { label: '장 종료', color: 'text-zinc-500' },
};

export default function StatusBanner() {
  const { tradingStatus, strategyEvals: allEvals, currentPrice } = useStore();
  const ticker = useStore(s => s.selectedStock?.ticker);
  const strategyEvals = ticker
    ? allEvals.filter(ev => ev.ticker === ticker)
    : allEvals;

  const phase = getMarketPhase();
  const phaseInfo = PHASE_TEXT[phase];

  const summary = useMemo(() => {
    if (!tradingStatus.is_running) {
      return { text: '엔진 정지, 자동매매 비활성', style: 'text-zinc-500' };
    }

    if (phase === 'closed') {
      return { text: '장 종료, 내일 09:00 재개 대기', style: 'text-zinc-500' };
    }

    if (phase === 'pre') {
      return { text: '장 시작 대기 중, 09:00 매매 시작', style: 'text-amber-400' };
    }

    if (strategyEvals.length === 0) {
      return { text: '평가 데이터 수신 대기...', style: 'text-zinc-500' };
    }

    const withPosition = strategyEvals.find(e => e.position_qty > 0);
    const latest = strategyEvals[0];

    if (withPosition) {
      const pnl = withPosition.pnl_pct;
      const pnlStr = pnl !== null ? `${pnl > 0 ? '+' : ''}${pnl.toFixed(1)}%` : '';
      const pnlColor = pnl !== null && pnl >= 0 ? 'text-green-400' : 'text-red-400';

      if (latest.reason) {
        return {
          text: `${withPosition.strategy} | ${withPosition.position_qty}주 보유`,
          pnl: pnlStr,
          pnlColor,
          reason: latest.reason,
          style: 'text-zinc-300',
        };
      }

      return {
        text: `${withPosition.strategy} | ${withPosition.position_qty}주 보유 ${pnlStr}`,
        pnl: pnlStr,
        pnlColor,
        reason: '',
        style: 'text-zinc-300',
      };
    }

    if (latest.reason) {
      return {
        text: '포지션 없음, 매수 조건 탐색 중',
        reason: latest.reason,
        style: 'text-zinc-400',
      };
    }

    return { text: '포지션 없음, 매수 조건 탐색 중', style: 'text-zinc-400' };
  }, [tradingStatus.is_running, phase, strategyEvals]);

  const priceStr = currentPrice ? `${currentPrice.toLocaleString()}원` : '';

  return (
    <div className="bg-[#12131a] border border-zinc-800 rounded-lg px-4 py-2.5 flex items-center gap-3 min-h-[44px]">
      <div className="flex items-center gap-1.5 flex-shrink-0">
        <span className={`w-2 h-2 rounded-full ${
          phase === 'open' ? 'bg-green-500 animate-pulse' :
          phase === 'pre' ? 'bg-amber-400 animate-pulse' :
          'bg-zinc-600'
        }`} />
        <span className={`text-xs font-semibold ${phaseInfo.color}`}>
          {phaseInfo.label}
        </span>
      </div>

      <span className="text-zinc-700">|</span>

      {priceStr && (
        <>
          <span className="text-xs font-mono text-zinc-400 flex-shrink-0">
            {priceStr}
          </span>
          <span className="text-zinc-700">|</span>
        </>
      )}

      <div className="flex items-center gap-2 min-w-0 flex-1 overflow-hidden">
        <span className={`text-xs font-medium flex-shrink-0 ${(summary as any).style}`}>
          {summary.text}
        </span>

        {'pnl' in summary && summary.pnl && (
          <span className={`text-xs font-bold flex-shrink-0 ${(summary as any).pnlColor}`}>
            {summary.pnl}
          </span>
        )}

        {'reason' in summary && summary.reason && (
          <>
            <span className="text-zinc-700 flex-shrink-0">&mdash;</span>
            <span className="text-[11px] text-zinc-500 truncate">
              {summary.reason}
            </span>
          </>
        )}
      </div>

      {strategyEvals.length > 0 && (
        <span className="text-[10px] text-zinc-600 font-mono flex-shrink-0 ml-auto">
          {new Date(strategyEvals[0].timestamp).toLocaleTimeString('ko-KR', {
            hour: '2-digit',
            minute: '2-digit',
            second: '2-digit',
          })}
        </span>
      )}
    </div>
  );
}
