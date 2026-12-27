import { api } from '../../api/client';
import { usePoll } from '../../hooks/usePoll';
import { useStore } from '../../store';
import type { Trade } from '../../types';

function formatTime(iso: string): string {
  const d = new Date(iso);
  return d.toLocaleTimeString('ko-KR', { hour: '2-digit', minute: '2-digit', second: '2-digit' });
}

function formatDate(iso: string): string {
  const d = new Date(iso);
  return `${(d.getMonth() + 1).toString().padStart(2, '0')}/${d.getDate().toString().padStart(2, '0')}`;
}

export default function TradeHistory() {
  const ticker = useStore(s => s.selectedStock?.ticker);
  const { data: trades, loading } = usePoll<Trade[]>(
    () => api.getTrades(50, ticker) as Promise<Trade[]>,
    10_000,
    [ticker],
  );

  return (
    <div className="bg-[#1a1b23] rounded-xl border border-zinc-800 overflow-hidden">
      <div className="px-4 py-3 border-b border-zinc-800 flex items-center justify-between">
        <h4 className="text-xs font-medium text-zinc-500 uppercase tracking-wider">Trade History</h4>
        <span className="text-[10px] text-zinc-600">체결 완료된 거래 기록</span>
      </div>
      {loading ? (
        <div className="flex items-center justify-center h-32 text-zinc-600 text-sm">로딩 중...</div>
      ) : !trades || trades.length === 0 ? (
        <div className="flex items-center justify-center h-32 text-zinc-600 text-sm">
          체결 내역이 없습니다
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="text-zinc-500 text-[10px] border-b border-zinc-800">
                <th className="text-left px-3 py-2">체결시간</th>
                <th className="text-left px-3 py-2">구분</th>
                <th className="text-right px-3 py-2">체결가</th>
                <th className="text-right px-3 py-2">수량</th>
                <th className="text-right px-3 py-2">수수료</th>
                <th className="text-right px-3 py-2">세금</th>
                <th className="text-right px-3 py-2">손익</th>
              </tr>
            </thead>
            <tbody>
              {trades.map((t) => {
                const isBuy = t.trade_type === 'BUY';
                return (
                  <tr key={t.id} className="border-b border-zinc-800/50 hover:bg-zinc-800/30">
                    <td className="px-3 py-2 text-zinc-400 font-mono whitespace-nowrap">
                      <span className="text-zinc-600">{formatDate(t.executed_at)}</span>
                      {' '}
                      {formatTime(t.executed_at)}
                    </td>
                    <td className="px-3 py-2">
                      <span className={`font-bold ${isBuy ? 'text-red-400' : 'text-blue-400'}`}>
                        {isBuy ? 'BUY' : 'SELL'}
                      </span>
                    </td>
                    <td className="px-3 py-2 text-right text-zinc-300 font-mono">{t.price.toLocaleString()}</td>
                    <td className="px-3 py-2 text-right text-zinc-300">{t.quantity}</td>
                    <td className="px-3 py-2 text-right text-zinc-500">
                      {t.commission > 0 ? t.commission.toLocaleString(undefined, { maximumFractionDigits: 0 }) : '-'}
                    </td>
                    <td className="px-3 py-2 text-right text-zinc-500">
                      {t.tax > 0 ? t.tax.toLocaleString(undefined, { maximumFractionDigits: 0 }) : '-'}
                    </td>
                    <td className={`px-3 py-2 text-right font-medium ${t.realized_pnl > 0 ? 'text-green-400' : t.realized_pnl < 0 ? 'text-red-400' : 'text-zinc-500'}`}>
                      {t.realized_pnl ? `${t.realized_pnl > 0 ? '+' : ''}${t.realized_pnl.toLocaleString(undefined, { maximumFractionDigits: 0 })}` : '-'}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
