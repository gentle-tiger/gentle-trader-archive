import { useState, useEffect, useRef, useCallback } from 'react';
import { api } from '../../api/client';
import { useMarketInterval } from '../../hooks/useMarketInterval';
import { usePoll } from '../../hooks/usePoll';
import SectorStockCard from '../cards/SectorStockCard';

export type CandleData = {
  open_time: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
};

type SectorStock = {
  id: number;
  ticker: string;
  name: string;
  market: string;
  category: string;
};

type SectorGroup = {
  category: string;
  label: string;
  stocks: SectorStock[];
};

type PriceData = {
  ticker: string;
  price: number;
  change: number;
  change_pct: number;
  volume: number;
  high: number;
  low: number;
  open: number;
};

type MAGap = {
  period: number;
  ma: number;
  gap_pct: number;
};

type MAProximityItem = {
  ticker: string;
  name: string;
  category: string;
  price: number;
  ma_gaps: MAGap[];
  close_count: number;
  min_gap: number;
};

type SupportItem = {
  ticker: string;
  name: string;
  category: string;
  score: number;
  support_price: number;
  test_count: number;
  avg_bounce_pct: number;
};

export type MASetting = {
  period: number;
  enabled: boolean;
  color: string;
  width: number;
};

const COLOR_PRESETS = [
  '#f59e0b', '#84cc16', '#8b5cf6', '#06b6d4', '#f472b6',
  '#ef4444', '#3b82f6', '#22c55e', '#f97316', '#a3a3a3',
];

const DEFAULT_MA_SETTINGS: MASetting[] = [
  { period: 5, enabled: true, color: '#f59e0b', width: 1 },
  { period: 10, enabled: true, color: '#84cc16', width: 1 },
  { period: 20, enabled: true, color: '#8b5cf6', width: 1 },
  { period: 60, enabled: true, color: '#06b6d4', width: 1 },
  { period: 120, enabled: true, color: '#f472b6', width: 1 },
];

export type Timeframe = 'D' | 'W' | 'M';

const TF_LABELS: Record<Timeframe, string> = { D: '일봉', W: '주봉', M: '월봉' };

const FETCH_LIMITS: Record<Timeframe, number> = { D: 200, W: 104, M: 60 };

const CATEGORY_COLORS: Record<string, string> = {
  fabrication: '#3b82f6',
  equipment: '#f97316',
  materials: '#22c55e',
  components: '#eab308',
  etf: '#6b7280',
  indirect: '#ef4444',
};

export default function SemiconductorPage() {
  const [groups, setGroups] = useState<SectorGroup[]>([]);
  const [prices, setPrices] = useState<Record<string, PriceData>>({});
  const [signals, setSignals] = useState<{
    ma_proximity: MAProximityItem[];
    support_strength: SupportItem[];
  } | null>(null);
  const [loading, setLoading] = useState(true);
  const [seeded, setSeeded] = useState(false);
  const [favorites, setFavorites] = useState<string[]>(() => {
    try {
      const saved = localStorage.getItem('gt_sector_favorites');
      return saved ? JSON.parse(saved) : [];
    } catch { return []; }
  });
  const [tf, setTf] = useState<Timeframe>('D');
  const [maSettings, setMaSettings] = useState<MASetting[]>(() => {
    try {
      const saved = localStorage.getItem('gt_ma_settings');
      return saved ? JSON.parse(saved) : DEFAULT_MA_SETTINGS;
    } catch { return DEFAULT_MA_SETTINGS; }
  });
  const pollInterval = useMarketInterval(15_000);

  const candleCacheRef = useRef<Partial<Record<Timeframe, Record<string, CandleData[]>>>>({});
  const [candleMap, setCandleMap] = useState<Record<string, CandleData[]>>({});
  const [candlesLoading, setCandlesLoading] = useState(false);

  const fetchBatchCandles = useCallback(async (timeframe: Timeframe) => {
    const cached = candleCacheRef.current[timeframe];
    if (cached) {
      setCandleMap(cached);
      return;
    }
    setCandlesLoading(true);
    try {
      const t0 = performance.now();
      const data = await api.getSectorCandlesBatch(timeframe, FETCH_LIMITS[timeframe]);
      const elapsed = Math.round(performance.now() - t0);
      console.log(`[Sector] Batch candles ${timeframe}: ${Object.keys(data).length} stocks in ${elapsed}ms`);
      candleCacheRef.current[timeframe] = data;
      setCandleMap(data);
    } catch (err) {
      console.error('Batch candle fetch failed:', err);
    } finally {
      setCandlesLoading(false);
    }
  }, []);

  useEffect(() => {
    localStorage.setItem('gt_sector_favorites', JSON.stringify(favorites));
  }, [favorites]);

  useEffect(() => {
    localStorage.setItem('gt_ma_settings', JSON.stringify(maSettings));
  }, [maSettings]);

  useEffect(() => { loadStocks(); }, []);

  const loadStocks = async () => {
    setLoading(true);
    try {
      let data = await api.getSectorStocks();
      if (data.length === 0) {
        await api.seedSectorStocks();
        data = await api.getSectorStocks();
      }
      setGroups(data);
      setSeeded(true);
    } catch (err) {
      console.error('Failed to load sector stocks:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (seeded) fetchBatchCandles(tf);
  }, [seeded, tf, fetchBatchCandles]);

  const { data: priceData } = usePoll(
    () => seeded ? api.getSectorPrices() : Promise.resolve(null),
    seeded ? pollInterval : 0,
    [seeded],
  );
  useEffect(() => { if (priceData?.prices) setPrices(priceData.prices); }, [priceData]);

  const { data: signalData } = usePoll(
    () => seeded ? api.getSectorSignals() : Promise.resolve(null),
    seeded ? 60_000 : 0,
    [seeded],
  );
  useEffect(() => { if (signalData) setSignals(signalData); }, [signalData]);

  const toggleMA = (period: number) => {
    setMaSettings(prev => prev.map(m =>
      m.period === period ? { ...m, enabled: !m.enabled } : m
    ));
  };

  const cycleColor = (period: number) => {
    setMaSettings(prev => prev.map(m => {
      if (m.period !== period) return m;
      const idx = COLOR_PRESETS.indexOf(m.color);
      return { ...m, color: COLOR_PRESETS[(idx + 1) % COLOR_PRESETS.length] };
    }));
  };

  const cycleWidth = (period: number) => {
    setMaSettings(prev => prev.map(m =>
      m.period === period ? { ...m, width: m.width >= 3 ? 1 : m.width + 1 } : m
    ));
  };

  const toggleFavorite = (ticker: string) => {
    setFavorites(prev => {
      const idx = prev.indexOf(ticker);
      if (idx >= 0) return prev.filter(t => t !== ticker);
      return [...prev, ticker];
    });
  };

  const allStocks = groups.flatMap(g => g.stocks);
  const stockMap = Object.fromEntries(allStocks.map(s => [s.ticker, s]));
  const favoriteStocks = favorites.map(t => stockMap[t]).filter(Boolean);

  const totalStocks = groups.reduce((s, g) => s + g.stocks.length, 0);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-[400px] text-zinc-500">
        <div className="flex items-center gap-2">
          <div className="w-5 h-5 border-2 border-zinc-600 border-t-blue-500 rounded-full animate-spin" />
          반도체 섹터 로딩 중...
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <div className="bg-[#1a1b23] rounded-xl border border-zinc-800 px-4 py-2.5 flex items-center justify-between flex-wrap gap-2">
        <div className="flex items-center gap-3">
          <h2 className="text-sm font-bold text-white">반도체 섹터</h2>
          <span className="text-[10px] text-zinc-600">{totalStocks}개</span>
          <div className="flex gap-1 ml-2">
            {(['D', 'W', 'M'] as Timeframe[]).map(t => (
              <button
                key={t}
                onClick={() => setTf(t)}
                className={`px-2.5 py-1 text-xs rounded transition-colors ${
                  tf === t ? 'bg-blue-600 text-white' : 'text-zinc-500 hover:text-zinc-300 hover:bg-zinc-800'
                }`}
              >
                {TF_LABELS[t]}
              </button>
            ))}
          </div>
        </div>

        <div className="flex items-center gap-3">
          {maSettings.map(ma => (
            <div key={ma.period} className="flex items-center gap-1.5">
              <button
                onClick={() => cycleColor(ma.period)}
                className="w-3 h-3 rounded-full border border-zinc-700 hover:scale-125 transition-transform flex-shrink-0"
                style={{ backgroundColor: ma.enabled ? ma.color : '#3f3f46' }}
                title="색상 변경"
              />
              <button
                onClick={() => toggleMA(ma.period)}
                className={`text-[10px] font-bold px-0.5 rounded ${
                  ma.enabled ? '' : 'line-through opacity-40'
                }`}
                style={{ color: ma.enabled ? ma.color : '#52525b' }}
              >
                MA{ma.period}
              </button>
              <button
                onClick={() => cycleWidth(ma.period)}
                className="text-[9px] hover:text-zinc-300 w-3 text-center"
                style={{ color: ma.enabled ? ma.color : '#52525b' }}
                title="굵기 변경"
              >
                {ma.width}
              </button>
            </div>
          ))}
        </div>
      </div>

      {signals && (signals.ma_proximity.length > 0 || signals.support_strength.length > 0) && (
        <SignalPanel signals={signals} />
      )}

      {favoriteStocks.length > 0 && (
        <>
          <div className="bg-amber-500/5 rounded-xl border-2 border-amber-500/30 p-4">
            <div className="flex items-center gap-2 mb-3">
              <span className="text-amber-400 text-base leading-none">&#9733;</span>
              <h3 className="text-sm font-bold text-amber-300">즐겨찾기</h3>
              <span className="bg-amber-500/20 text-amber-400 text-[10px] font-bold px-1.5 py-0.5 rounded-full">
                {favoriteStocks.length}
              </span>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-5 gap-2">
              {favoriteStocks.map(stock => (
                <SectorStockCard
                  key={`fav-${stock.ticker}`}
                  stock={stock}
                  price={prices[stock.ticker]}
                  candles={candleMap[stock.ticker]}
                  candlesLoading={candlesLoading}
                  timeframe={tf}
                  maSettings={maSettings}
                  isFavorite={true}
                  onToggleFavorite={toggleFavorite}
                />
              ))}
            </div>
          </div>
          <div className="flex items-center gap-3 my-1">
            <div className="flex-1 border-t border-zinc-700/60" />
            <span className="text-[10px] text-zinc-600">전체 종목</span>
            <div className="flex-1 border-t border-zinc-700/60" />
          </div>
        </>
      )}

      {groups.map(group => (
        <div key={group.category}>
          <div className="flex items-center gap-2 mb-2 mt-3">
            <span
              className="w-2 h-2 rounded-full flex-shrink-0"
              style={{ backgroundColor: CATEGORY_COLORS[group.category] || '#6b7280' }}
            />
            <h3 className="text-xs font-semibold text-zinc-400">{group.label}</h3>
            <span className="text-[10px] text-zinc-600">{group.stocks.length}</span>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-5 gap-2">
            {group.stocks.map(stock => (
              <SectorStockCard
                key={stock.ticker}
                stock={stock}
                price={prices[stock.ticker]}
                candles={candleMap[stock.ticker]}
                candlesLoading={candlesLoading}
                timeframe={tf}
                maSettings={maSettings}
                isFavorite={favorites.includes(stock.ticker)}
                onToggleFavorite={toggleFavorite}
              />
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}

const MA_COLORS: Record<number, string> = {
  5: '#f59e0b', 10: '#84cc16', 20: '#8b5cf6', 60: '#06b6d4', 120: '#f472b6',
};

const MA_LABELS: Record<number, string> = {
  5: '5일선', 10: '10일선', 20: '20일선', 60: '60일선', 120: '120일선',
};

const MA_FILTER_OPTIONS = [0, 5, 10, 20, 60, 120] as const;
type MAFilter = (typeof MA_FILTER_OPTIONS)[number];

function SignalPanel({ signals }: {
  signals: {
    ma_proximity: MAProximityItem[];
    support_strength: SupportItem[];
  };
}) {
  const [maFilter, setMaFilter] = useState<MAFilter>(0);

  const maxScore = signals.support_strength.length > 0
    ? Math.max(...signals.support_strength.map(s => s.score))
    : 1;

  const filteredProximity = maFilter === 0
    ? signals.ma_proximity.slice(0, 15)
    : signals.ma_proximity
        .filter(item => item.ma_gaps.some(g => g.period === maFilter))
        .map(item => ({
          ...item,
          _gap: item.ma_gaps.find(g => g.period === maFilter)!,
        }))
        .sort((a, b) => Math.abs(a._gap.gap_pct) - Math.abs(b._gap.gap_pct))
        .slice(0, 15);

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-2">
      <div className="bg-[#1a1b23] rounded-xl border border-zinc-800 p-3">
        <div className="flex items-center gap-2 mb-2">
          <div className="w-1 h-4 rounded-full bg-violet-500" />
          <h4 className="text-[11px] font-bold text-zinc-300">이평선 근접</h4>
          <span className="text-[9px] text-zinc-600 ml-auto">* ±5% 이내 표시</span>
        </div>

        <div className="flex gap-1 mb-2">
          {MA_FILTER_OPTIONS.map(p => {
            const isActive = maFilter === p;
            const color = p === 0 ? '#a78bfa' : MA_COLORS[p] || '#6b7280';
            return (
              <button
                key={p}
                onClick={() => setMaFilter(p)}
                className={`px-1.5 py-0.5 rounded text-[9px] font-bold transition-colors ${
                  isActive ? 'text-white' : 'opacity-50 hover:opacity-80'
                }`}
                style={{
                  color: isActive ? '#fff' : color,
                  backgroundColor: isActive ? color : 'transparent',
                }}
              >
                {p === 0 ? '전체' : MA_LABELS[p]}
              </button>
            );
          })}
        </div>

        <div className="space-y-1 max-h-[260px] overflow-y-auto scrollbar-thin">
          {maFilter === 0 ? (
            filteredProximity.map(item => {
              const closeGaps = item.ma_gaps.filter(g => Math.abs(g.gap_pct) <= 5);
              return (
                <div
                  key={item.ticker}
                  className={`rounded px-2 py-1.5 ${
                    item.close_count >= 3 ? 'bg-zinc-800/80' : ''
                  }`}
                >
                  <div className="flex items-center justify-between text-[11px] mb-1">
                    <div className="flex items-center gap-1.5 min-w-0">
                      {item.close_count >= 3 && (
                        <span className="w-1.5 h-1.5 rounded-full bg-violet-400 animate-pulse flex-shrink-0" />
                      )}
                      <span className={`truncate ${
                        item.close_count >= 3 ? 'text-white font-semibold' : 'text-zinc-300'
                      }`}>
                        {item.name}
                      </span>
                      <span className="text-zinc-600 text-[9px] flex-shrink-0">{item.ticker}</span>
                    </div>
                    <span className="text-zinc-500 text-[9px] flex-shrink-0 ml-2">
                      {item.price.toLocaleString()}
                    </span>
                  </div>
                  <div className="flex flex-wrap gap-1">
                    {closeGaps.map(g => {
                      const absGap = Math.abs(g.gap_pct);
                      const color = MA_COLORS[g.period] || '#6b7280';
                      const isVeryClose = absGap < 1;
                      return (
                        <span
                          key={g.period}
                          className={`inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded text-[9px] font-medium border ${
                            isVeryClose ? 'border-opacity-60' : 'border-opacity-30'
                          }`}
                          style={{
                            color,
                            borderColor: color,
                            backgroundColor: isVeryClose ? `${color}20` : `${color}0a`,
                          }}
                        >
                          <span className="font-bold">{MA_LABELS[g.period] || g.period}</span>
                          <span className={g.gap_pct >= 0 ? 'text-red-400' : 'text-blue-400'}>
                            {g.gap_pct >= 0 ? '+' : ''}{g.gap_pct.toFixed(1)}%
                          </span>
                        </span>
                      );
                    })}
                  </div>
                </div>
              );
            })
          ) : (
            (filteredProximity as (MAProximityItem & { _gap: MAGap })[]).map(item => {
              const gap = item._gap;
              const absGap = Math.abs(gap.gap_pct);
              const isClose = absGap < 1;
              const isMedium = absGap < 2;
              const barWidth = Math.max(4, Math.min(100, (1 - absGap / 5) * 100));
              const color = MA_COLORS[maFilter] || '#6b7280';
              const barColor = isClose ? `${color}40` : `${color}18`;

              return (
                <div
                  key={item.ticker}
                  className={`relative rounded px-2 py-1 ${isClose ? 'bg-zinc-800/80' : ''}`}
                >
                  <div
                    className="absolute inset-y-0 left-0 rounded"
                    style={{ width: `${barWidth}%`, backgroundColor: barColor }}
                  />
                  <div className="relative flex items-center justify-between text-[11px]">
                    <div className="flex items-center gap-1.5 min-w-0">
                      {isClose && (
                        <span
                          className="w-1.5 h-1.5 rounded-full animate-pulse flex-shrink-0"
                          style={{ backgroundColor: color }}
                        />
                      )}
                      <span className={`truncate ${
                        isClose ? 'text-white font-semibold' : isMedium ? 'text-zinc-300' : 'text-zinc-400'
                      }`}>
                        {item.name}
                      </span>
                      <span className="text-zinc-600 text-[9px] flex-shrink-0">{item.ticker}</span>
                    </div>
                    <div className="flex items-center gap-1.5 flex-shrink-0 ml-2">
                      <span className="text-zinc-500 text-[9px]">
                        {item.price.toLocaleString()}
                      </span>
                      <span className={`font-bold min-w-[40px] text-right ${
                        gap.gap_pct >= 0 ? 'text-red-400' : 'text-blue-400'
                      }`}>
                        {gap.gap_pct >= 0 ? '+' : ''}{gap.gap_pct.toFixed(1)}%
                      </span>
                    </div>
                  </div>
                </div>
              );
            })
          )}
        </div>
      </div>

      <div className="bg-[#1a1b23] rounded-xl border border-zinc-800 p-3">
        <div className="flex items-center gap-2 mb-2">
          <div className="w-1 h-4 rounded-full bg-amber-500" />
          <h4 className="text-[11px] font-bold text-zinc-300">지지선 강도 랭킹</h4>
          <span className="text-[9px] text-zinc-600 ml-auto">* 60일간 저점 터치 횟수 x 평균 반등률</span>
        </div>
        <div className="space-y-1 max-h-[280px] overflow-y-auto scrollbar-thin">
          {signals.support_strength.slice(0, 12).map((item, i) => {
            const barWidth = Math.max(8, (item.score / maxScore) * 100);
            const isTop3 = i < 3;

            return (
              <div key={item.ticker} className="relative rounded px-2 py-1">
                <div
                  className="absolute inset-y-0 left-0 rounded"
                  style={{
                    width: `${barWidth}%`,
                    backgroundColor: isTop3 ? 'rgba(245,158,11,0.15)' : 'rgba(245,158,11,0.07)',
                  }}
                />
                <div className="relative flex items-center justify-between text-[11px]">
                  <div className="flex items-center gap-1.5 min-w-0">
                    <span className={`w-4 text-right flex-shrink-0 font-bold ${
                      isTop3 ? 'text-amber-400' : 'text-zinc-600'
                    }`}>{i + 1}</span>
                    <span className={`truncate ${isTop3 ? 'text-white font-semibold' : 'text-zinc-400'}`}>
                      {item.name}
                    </span>
                  </div>
                  <div className="flex items-center gap-2 flex-shrink-0 ml-2">
                    <span className="text-zinc-500 text-[9px]">
                      {item.support_price.toLocaleString()}원
                    </span>
                    <span className="text-zinc-500 text-[9px]">
                      x{item.test_count}
                    </span>
                    <span className="text-zinc-600 text-[9px]">
                      +{item.avg_bounce_pct.toFixed(1)}%
                    </span>
                    <span className={`font-bold min-w-[28px] text-right ${
                      isTop3 ? 'text-amber-400' : 'text-amber-500/70'
                    }`}>
                      {item.score.toFixed(1)}
                    </span>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
        <div className="mt-2 text-[8px] text-zinc-600 leading-relaxed">
          * 점수 = 터치횟수 x 반등률 | 지지가: 2%폭 내 저점 밀집 구간 | x횟수: 해당 가격대 터치 수 | 반등률: 터치 후 3일 내 평균 상승폭
        </div>
      </div>
    </div>
  );
}
