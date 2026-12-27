import { useStore } from '../../store';

const STAGE_STYLES: Record<string, { icon: string; color: string }> = {
  PREPARING:  { icon: '..', color: 'text-zinc-400' },
  SUBMITTED:  { icon: '>>', color: 'text-amber-400' },
  CONFIRMING: { icon: '~~', color: 'text-cyan-400' },
  FILLED:     { icon: 'OK', color: 'text-green-400' },
  PENDING:    { icon: '??', color: 'text-yellow-400' },
  REJECTED:   { icon: 'NO', color: 'text-red-400' },
  ERROR:      { icon: '!!', color: 'text-red-500' },
};

function formatTime(iso: string): string {
  const d = new Date(iso);
  return d.toLocaleTimeString('ko-KR', { hour: '2-digit', minute: '2-digit', second: '2-digit' });
}

export default function OrderFlow() {
  const { orderFlowEvents: allEvents } = useStore();
  const ticker = useStore(s => s.selectedStock?.ticker);
  const orderFlowEvents = ticker
    ? allEvents.filter(ev => ev.ticker === ticker)
    : allEvents;

  if (orderFlowEvents.length === 0) return null;

  return (
    <div className="bg-[#1a1b23] rounded-xl border border-zinc-800 overflow-hidden">
      <div className="px-4 py-2 border-b border-zinc-800 flex items-center justify-between">
        <h4 className="text-[10px] font-medium text-zinc-500 uppercase tracking-wider">
          Order Flow
        </h4>
        <span className="text-[10px] text-zinc-600">실시간 주문 흐름</span>
      </div>
      <div className="overflow-y-auto max-h-[180px] divide-y divide-zinc-800/30">
        {orderFlowEvents.map((ev, i) => {
          const style = STAGE_STYLES[ev.stage] || STAGE_STYLES.PREPARING;
          const isBuy = ev.order_type === 'BUY';
          return (
            <div key={i} className="px-3 py-1.5 flex items-center gap-2 text-[11px] hover:bg-zinc-800/20">
              <span className="text-zinc-600 font-mono text-[10px] w-[52px] flex-shrink-0">
                {formatTime(ev.timestamp)}
              </span>

              <span className={`font-mono font-bold text-[10px] w-[18px] flex-shrink-0 ${style.color}`}>
                {style.icon}
              </span>

              <span className={`text-[10px] font-bold flex-shrink-0 ${
                isBuy ? 'text-red-400' : 'text-blue-400'
              }`}>
                {ev.order_type}
              </span>

              <span className="text-zinc-400 truncate flex-1">{ev.detail}</span>

              {ev.price > 0 && (
                <span className="text-zinc-500 font-mono text-[10px] flex-shrink-0">
                  {ev.price.toLocaleString()}
                  {ev.quantity > 0 && <span className="text-zinc-600"> ×{ev.quantity}</span>}
                </span>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
