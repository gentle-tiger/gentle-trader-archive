import type { Strategy } from '../../types/strategy';

const STATUS_STYLES = {
  ACTIVE: { badge: 'bg-green-500/20 text-green-400 border-green-500/30', dot: 'bg-green-500' },
  PAUSED: { badge: 'bg-yellow-500/20 text-yellow-400 border-yellow-500/30', dot: 'bg-yellow-500' },
  NEW: { badge: 'bg-blue-500/20 text-blue-400 border-blue-500/30', dot: 'bg-blue-500' },
} as const;

const STATUS_LABEL: Record<string, string> = {
  ACTIVE: '사용 중',
  PAUSED: '일시정지',
  NEW: '신규',
};

const TYPE_LABEL: Record<string, string> = {
  mtf_cascade: 'MTF 캐스케이드',
  dca_scalping: 'DCA 스캘핑',
  ma_crossover: 'MA 크로스',
  bb_squeeze: 'BB 스퀴즈',
};

const TYPE_DESC: Record<string, string> = {
  mtf_cascade: '일봉/주봉 MA20 기반 3-모드 매매',
  dca_scalping: '1주씩 물타기 + 익절',
  ma_crossover: 'MA5/MA20 골든크로스 매매',
  bb_squeeze: '볼린저밴드 수축 후 확장 매매',
};

interface Props {
  strategy: Strategy;
  selected: boolean;
  onClick: () => void;
}

export default function StrategyItem({ strategy, selected, onClick }: Props) {
  const style = STATUS_STYLES[strategy.status] || STATUS_STYLES.NEW;
  const typeLabel = TYPE_LABEL[strategy.strategy_type] || strategy.strategy_type;
  const typeDesc = TYPE_DESC[strategy.strategy_type] || strategy.description;
  const statusLabel = STATUS_LABEL[strategy.status] || strategy.status;

  return (
    <button
      onClick={onClick}
      className={`w-full text-left px-3 py-2.5 rounded-lg transition-colors ${
        selected
          ? 'bg-zinc-700/50 border border-zinc-600'
          : 'hover:bg-zinc-800/50 border border-transparent'
      }`}
    >
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2 min-w-0">
          <span className={`w-2 h-2 rounded-full flex-shrink-0 ${style.dot} ${
            strategy.status === 'ACTIVE' ? 'animate-pulse' : ''
          }`} />
          <span className="text-sm text-zinc-200 truncate">{strategy.name}</span>
        </div>
        <span className={`px-1.5 py-0.5 text-[10px] font-semibold rounded border flex-shrink-0 ${style.badge}`}>
          {statusLabel}
        </span>
      </div>
      <div className="mt-1 flex items-center gap-1.5 pl-4">
        <span className="text-[11px] text-zinc-400 font-medium">{typeLabel}</span>
        {strategy.days_active != null && (
          <>
            <span className="text-zinc-600">·</span>
            <span className="text-[11px] text-zinc-500">D+{strategy.days_active}</span>
          </>
        )}
      </div>
      <div className="mt-0.5 text-[10px] text-zinc-600 truncate pl-4">
        {typeDesc}
      </div>
    </button>
  );
}
