import { useEffect, useRef, useState, useCallback, useMemo } from 'react';
import {
  createChart,
  CandlestickSeries,
  HistogramSeries,
  LineSeries,
  type IChartApi,
} from 'lightweight-charts';
import type { MASetting, Timeframe, CandleData } from '../pages/SemiconductorPage';

type SectorStock = {
  id: number;
  ticker: string;
  name: string;
  market: string;
  category: string;
};

type PriceData = {
  ticker: string;
  price: number;
  change: number;
  change_pct: number;
  volume: number;
};

const VISIBLE_COUNTS: Record<Timeframe, number> = { D: 30, W: 26, M: 18 };

const CHART_HEIGHT = 150;

interface Props {
  stock: SectorStock;
  price?: PriceData;
  candles?: CandleData[];
  candlesLoading?: boolean;
  timeframe: Timeframe;
  maSettings: MASetting[];
  isFavorite?: boolean;
  onToggleFavorite?: (ticker: string) => void;
}

export default function SectorStockCard({
  stock, price, candles, candlesLoading, timeframe, maSettings, isFavorite, onToggleFavorite,
}: Props) {
  const cardRef = useRef<HTMLDivElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const roRef = useRef<ResizeObserver | null>(null);
  const [visible, setVisible] = useState(false);

  const changePct = price?.change_pct ?? 0;
  const isUp = changePct >= 0;

  useEffect(() => {
    if (!cardRef.current) return;
    const observer = new IntersectionObserver(
      ([entry]) => { if (entry.isIntersecting) setVisible(true); },
      { rootMargin: '400px' },
    );
    observer.observe(cardRef.current);
    return () => observer.disconnect();
  }, []);

  const maSettingsKey = useMemo(
    () => maSettings.map(m => `${m.period}:${m.enabled}:${m.color}:${m.width}`).join('|'),
    [maSettings],
  );

  const renderChart = useCallback(() => {
    if (!containerRef.current || !candles || candles.length === 0) return;

    const raw = [...candles].sort((a, b) => a.open_time.localeCompare(b.open_time));

    if (roRef.current) { roRef.current.disconnect(); roRef.current = null; }
    if (chartRef.current) { chartRef.current.remove(); chartRef.current = null; }

    const chart = createChart(containerRef.current, {
      layout: { background: { color: '#14151d' }, textColor: '#52525b' },
      grid: { vertLines: { visible: false }, horzLines: { visible: false } },
      width: containerRef.current.clientWidth,
      height: CHART_HEIGHT,
      crosshair: { mode: 0 },
      timeScale: {
        borderVisible: false,
        fixLeftEdge: true,
        fixRightEdge: true,
        timeVisible: false,
        visible: false,
      },
      rightPriceScale: { visible: false },
    });
    chartRef.current = chart;

    const seen = new Set<string>();
    const candleArr: { time: string; open: number; high: number; low: number; close: number }[] = [];
    const volArr: { time: string; value: number; color: string }[] = [];

    for (const c of raw) {
      const time = c.open_time.slice(0, 10);
      if (seen.has(time)) continue;
      seen.add(time);
      candleArr.push({ time, open: c.open, high: c.high, low: c.low, close: c.close });
      volArr.push({
        time, value: c.volume,
        color: c.close >= c.open ? 'rgba(239,68,68,0.2)' : 'rgba(59,130,246,0.2)',
      });
    }

    const candleSeries = chart.addSeries(CandlestickSeries, {
      upColor: '#ef4444', downColor: '#3b82f6',
      borderUpColor: '#ef4444', borderDownColor: '#3b82f6',
      wickUpColor: '#ef4444', wickDownColor: '#3b82f6',
      lastValueVisible: false,
      priceLineVisible: false,
    });
    candleSeries.setData(candleArr as never[]);

    const volSeries = chart.addSeries(HistogramSeries, {
      priceFormat: { type: 'volume' }, priceScaleId: 'vol',
    });
    chart.priceScale('vol').applyOptions({ scaleMargins: { top: 0.85, bottom: 0 } });
    volSeries.setData(volArr as never[]);

    for (const ma of maSettings) {
      if (!ma.enabled || raw.length < ma.period) continue;
      const maSeries = chart.addSeries(LineSeries, {
        color: ma.color,
        lineWidth: ma.width as 1 | 2 | 3 | 4,
        lastValueVisible: false,
        priceLineVisible: false,
      });
      maSeries.setData(calcMA(raw, ma.period, seen) as never[]);
    }

    const total = candleArr.length;
    const visibleCount = Math.min(VISIBLE_COUNTS[timeframe], total);
    chart.timeScale().setVisibleLogicalRange({
      from: total - visibleCount,
      to: total,
    });

    const ro = new ResizeObserver(entries => {
      for (const e of entries) chart.applyOptions({ width: e.contentRect.width });
    });
    ro.observe(containerRef.current);
    roRef.current = ro;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [candles, maSettingsKey, timeframe]);

  useEffect(() => {
    if (!visible || !candles || candles.length === 0) return;
    renderChart();
    return () => {
      if (roRef.current) { roRef.current.disconnect(); roRef.current = null; }
      if (chartRef.current) { chartRef.current.remove(); chartRef.current = null; }
    };
  }, [visible, renderChart, candles]);

  const hasCandles = candles && candles.length > 0;
  const showSkeleton = !hasCandles && (candlesLoading || !visible);
  const showEmpty = visible && !candlesLoading && !hasCandles;

  return (
    <div ref={cardRef} className="bg-[#1a1b23] rounded-lg border border-zinc-800 overflow-hidden">
      <div className="px-2.5 pt-2 pb-1 flex items-center justify-between">
        <div className="flex items-center gap-1 min-w-0">
          {onToggleFavorite && (
            <button
              onClick={() => onToggleFavorite(stock.ticker)}
              className="flex-shrink-0 text-[12px] leading-none hover:scale-125 transition-transform"
              title={isFavorite ? '즐겨찾기 해제' : '즐겨찾기'}
            >
              {isFavorite ? (
                <span className="text-amber-400">&#9733;</span>
              ) : (
                <span className="text-zinc-600 hover:text-zinc-400">&#9734;</span>
              )}
            </button>
          )}
          <span className="text-[11px] font-semibold text-zinc-200 truncate">{stock.name}</span>
          <span className="text-[9px] text-zinc-600">{stock.ticker}</span>
        </div>
        {price && price.price > 0 ? (
          <div className="flex items-center gap-1 flex-shrink-0">
            <span className="text-[11px] font-bold text-white">{price.price.toLocaleString()}</span>
            <span className={`text-[10px] font-medium ${isUp ? 'text-red-400' : 'text-blue-400'}`}>
              {isUp ? '+' : ''}{changePct.toFixed(1)}%
            </span>
          </div>
        ) : (
          <span className="text-[10px] text-zinc-600">-</span>
        )}
      </div>

      {showSkeleton ? (
        <ChartSkeleton />
      ) : showEmpty ? (
        <div className="flex items-center justify-center text-zinc-600 text-[10px]" style={{ height: CHART_HEIGHT }}>
          데이터 없음
        </div>
      ) : (
        <div ref={containerRef} className="w-full" style={{ height: CHART_HEIGHT }} />
      )}
    </div>
  );
}

function ChartSkeleton() {
  return (
    <div className="bg-[#14151d] relative overflow-hidden" style={{ height: CHART_HEIGHT }}>
      <div className="absolute inset-0 flex items-end px-2 pb-2 gap-[2px]">
        {Array.from({ length: 20 }, (_, i) => {
          const h = 20 + Math.sin(i * 0.7) * 15 + Math.random() * 20;
          return (
            <div
              key={i}
              className="flex-1 rounded-sm bg-zinc-800/60 animate-pulse"
              style={{
                height: `${h}%`,
                animationDelay: `${i * 50}ms`,
                animationDuration: '1.5s',
              }}
            />
          );
        })}
      </div>
    </div>
  );
}

function calcMA(
  data: CandleData[],
  period: number,
  validTimes: Set<string>,
): { time: string; value: number }[] {
  const result: { time: string; value: number }[] = [];
  for (let i = period - 1; i < data.length; i++) {
    const time = data[i].open_time.slice(0, 10);
    if (!validTimes.has(time)) continue;
    const slice = data.slice(i - period + 1, i + 1);
    const avg = slice.reduce((s, c) => s + c.close, 0) / period;
    result.push({ time, value: avg });
  }
  return result;
}
