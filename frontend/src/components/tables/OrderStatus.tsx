import { api } from '../../api/client';
import { usePoll } from '../../hooks/usePoll';
import { useStore } from '../../store';
import type { Order } from '../../types';

const STATUS_LABELS: Record<string, { label: string; color: string }> = {
  PENDING: { label: '대기', color: 'text-yellow-400 bg-yellow-400/10' },
  PARTIAL: { label: '부분체결', color: 'text-amber-400 bg-amber-400/10' },
  FILLED: { label: '체결', color: 'text-green-400 bg-green-400/10' },
  CANCELLED: { label: '취소', color: 'text-zinc-500 bg-zinc-500/10' },
};

function formatTime(iso: string): string {
  const d = new Date(iso);
  return d.toLocaleTimeString('ko-KR', { hour: '2-digit', minute: '2-digit', second: '2-digit' });
}

function formatDate(iso: string): string {
  const d = new Date(iso);
  return `${(d.getMonth() + 1).toString().padStart(2, '0')}/${d.getDate().toString().padStart(2, '0')}`;
}

export default function OrderStatus() {
  const ticker = useStore(s => s.selectedStock?.ticker);
  const { data: orders, loading } = usePoll<Order[]>(
    () => api.getOrders(50, ticker) as Promise<Order[]>,
    10_000,
    [ticker],
  );

  return (
    <div className="bg-[#1a1b23] rounded-xl border border-zinc-800 overflow-hidden">
      <div className="px-4 py-3 border-b border-zinc-800 flex items-center justify-between">
        <h4 className="text-xs font-medium text-zinc-500 uppercase tracking-wider">Orders</h4>
        <span className="text-[10px] text-zinc-600">주문 접수 → 체결 상태 추적</span>
      </div>
      {loading ? (
        <div className="flex items-center justify-center h-32 text-zinc-600 text-sm">로딩 중...</div>
      ) : !orders || orders.length === 0 ? (
        <div className="flex items-center justify-center h-32 text-zinc-600 text-sm">
          주문 내역이 없습니다
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="text-zinc-500 text-[10px] border-b border-zinc-800">
                <th className="text-left px-3 py-2">일시</th>
                <th className="text-left px-3 py-2">구분</th>
                <th className="text-right px-3 py-2">주문가</th>
                <th className="text-right px-3 py-2">수량</th>
                <th className="text-right px-3 py-2">체결</th>
                <th className="text-center px-3 py-2">상태</th>
                <th className="text-left px-3 py-2">주문번호</th>
              </tr>
            </thead>
            <tbody>
              {orders.map((o) => {
                const st = STATUS_LABELS[o.status] || { label: o.status, color: 'text-zinc-500' };
                const isBuy = o.order_type === 'BUY';
                return (
                  <tr key={o.id} className="border-b border-zinc-800/50 hover:bg-zinc-800/30">
                    <td className="px-3 py-2 text-zinc-400 font-mono whitespace-nowrap">
                      <span className="text-zinc-600">{formatDate(o.created_at)}</span>
                      {' '}
                      {formatTime(o.created_at)}
                    </td>
                    <td className="px-3 py-2">
                      <span className={`font-bold ${isBuy ? 'text-red-400' : 'text-blue-400'}`}>
                        {isBuy ? 'BUY' : 'SELL'}
                      </span>
                    </td>
                    <td className="px-3 py-2 text-right text-zinc-300 font-mono">
                      {o.price > 0 ? o.price.toLocaleString() : '시장가'}
                    </td>
                    <td className="px-3 py-2 text-right text-zinc-300">{o.quantity}</td>
                    <td className="px-3 py-2 text-right">
                      <span className={o.filled_quantity > 0 ? 'text-zinc-200' : 'text-zinc-600'}>
                        {o.filled_quantity}/{o.quantity}
                      </span>
                    </td>
                    <td className="px-3 py-2 text-center">
                      <span className={`px-1.5 py-0.5 rounded text-[10px] font-medium ${st.color}`}>
                        {st.label}
                      </span>
                    </td>
                    <td className="px-3 py-2 text-zinc-600 font-mono text-[10px]">
                      {o.kis_order_no || '-'}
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
