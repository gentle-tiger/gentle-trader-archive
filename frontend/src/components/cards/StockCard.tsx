import { useEffect, useRef, useCallback } from 'react';
import { useStore } from '../../store';
import { api } from '../../api/client';
import { useMarketInterval } from '../../hooks/useMarketInterval';

function Sparkline({ data, isUp }: { data: number[]; isUp: boolean }) {
  if (data.length < 2) return null;
  const min = Math.min(...data);
  const max = Math.max(...data);
  const range = max - min || 1;
  const w = 80;
  const h = 28;
  const points = data
    .map((v, i) => {
      const x = (i / (data.length - 1)) * w;
      const y = h - ((v - min) / range) * h;
      return `${x},${y}`;
    })
    .join(' ');

  const stroke = isUp ? '#ef4444' : '#3b82f6';
  const fill = isUp ? 'rgba(239,68,68,0.10)' : 'rgba(59,130,246,0.10)';
  const pathSegments = points.split(' ').map((p) => `L${p}`).join(' ');
  const areaPath = `M0,${h} ${pathSegments} L${w},${h} Z`;

  return (
    <svg width={w} height={h} viewBox={`0 0 ${w} ${h}`} className="block">
      <path d={areaPath} fill={fill} />
      <polyline
        points={points}
        fill="none"
        stroke={stroke}
        strokeWidth="1.5"
        strokeLinejoin="round"
        strokeLinecap="round"
      />
    </svg>
  );
}

export default function StockCard() {
  const { currentPrice, priceChange, priceChangePct, volume, setPrice, selectedStock } = useStore();
  const priceHistory = useRef<number[]>([]);
  const ticker = selectedStock?.ticker || '000660';
  const stockName = selectedStock?.name || 'SK하이닉스';

  useEffect(() => {
    priceHistory.current = [];
  }, [ticker]);

  const fetchPrice = useCallback(async () => {
    try {
      const data = await api.getPrice(ticker);
      setPrice(data.price, data.change, data.change_pct, data.volume);
    } catch {
      // ignore, WebSocket will update when available
    }
  }, [setPrice, ticker]);

  const pollInterval = useMarketInterval(10_000);

  useEffect(() => {
    fetchPrice();
    const interval = setInterval(fetchPrice, pollInterval);
    return () => clearInterval(interval);
  }, [fetchPrice, pollInterval]);

  useEffect(() => {
    if (currentPrice !== null) {
      priceHistory.current = [...priceHistory.current, currentPrice].slice(-20);
    }
  }, [currentPrice]);

  const sparkData = priceHistory.current.length >= 2 ? priceHistory.current : [];

  const isUp = priceChange >= 0;
  const color = isUp ? 'text-red-400' : 'text-blue-400';
  const arrow = isUp ? '▲' : '▼';

  return (
    <div className="bg-[#1a1b23] rounded-xl p-4 border border-zinc-800 h-full flex flex-col">
      <div className="flex items-start justify-between mb-2">
        <div>
          <div className="flex items-center gap-1.5">
            <span className="text-zinc-500 text-[10px]">KRX</span>
            <span className="text-zinc-600 text-[10px]">{ticker}</span>
          </div>
          <h3 className="text-sm font-bold text-white">{stockName}</h3>
        </div>
        <div className="text-right">
          <div className="text-lg font-bold text-white whitespace-nowrap">
            {currentPrice ? currentPrice.toLocaleString() : '---'}
            <span className="text-zinc-500 text-xs ml-0.5">원</span>
          </div>
          <div className={`text-xs font-medium whitespace-nowrap ${color}`}>
            {arrow} {Math.abs(priceChange).toLocaleString()} ({priceChangePct > 0 ? '+' : ''}{priceChangePct.toFixed(2)}%)
          </div>
        </div>
      </div>

      <div className="flex-1 flex items-center">
        {sparkData.length >= 2 ? (
          <Sparkline data={sparkData} isUp={isUp} />
        ) : (
          <span className="text-[11px] text-zinc-600">실시간 데이터 수집 중...</span>
        )}
      </div>

      <div className="text-[11px] text-zinc-500 pt-2 border-t border-zinc-800 whitespace-nowrap">
        거래량 {volume ? volume.toLocaleString() : '-'}
      </div>
    </div>
  );
}
