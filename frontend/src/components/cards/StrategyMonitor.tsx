import { useStore } from '../../store';

const SIGNAL_STYLES: Record<string, { bg: string; text: string; label: string }> = {
  BUY: { bg: 'bg-red-500/20', text: 'text-red-400', label: 'BUY' },
  SELL: { bg: 'bg-blue-500/20', text: 'text-blue-400', label: 'SELL' },
  HOLD: { bg: 'bg-zinc-700/20', text: 'text-zinc-500', label: 'HOLD' },
};

function Indicator({ label, value }: { label: string; value: boolean | null }) {
  if (value === null || value === undefined) return null;
  return (
    <span className={`inline-flex items-center gap-0.5 text-[9px] px-1 py-0.5 rounded ${
      value ? 'bg-green-500/10 text-green-500' : 'bg-red-500/10 text-red-400'
    }`}>
      <span className={`w-1 h-1 rounded-full ${value ? 'bg-green-500' : 'bg-red-500'}`} />
      {label}
    </span>
  );
}

function formatTime(iso: string): string {
  const d = new Date(iso);
  return d.toLocaleTimeString('ko-KR', { hour: '2-digit', minute: '2-digit', second: '2-digit' });
}

export default function StrategyMonitor() {
  const { strategyEvals: allEvals, tradingStatus } = useStore();
  const ticker = useStore(s => s.selectedStock?.ticker);
  const strategyEvals = ticker
    ? allEvals.filter(ev => ev.ticker === ticker)
    : allEvals;

  return (
    <div className="bg-[#1a1b23] rounded-xl border border-zinc-800 overflow-hidden h-full flex flex-col">
      <div className="px-3 py-2 border-b border-zinc-800 flex items-center justify-between flex-shrink-0">
        <h4 className="text-[10px] font-medium text-zinc-500 uppercase tracking-wider">
          실시간 모니터
        </h4>
        <div className="flex items-center gap-2">
          {tradingStatus.is_running ? (
            <span className="flex items-center gap-1 text-[9px] text-green-500">
              <span className="w-1.5 h-1.5 rounded-full bg-green-500 animate-pulse" />
              실행중
            </span>
          ) : (
            <span className="flex items-center gap-1 text-[9px] text-zinc-600">
              <span className="w-1.5 h-1.5 rounded-full bg-zinc-600" />
              중지
            </span>
          )}
          <span className="text-[9px] text-zinc-700">
            {strategyEvals.length}건
          </span>
        </div>
      </div>

      {strategyEvals.length === 0 ? (
        <div className="flex items-center justify-center flex-1 text-zinc-600 text-xs px-3">
          {tradingStatus.is_running
            ? '장 시간(09:00~15:30) 대기 중...'
            : '엔진을 시작하면 평가 로그가 표시됩니다'}
        </div>
      ) : (
        <div className="overflow-y-auto flex-1 divide-y divide-zinc-800/50">
          {strategyEvals.map((ev, i) => {
            const style = SIGNAL_STYLES[ev.signal] || SIGNAL_STYLES.HOLD;
            const mtf = ev.mtf_summary;
            return (
              <div key={i} className={`px-3 py-1.5 ${
                ev.signal !== 'HOLD' ? 'bg-zinc-800/20' : 'hover:bg-zinc-800/10'
              }`}>
                <div className="flex items-center gap-1.5 mb-0.5">
                  <span className="text-[9px] text-zinc-600 font-mono flex-shrink-0">
                    {formatTime(ev.timestamp)}
                  </span>
                  <span className="text-[10px] text-zinc-400 font-medium truncate">
                    {ev.strategy}
                  </span>
                  <span className={`text-[9px] font-bold px-1 py-0.5 rounded flex-shrink-0 ${style.bg} ${style.text}`}>
                    {style.label}
                  </span>
                  <span className="text-[9px] text-zinc-600 ml-auto font-mono flex-shrink-0">
                    {ev.price.toLocaleString()}
                  </span>
                </div>

                {ev.reason && (
                  <div className="text-[10px] text-zinc-500 truncate mb-0.5 leading-tight">
                    {ev.reason}
                  </div>
                )}

                <div className="flex items-center gap-1 flex-wrap">
                  <Indicator label="D>20" value={mtf.daily_above_ma20} />
                  <Indicator label="W>20" value={mtf.weekly_above_ma20} />
                  <Indicator label="60m>20" value={mtf['60m_above_ma20']} />
                  <Indicator label="5m>5" value={mtf['5m_above_ma5']} />
                  <Indicator label="1m>5" value={mtf['1m_above_ma5']} />

                  {ev.position_qty > 0 && (
                    <span className="text-[9px] text-zinc-500 ml-0.5">
                      {ev.position_qty}주
                      {ev.pnl_pct !== null && (
                        <span className={ev.pnl_pct >= 0 ? 'text-green-500' : 'text-red-400'}>
                          {' '}{ev.pnl_pct > 0 ? '+' : ''}{ev.pnl_pct}%
                        </span>
                      )}
                    </span>
                  )}

                  {ev.volume_surge && (
                    <span className="text-[9px] text-amber-400 font-bold">VOL!</span>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
