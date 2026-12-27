import DonutChart from '../charts/DonutChart';
import { api } from '../../api/client';
import { useStore } from '../../store';
import { usePoll } from '../../hooks/usePoll';
import { useMarketInterval } from '../../hooks/useMarketInterval';
import type { Balance } from '../../types';

type DailyPnl = {
  daily: { date: string; trades: number; pnl: number; commission: number; tax: number; volume: number }[];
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

export default function AssetCard() {
  const { tradingStatus } = useStore();
  const pollInterval = useMarketInterval(30_000);
  const { data: balance, loading, error } = usePoll<Balance>(
    () => api.getBalance(),
    pollInterval,
    [tradingStatus.mode],
  );
  const ticker = useStore(s => s.selectedStock?.ticker);
  const { data: pnlData } = usePoll<DailyPnl>(
    () => api.getDailyPnl(30, ticker),
    30_000,
    [ticker],
  );

  if (loading) {
    return (
      <div className="bg-[#1a1b23] rounded-xl p-4 border border-zinc-800 h-full">
        <h4 className="text-[10px] font-medium text-zinc-500 uppercase tracking-wider mb-2">Assets</h4>
        <div className="text-sm text-zinc-400">Loading...</div>
      </div>
    );
  }

  if (error || !balance) {
    return (
      <div className="bg-[#1a1b23] rounded-xl p-4 border border-zinc-800 h-full">
        <h4 className="text-[10px] font-medium text-zinc-500 uppercase tracking-wider mb-2">Assets</h4>
        <div className="text-sm text-red-400">{error || 'No data'}</div>
      </div>
    );
  }

  const { total_eval, available_cash, stocks_eval, total_pnl, holdings } = balance;
  const unsettled = Math.max(total_eval - available_cash - Math.max(stocks_eval, 0), 0);
  const totalVisible = available_cash + Math.max(stocks_eval, 0) + unsettled;
  const cashPct = totalVisible > 0 ? Math.round((available_cash / totalVisible) * 100) : 0;
  const stockPct = totalVisible > 0 ? Math.round((Math.max(stocks_eval, 0) / totalVisible) * 100) : 0;
  const unsettledPct = 100 - cashPct - stockPct;
  const pnlPct = total_eval > 0 ? ((total_pnl / (total_eval - total_pnl)) * 100).toFixed(2) : '0.00';
  const pnlIsPositive = total_pnl >= 0;

  const todayPnl = pnlData?.daily?.[0]?.pnl ?? 0;
  const netProfit = pnlData?.net_profit ?? 0;

  const donutData = [
    { label: '현금', value: available_cash, color: '#3b82f6' },
    { label: '주식', value: Math.max(stocks_eval, 0), color: '#ef4444' },
    ...(unsettled > 0 ? [{ label: '미결제', value: unsettled, color: '#a855f7' }] : []),
  ];

  return (
    <div className="bg-[#1a1b23] rounded-xl p-4 border border-zinc-800 h-full flex flex-col overflow-hidden">
      <div className="flex items-center justify-between mb-2">
        <h4 className="text-[10px] font-medium text-zinc-500 uppercase tracking-wider">Assets</h4>
        {pnlData && (
          <div className="flex items-center gap-2 text-[10px]">
            <span className="text-zinc-600">오늘</span>
            <span className={todayPnl >= 0 ? 'text-green-400' : 'text-red-400'}>
              {todayPnl > 0 ? '+' : ''}{formatKRW(todayPnl)}
            </span>
            <span className="text-zinc-700">|</span>
            <span className="text-zinc-600">순익</span>
            <span className={netProfit >= 0 ? 'text-green-400' : 'text-red-400'}>
              {netProfit > 0 ? '+' : ''}{formatKRW(netProfit)}
            </span>
          </div>
        )}
      </div>

      <div className="flex items-baseline gap-2 mb-1">
        <span className="text-lg font-bold text-white whitespace-nowrap">{total_eval.toLocaleString()}</span>
        <span className="text-zinc-500 text-xs">원</span>
      </div>

      <div className={`text-[11px] font-medium mb-3 whitespace-nowrap ${pnlIsPositive ? 'text-red-400' : 'text-blue-400'}`}>
        {pnlIsPositive ? '+' : ''}{total_pnl.toLocaleString()}원 ({pnlIsPositive ? '+' : ''}{pnlPct}%)
      </div>

      <div className="flex items-center gap-3 mb-3">
        <div className="flex-shrink-0">
          <DonutChart data={donutData} size={36} strokeWidth={7} />
        </div>
        <div className="text-[11px] space-y-1 min-w-0">
          <div className="flex items-center gap-1.5 whitespace-nowrap">
            <span className="w-1.5 h-1.5 rounded-full bg-blue-500 flex-shrink-0" />
            <span className="text-zinc-500">현금</span>
            <span className="text-zinc-400">{cashPct}%</span>
            <span className="text-zinc-300">{available_cash.toLocaleString()}</span>
          </div>
          <div className="flex items-center gap-1.5 whitespace-nowrap">
            <span className="w-1.5 h-1.5 rounded-full bg-red-500 flex-shrink-0" />
            <span className="text-zinc-500">주식</span>
            <span className="text-zinc-400">{stockPct}%</span>
            <span className="text-zinc-300">{Math.abs(stocks_eval).toLocaleString()}</span>
          </div>
          {unsettled > 0 && (
            <div className="flex items-center gap-1.5 whitespace-nowrap">
              <span className="w-1.5 h-1.5 rounded-full bg-purple-500 flex-shrink-0" />
              <span className="text-zinc-500">미결제</span>
              <span className="text-zinc-400">{unsettledPct}%</span>
              <span className="text-zinc-300">{unsettled.toLocaleString()}</span>
            </div>
          )}
        </div>
      </div>

      {holdings && holdings.length > 0 && (
        <div className="border-t border-zinc-800 pt-2 mt-auto space-y-1.5 min-w-0 overflow-hidden">
          <div className="text-[10px] text-zinc-600 uppercase tracking-wider">보유종목</div>
          {holdings.map((h) => (
            <div key={h.ticker} className="text-[11px] whitespace-nowrap overflow-hidden">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-1 min-w-0 flex-shrink overflow-hidden">
                  <span className="text-zinc-300 font-medium truncate">{h.name}</span>
                  <span className="text-zinc-600 flex-shrink-0">{h.quantity}주</span>
                </div>
                <div className="flex items-center gap-1.5 flex-shrink-0 ml-2">
                  <span className="text-zinc-400">{h.current_price.toLocaleString()}</span>
                  <span className={`font-medium ${
                    h.pnl > 0 ? 'text-red-400' : h.pnl < 0 ? 'text-blue-400' : 'text-zinc-500'
                  }`}>
                    {h.pnl > 0 ? '+' : ''}{h.pnl_pct.toFixed(1)}%
                  </span>
                </div>
              </div>
              {h.sell_order_qty != null && h.sell_order_qty > 0 && (
                <div className="text-[10px] text-amber-500/80 ml-1">
                  매도예약 {h.sell_order_qty}주
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
