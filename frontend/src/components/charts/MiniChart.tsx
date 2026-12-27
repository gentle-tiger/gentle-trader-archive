import { useEffect, useRef, useState, useCallback } from 'react';
import {
  createChart,
  CandlestickSeries,
  HistogramSeries,
  LineSeries,
  type IChartApi,
} from 'lightweight-charts';
import { api } from '../../api/client';
import { useStore } from '../../store';

type Timeframe = {
  label: string;
  key: string;
  source: 'kis' | 'db';
  type: 'minute' | 'daily';
  param: string;
  limit: number;
};

const TIMEFRAMES: Timeframe[] = [
  { label: '1분',  key: '1m',  source: 'kis', type: 'minute', param: '1',   limit: 120 },
  { label: '5분',  key: '5m',  source: 'db',  type: 'minute', param: '5m',  limit: 120 },
  { label: '10분', key: '10m', source: 'db',  type: 'minute', param: '10m', limit: 100 },
  { label: '15분', key: '15m', source: 'kis', type: 'minute', param: '15',  limit: 100 },
  { label: '30분', key: '30m', source: 'db',  type: 'minute', param: '30m', limit: 100 },
  { label: '60분', key: '60m', source: 'db',  type: 'minute', param: '60m', limit: 120 },
  { label: '일봉', key: 'D',   source: 'db',  type: 'daily',  param: 'D',   limit: 90 },
  { label: '주봉', key: 'W',   source: 'db',  type: 'daily',  param: 'W',   limit: 52 },
  { label: '월봉', key: 'M',   source: 'db',  type: 'daily',  param: 'M',   limit: 24 },
];

const MA_CONFIG = [
  { period: 5,   color: '#f59e0b', label: '5' },
  { period: 20,  color: '#8b5cf6', label: '20' },
  { period: 60,  color: '#06b6d4', label: '60' },
  { period: 120, color: '#f472b6', label: '120' },
];

type CandleData = {
  open_time: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
};

export default function MiniChart() {
  const { selectedStock } = useStore();
  const TICKER = selectedStock?.ticker || '000660';
  const stockLabel = selectedStock ? `${selectedStock.name} (${selectedStock.ticker})` : 'SK하이닉스 (000660)';

  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const [activeTimeframe, setActiveTimeframe] = useState<Timeframe>(TIMEFRAMES[6]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [dataCount, setDataCount] = useState(0);

  const fetchAndRender = useCallback(async (tf: Timeframe) => {
    if (!containerRef.current) return;

    setLoading(true);
    setError(null);

    try {
      let rawCandles: CandleData[];

      if (tf.source === 'db') {
        const dbCandles = await api.getCandles(TICKER, tf.param, tf.limit) as CandleData[];
        rawCandles = dbCandles;
      } else {
        rawCandles = await api.getMinuteCandles(TICKER, tf.param);
      }

      if (!rawCandles || rawCandles.length === 0) {
        setError(`${tf.label} 데이터가 없습니다. 장 시간 외이거나 데이터가 아직 수집되지 않았습니다.`);
        setDataCount(0);
        setLoading(false);
        return;
      }

      rawCandles.sort((a, b) => a.open_time.localeCompare(b.open_time));

      if (chartRef.current) {
        chartRef.current.remove();
        chartRef.current = null;
      }

      const chart = createChart(containerRef.current, {
        layout: {
          background: { color: '#1a1b23' },
          textColor: '#71717a',
        },
        grid: {
          vertLines: { color: '#27272a' },
          horzLines: { color: '#27272a' },
        },
        width: containerRef.current.clientWidth,
        height: 360,
        crosshair: { mode: 0 },
        timeScale: {
          borderColor: '#27272a',
          fixLeftEdge: true,
          fixRightEdge: true,
          timeVisible: true,
          secondsVisible: false,
        },
        rightPriceScale: { borderColor: '#27272a' },
      });
      chartRef.current = chart;

      const isMinute = tf.type === 'minute';
      const seen = new Set<string>();
      const candleData: { time: string; open: number; high: number; low: number; close: number }[] = [];
      const volumeData: { time: string; value: number; color: string }[] = [];

      for (const c of rawCandles) {
        const time = isMinute
          ? String(Math.floor(new Date(c.open_time).getTime() / 1000))
          : c.open_time.slice(0, 10);

        if (seen.has(time)) continue;
        seen.add(time);

        candleData.push({ time, open: c.open, high: c.high, low: c.low, close: c.close });
        volumeData.push({
          time,
          value: c.volume,
          color: c.close >= c.open ? 'rgba(239,68,68,0.35)' : 'rgba(59,130,246,0.35)',
        });
      }

      setDataCount(candleData.length);

      const candleSeries = chart.addSeries(CandlestickSeries, {
        upColor: '#ef4444',
        downColor: '#3b82f6',
        borderUpColor: '#ef4444',
        borderDownColor: '#3b82f6',
        wickUpColor: '#ef4444',
        wickDownColor: '#3b82f6',
      });
      candleSeries.setData(candleData as never[]);

      const volumeSeries = chart.addSeries(HistogramSeries, {
        priceFormat: { type: 'volume' },
        priceScaleId: 'volume',
      });
      chart.priceScale('volume').applyOptions({
        scaleMargins: { top: 0.8, bottom: 0 },
      });
      volumeSeries.setData(volumeData as never[]);

      for (const ma of MA_CONFIG) {
        if (rawCandles.length >= ma.period) {
          const maSeries = chart.addSeries(LineSeries, {
            color: ma.color,
            lineWidth: 1,
          });
          const maData = calcMA(rawCandles, ma.period, isMinute, seen);
          maSeries.setData(maData as never[]);
        }
      }

      chart.timeScale().fitContent();

      const ro = new ResizeObserver((entries) => {
        for (const entry of entries) {
          chart.applyOptions({ width: entry.contentRect.width });
        }
      });
      ro.observe(containerRef.current);

      const currentContainer = containerRef.current;
      return () => {
        ro.disconnect();
        if (currentContainer && chartRef.current === chart) {
          chart.remove();
          chartRef.current = null;
        }
      };
    } catch (err) {
      const msg = err instanceof Error ? err.message : String(err);
      setError(`데이터 로드 실패: ${msg}`);
      setDataCount(0);
    } finally {
      setLoading(false);
    }
  }, [TICKER]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    let cleanup: (() => void) | undefined;

    fetchAndRender(activeTimeframe).then((fn) => {
      cleanup = fn;
    });

    return () => {
      cleanup?.();
      if (chartRef.current) {
        chartRef.current.remove();
        chartRef.current = null;
      }
    };
  }, [activeTimeframe, fetchAndRender, TICKER]);

  const handleTimeframeChange = (tf: Timeframe) => {
    if (tf.key === activeTimeframe.key) return;
    setActiveTimeframe(tf);
  };

  return (
    <div className="bg-[#1a1b23] rounded-xl border border-zinc-800 overflow-hidden">
      <div className="flex items-center justify-between px-4 pt-3 pb-1">
        <span className="text-xs text-zinc-500">{stockLabel}</span>
        <div className="flex items-center gap-2">
          <div className="flex gap-1">
            {TIMEFRAMES.map((tf) => (
              <button
                key={tf.key}
                onClick={() => handleTimeframeChange(tf)}
                className={`px-2 py-0.5 text-xs rounded transition-colors ${
                  activeTimeframe.key === tf.key
                    ? 'bg-blue-600 text-white'
                    : 'text-zinc-500 hover:text-zinc-300 hover:bg-zinc-800'
                }`}
              >
                {tf.label}
              </button>
            ))}
          </div>
          <span className="text-zinc-700">|</span>
          <div className="flex gap-2 text-xs">
            {MA_CONFIG.map((ma) => (
              <span key={ma.period} className="flex items-center gap-1">
                <span className="w-3 h-0.5 inline-block" style={{ backgroundColor: ma.color }} />
                {ma.label}
              </span>
            ))}
          </div>
        </div>
      </div>

      {loading && (
        <div className="flex items-center justify-center h-[360px] text-zinc-500 text-sm">
          <div className="flex items-center gap-2">
            <div className="w-4 h-4 border-2 border-zinc-600 border-t-blue-500 rounded-full animate-spin" />
            데이터 로딩 중...
          </div>
        </div>
      )}
      {error && !loading && (
        <div className="flex items-center justify-center h-[360px]">
          <div className="text-center">
            <div className="text-zinc-500 text-sm mb-2">{error}</div>
            <button
              onClick={() => fetchAndRender(activeTimeframe)}
              className="text-xs text-blue-400 hover:text-blue-300 underline"
            >
              다시 시도
            </button>
          </div>
        </div>
      )}

      <div
        ref={containerRef}
        className="w-full"
        style={{ minHeight: 360, display: loading || error ? 'none' : 'block' }}
      />

      <div className="flex items-center justify-between px-4 py-1.5 text-xs text-zinc-600 border-t border-zinc-800/50">
        <span>{dataCount > 0 ? `${dataCount}개 캔들` : ''}</span>
        <span>{activeTimeframe.source === 'kis' ? 'KIS API 실시간' : 'DB 저장 데이터'}</span>
      </div>
    </div>
  );
}

function calcMA(
  data: CandleData[],
  period: number,
  isMinute: boolean,
  validTimes: Set<string>,
): { time: string; value: number }[] {
  const result: { time: string; value: number }[] = [];
  for (let i = period - 1; i < data.length; i++) {
    const time = isMinute
      ? String(Math.floor(new Date(data[i].open_time).getTime() / 1000))
      : data[i].open_time.slice(0, 10);

    if (!validTimes.has(time)) continue;

    const slice = data.slice(i - period + 1, i + 1);
    const avg = slice.reduce((s, c) => s + c.close, 0) / period;
    result.push({ time, value: avg });
  }
  return result;
}
