import { useState, useEffect, useCallback } from 'react';
import { api } from '../../api/client';
import { useStore } from '../../store';
import type { Strategy, StrategyTypeInfo } from '../../types/strategy';

type Stock = {
  id: number;
  ticker: string;
  name: string;
  market: string;
  category: string | null;
  is_active: boolean;
  trading_enabled: boolean;
  allocation_pct: number;
};

const CATEGORY_LABELS: Record<string, string> = {
  fabrication: '제조/팹',
  equipment: '장비',
  materials: '소재',
  packaging: '패키징/후공정',
  design: '설계/IP',
  etf: 'ETF',
  conglomerate: '그룹사',
};

export default function StockManagementPage() {
  const [stocks, setStocks] = useState<Stock[]>([]);
  const [strategies, setStrategies] = useState<Strategy[]>([]);
  const [loading, setLoading] = useState(true);
  const [toggling, setToggling] = useState<number | null>(null);
  const [search, setSearch] = useState('');
  const [saveMsg, setSaveMsg] = useState<string | null>(null);
  const { setStocks: setGlobalStocks } = useStore();

  const [registerTarget, setRegisterTarget] = useState<Stock | null>(null);
  const [strategyTypes, setStrategyTypes] = useState<StrategyTypeInfo[]>([]);
  const [selectedType, setSelectedType] = useState('');
  const [registering, setRegistering] = useState(false);

  const fetchData = useCallback(async () => {
    setLoading(true);
    try {
      const [stockData, stratData] = await Promise.all([
        api.getStocks() as Promise<Stock[]>,
        api.getStrategies().then(r => r.items),
      ]);
      setStocks(stockData);
      setStrategies(stratData);
    } catch { /* ignore */ }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { fetchData(); }, [fetchData]);

  const stockIdsWithStrategy = new Set(
    strategies.filter(s => s.stock_id != null).map(s => s.stock_id!)
  );

  const syncGlobalStocks = (updated: Stock[]) => {
    setGlobalStocks(
      updated
        .filter(s => s.trading_enabled)
        .map(s => ({ id: s.id, ticker: s.ticker, name: s.name, trading_enabled: s.trading_enabled }))
    );
  };

  const handleToggle = async (stock: Stock) => {
    setToggling(stock.id);
    try {
      await api.toggleTrading(stock.id, !stock.trading_enabled);
      const updated = stocks.map(s =>
        s.id === stock.id ? { ...s, trading_enabled: !s.trading_enabled } : s
      );
      setStocks(updated);
      syncGlobalStocks(updated);
    } catch {
      setSaveMsg('토글 실패');
      setTimeout(() => setSaveMsg(null), 2000);
    }
    finally { setToggling(null); }
  };

  const openRegisterModal = async (stock: Stock) => {
    setRegisterTarget(stock);
    setSelectedType('');
    try {
      const res = await api.getStrategyTypes();
      setStrategyTypes(res.types);
      if (res.types.length > 0) setSelectedType(res.types[0].strategy_type);
    } catch { /* ignore */ }
  };

  const handleRegister = async () => {
    if (!registerTarget || !selectedType) return;
    setRegistering(true);
    try {
      await api.registerStock(registerTarget.id, selectedType);
      setSaveMsg(`${registerTarget.name} 등록 완료`);
      setTimeout(() => setSaveMsg(null), 2500);
      setRegisterTarget(null);
      await fetchData();
      const fresh = await api.getStocks() as Stock[];
      syncGlobalStocks(fresh);
    } catch {
      setSaveMsg('등록 실패');
      setTimeout(() => setSaveMsg(null), 2000);
    } finally {
      setRegistering(false);
    }
  };

  const filtered = stocks.filter(s => {
    if (!search) return true;
    const q = search.toLowerCase();
    return s.name.toLowerCase().includes(q) || s.ticker.includes(q);
  });

  const activeStocks = filtered.filter(s => s.trading_enabled && stockIdsWithStrategy.has(s.id));
  const inactiveStocks = filtered.filter(s => !s.trading_enabled && stockIdsWithStrategy.has(s.id));
  const unregisteredStocks = filtered.filter(s => !stockIdsWithStrategy.has(s.id));

  const unregisteredGroups: Record<string, Stock[]> = {};
  for (const s of unregisteredStocks) {
    const cat = s.category || 'etc';
    if (!unregisteredGroups[cat]) unregisteredGroups[cat] = [];
    unregisteredGroups[cat].push(s);
  }

  return (
    <div className="max-w-3xl mx-auto space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-sm font-bold text-white">종목 관리</h2>
          <p className="text-[11px] text-zinc-500 mt-0.5">
            종목을 등록하고 활성화/비활성화를 관리합니다
          </p>
        </div>
        <div className="flex items-center gap-3">
          <span className="text-[11px] text-zinc-500">
            유지중 <span className="text-emerald-400 font-bold">{activeStocks.length}</span>
            {' / '}비활성 <span className="text-amber-400 font-bold">{inactiveStocks.length}</span>
            {' / '}미등록 <span className="text-zinc-400 font-bold">{unregisteredStocks.length}</span>
          </span>
        </div>
      </div>

      {saveMsg && (
        <div className="bg-blue-500/20 border border-blue-500/30 rounded-lg px-4 py-2 text-xs text-blue-300 font-medium">
          {saveMsg}
        </div>
      )}

      <input
        type="text"
        value={search}
        onChange={e => setSearch(e.target.value)}
        placeholder="종목명 또는 코드 검색..."
        className="w-full bg-[#1a1b23] border border-zinc-800 rounded-lg px-3 py-2 text-sm text-zinc-200 focus:outline-none focus:border-[#2563eb] placeholder-zinc-600"
      />

      {loading ? (
        <div className="text-center py-8 text-zinc-600 text-xs">로딩 중...</div>
      ) : (
        <div className="space-y-4">
          {activeStocks.length > 0 && (
            <div>
              <div className="flex items-center gap-2 mb-2">
                <div className="w-2 h-2 rounded-full bg-emerald-400" />
                <h3 className="text-xs font-bold text-emerald-400">유지중 ({activeStocks.length})</h3>
              </div>
              <div className="grid grid-cols-1 gap-2">
                {activeStocks.map(stock => (
                  <StockRow
                    key={stock.id}
                    stock={stock}
                    state="active"
                    toggling={toggling === stock.id}
                    onToggle={() => handleToggle(stock)}
                  />
                ))}
              </div>
            </div>
          )}

          {inactiveStocks.length > 0 && (
            <div>
              <div className="flex items-center gap-2 mb-2">
                <div className="w-2 h-2 rounded-full bg-amber-400" />
                <h3 className="text-xs font-bold text-amber-400">비활성 ({inactiveStocks.length})</h3>
              </div>
              <div className="grid grid-cols-1 gap-2">
                {inactiveStocks.map(stock => (
                  <StockRow
                    key={stock.id}
                    stock={stock}
                    state="inactive"
                    toggling={toggling === stock.id}
                    onToggle={() => handleToggle(stock)}
                  />
                ))}
              </div>
            </div>
          )}

          {unregisteredStocks.length > 0 && (
            <>
              {Object.entries(unregisteredGroups).map(([cat, items]) => (
                <div key={cat}>
                  <h3 className="text-[11px] font-bold text-zinc-500 mb-2">
                    {CATEGORY_LABELS[cat] || cat}
                    <span className="text-zinc-600 font-normal ml-1">({items.length})</span>
                  </h3>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                    {items.map(stock => (
                      <StockRow
                        key={stock.id}
                        stock={stock}
                        state="unregistered"
                        toggling={false}
                        onRegister={() => openRegisterModal(stock)}
                      />
                    ))}
                  </div>
                </div>
              ))}
            </>
          )}
        </div>
      )}

      {registerTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60" onClick={() => setRegisterTarget(null)}>
          <div className="bg-[#1a1b23] border border-zinc-700 rounded-xl p-6 w-96 shadow-2xl" onClick={e => e.stopPropagation()}>
            <h3 className="text-sm font-bold text-white mb-1">종목 등록</h3>
            <p className="text-[11px] text-zinc-500 mb-4">
              {registerTarget.name} ({registerTarget.ticker})에 적용할 전략을 선택하세요
            </p>

            <div className="space-y-2 mb-4">
              {strategyTypes.map(t => (
                <label
                  key={t.strategy_type}
                  className={`flex items-center gap-3 p-3 rounded-lg border cursor-pointer transition-colors ${
                    selectedType === t.strategy_type
                      ? 'border-blue-500 bg-blue-500/10'
                      : 'border-zinc-700 hover:border-zinc-600'
                  }`}
                >
                  <input
                    type="radio"
                    name="strategyType"
                    value={t.strategy_type}
                    checked={selectedType === t.strategy_type}
                    onChange={() => setSelectedType(t.strategy_type)}
                    className="accent-blue-500"
                  />
                  <div>
                    <span className="text-xs font-bold text-white">{t.label}</span>
                    <span className="text-[10px] text-zinc-500 ml-2">{t.strategy_type}</span>
                  </div>
                </label>
              ))}
              {strategyTypes.length === 0 && (
                <div className="text-xs text-zinc-500 text-center py-4">전략 타입 로딩 중...</div>
              )}
            </div>

            <div className="flex justify-end gap-2">
              <button
                onClick={() => setRegisterTarget(null)}
                className="text-xs px-4 py-2 rounded-lg bg-zinc-800 text-zinc-400 hover:bg-zinc-700 transition-colors"
              >
                취소
              </button>
              <button
                onClick={handleRegister}
                disabled={!selectedType || registering}
                className="text-xs px-4 py-2 rounded-lg bg-blue-600 text-white hover:bg-blue-500 disabled:opacity-50 transition-colors font-medium"
              >
                {registering ? '등록 중...' : '등록'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function StockRow({
  stock,
  state,
  toggling,
  onToggle,
  onRegister,
}: {
  stock: Stock;
  state: 'active' | 'inactive' | 'unregistered';
  toggling: boolean;
  onToggle?: () => void;
  onRegister?: () => void;
}) {
  const borderClass =
    state === 'active'
      ? 'bg-emerald-500/[0.06] border-emerald-500/20'
      : state === 'inactive'
        ? 'bg-amber-500/[0.04] border-amber-500/20'
        : 'bg-[#1a1b23] border-zinc-800 hover:border-zinc-700';

  return (
    <div className={`flex items-center gap-3 rounded-lg px-3 py-2.5 border transition-colors ${borderClass}`}>
      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-1.5">
          <span className="text-sm font-bold text-white truncate">{stock.name}</span>
          <span className="text-[10px] text-zinc-500 font-mono">{stock.ticker}</span>
        </div>
        {stock.category && (
          <span className="text-[10px] text-zinc-600">
            {CATEGORY_LABELS[stock.category] || stock.category}
          </span>
        )}
      </div>

      {state === 'unregistered' ? (
        <button
          onClick={onRegister}
          className="text-[11px] px-3 py-1.5 rounded-lg bg-blue-600/20 text-blue-400 hover:bg-blue-600/30 transition-colors font-medium"
        >
          등록
        </button>
      ) : (
        <button
          onClick={onToggle}
          disabled={toggling}
          className={`relative w-10 h-5 rounded-full transition-colors flex-shrink-0 ${
            toggling ? 'opacity-50 cursor-wait' : 'cursor-pointer'
          } ${stock.trading_enabled ? 'bg-emerald-500' : 'bg-zinc-700'}`}
        >
          <div className={`absolute top-0.5 w-4 h-4 rounded-full bg-white shadow transition-transform ${
            stock.trading_enabled ? 'translate-x-5' : 'translate-x-0.5'
          }`} />
        </button>
      )}
    </div>
  );
}
