import { useStore } from '../../store';

const signalStyles: Record<string, { bg: string; text: string; label: string }> = {
  BUY: { bg: 'bg-red-500/20 border-red-500/30', text: 'text-red-400', label: '매수' },
  SELL: { bg: 'bg-blue-500/20 border-blue-500/30', text: 'text-blue-400', label: '매도' },
  HOLD: { bg: 'bg-zinc-700/20 border-zinc-600/30', text: 'text-zinc-400', label: '대기' },
  GOLDEN_CROSS: { bg: 'bg-red-500/20 border-red-500/30', text: 'text-red-400', label: '골든크로스' },
  DEAD_CROSS: { bg: 'bg-blue-500/20 border-blue-500/30', text: 'text-blue-400', label: '데드크로스' },
  TAKE_PROFIT: { bg: 'bg-green-500/20 border-green-500/30', text: 'text-green-400', label: '익절' },
  ADD_BUY: { bg: 'bg-yellow-500/20 border-yellow-500/30', text: 'text-yellow-400', label: '추가매수' },
};

const defaultStyle = { bg: 'bg-zinc-700/20 border-zinc-600/30', text: 'text-zinc-400', label: '대기 중' };

function timeAgo(ts: string): string {
  const diff = Math.floor((Date.now() - new Date(ts).getTime()) / 1000);
  if (diff < 60) return `${diff}초 전`;
  if (diff < 3600) return `${Math.floor(diff / 60)}분 전`;
  if (diff < 86400) return `${Math.floor(diff / 3600)}시간 전`;
  return `${Math.floor(diff / 86400)}일 전`;
}

export default function SignalCard() {
  const { lastSignal, tradingStatus } = useStore();

  const signalType = lastSignal?.type || tradingStatus.last_signal || 'HOLD';
  const style = signalStyles[signalType] || defaultStyle;
  const strategy = lastSignal?.strategy;
  const reason = lastSignal?.reason;
  const timestamp = lastSignal?.timestamp;

  return (
    <div className="bg-[#1a1b23] rounded-xl p-4 border border-zinc-800 h-full flex flex-col">
      <h4 className="text-[10px] font-medium text-zinc-500 uppercase tracking-wider mb-2">
        Signal
      </h4>

      <div className={`inline-flex items-center px-2.5 py-1 rounded-full border text-xs font-medium ${style.bg} ${style.text}`}>
        <span className="w-1.5 h-1.5 rounded-full bg-current mr-1.5" />
        {style.label}
      </div>

      {strategy && (
        <div className="mt-2 text-[11px] text-zinc-400 truncate">
          {strategy}
        </div>
      )}

      {reason && (
        <div className="mt-1 text-[11px] text-zinc-500 leading-snug line-clamp-2">
          {reason}
        </div>
      )}

      <div className="mt-auto pt-2">
        {timestamp ? (
          <div className="text-[10px] text-zinc-600">
            {timeAgo(timestamp)}
          </div>
        ) : (
          <div className="text-[11px] text-zinc-600">
            {tradingStatus.is_running ? '시그널 대기 중' : '엔진 중지'}
          </div>
        )}
      </div>
    </div>
  );
}
