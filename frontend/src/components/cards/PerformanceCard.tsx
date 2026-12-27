import { api } from '../../api/client';
import { usePoll } from '../../hooks/usePoll';
import { useStore } from '../../store';

type DailyPnl = {
  daily: {
    date: string;
    trades: number;
    pnl: number;
    commission: number;
    tax: number;
    volume: number;
  }[];
  cumulative_pnl: number;
  cumulative_commission: number;
  cumulative_tax: number;
  net_profit: number;
};

function formatKRW(n: number): string {
  const abs = Math.abs(n);
  if (abs >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}백만`;
  if (abs >= 10_000) return `${(n / 10_000).toFixed(1)}만`;
  return n.toLocaleString();
}

function PnlValue({ value, size = 'sm' }: { value: number; size?: 'sm' | 'lg' }) {
  const color = value > 0 ? 'text-green-400' : value < 0 ? 'text-red-400' : 'text-zinc-500';
  const sign = value > 0 ? '+' : '';
  const textSize = size === 'lg' ? 'text-base font-bold' : 'text-sm font-medium';
  return (
    <span className={`${color} ${textSize}`}>
      {sign}{formatKRW(value)}원
    </span>
  );
}

export default function PerformanceCard() {
  const ticker = useStore(s => s.selectedStock?.ticker);
  const { data, loading } = usePoll<DailyPnl>(
    () => api.getDailyPnl(30, ticker),
    30_000,
    [ticker],
  );

  if (loading || !data) {
    return (
      <div className="bg-[#1a1b23] rounded-xl border border-zinc-800 p-4 h-full">
        <h4 className="text-[10px] font-medium text-zinc-500 uppercase tracking-wider mb-2">Performance</h4>
        <div className="text-sm text-zinc-600">로딩 중...</div>
      </div>
    );
  }

  const { daily, cumulative_pnl, cumulative_commission, cumulative_tax, net_profit } = data;
  const todayRow = daily.length > 0 ? daily[0] : null;
  const todayPnl = todayRow?.pnl ?? 0;

  const maxPnl = Math.max(...daily.map((d) => Math.abs(d.pnl)), 1);

  return (
    <div className="bg-[#1a1b23] rounded-xl border border-zinc-800 p-4 h-full flex flex-col overflow-hidden">
      <h4 className="text-[10px] font-medium text-zinc-500 uppercase tracking-wider mb-3">Performance</h4>

      <div className="grid grid-cols-2 gap-3 mb-3">
        <div>
          <div className="text-[10px] text-zinc-600 mb-0.5">오늘</div>
          <PnlValue value={todayPnl} size="lg" />
        </div>
        <div>
          <div className="text-[10px] text-zinc-600 mb-0.5">누적</div>
          <PnlValue value={cumulative_pnl} size="lg" />
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3 mb-3 text-[11px]">
        <div className="flex justify-between">
          <span className="text-zinc-600">수수료+세금</span>
          <span className="text-zinc-400">{formatKRW(cumulative_commission + cumulative_tax)}원</span>
        </div>
        <div className="flex justify-between">
          <span className="text-zinc-600">순수익</span>
          <PnlValue value={net_profit} />
        </div>
      </div>

      {daily.length > 0 && (
        <div className="border-t border-zinc-800 pt-2 mt-auto flex-1 min-h-0 overflow-y-auto">
          <div className="text-[10px] text-zinc-600 uppercase mb-1.5">일별 손익</div>
          <div className="space-y-0.5">
            {daily.slice(0, 14).map((d) => {
              const pct = (Math.abs(d.pnl) / maxPnl) * 100;
              const isPositive = d.pnl >= 0;
              return (
                <div key={d.date} className="flex items-center gap-1.5 text-[10px]">
                  <span className="text-zinc-600 w-[52px] flex-shrink-0 font-mono">
                    {d.date.slice(5)}
                  </span>
                  <div className="flex-1 flex items-center h-3">
                    <div className="w-1/2 flex justify-end">
                      {!isPositive && (
                        <div
                          className="h-2.5 rounded-l bg-red-500/60"
                          style={{ width: `${pct}%` }}
                        />
                      )}
                    </div>
                    <div className="w-px h-3 bg-zinc-700 flex-shrink-0" />
                    <div className="w-1/2">
                      {isPositive && d.pnl > 0 && (
                        <div
                          className="h-2.5 rounded-r bg-green-500/60"
                          style={{ width: `${pct}%` }}
                        />
                      )}
                    </div>
                  </div>
                  <span className={`w-[56px] text-right flex-shrink-0 font-mono ${
                    d.pnl > 0 ? 'text-green-400' : d.pnl < 0 ? 'text-red-400' : 'text-zinc-600'
                  }`}>
                    {d.pnl > 0 ? '+' : ''}{formatKRW(d.pnl)}
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
