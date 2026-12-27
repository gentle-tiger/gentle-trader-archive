import { useEffect, useCallback, useState } from 'react';
import { useStore } from '../../store';
import { api } from '../../api/client';
import type { Strategy } from '../../types/strategy';
import StrategyItem from './StrategyItem';
import StrategyDetail from './StrategyDetail';

export default function StrategySidebar() {
  const {
    strategies,
    selectedStrategy,
    sidebarOpen,
    setStrategies,
    setSelectedStrategy,
    toggleSidebar,
  } = useStore();

  const [allStockNames, setAllStockNames] = useState<Record<number, string>>({});

  const fetchStrategies = useCallback(async () => {
    try {
      const [res, allStocks] = await Promise.all([
        api.getStrategies(),
        api.getStocks(),
      ]);
      setStrategies(res.items);
      const nameMap: Record<number, string> = {};
      for (const s of allStocks) {
        nameMap[s.id] = s.name;
      }
      setAllStockNames(nameMap);
    } catch {
      /* backend not ready */
    }
  }, [setStrategies]);

  useEffect(() => {
    if (sidebarOpen) fetchStrategies();
  }, [sidebarOpen, fetchStrategies]);

  const handleSelect = (s: Strategy) => {
    setSelectedStrategy(selectedStrategy?.id === s.id ? null : s);
  };

  const stockNames = allStockNames;

  const realStrategies = strategies.filter((s) => s.mode === 'REAL');
  const mockStrategies = strategies.filter((s) => s.mode === 'MOCK');

  const groupByStock = (list: Strategy[]) => {
    const groups: { stockId: number | null; stockName: string; items: Strategy[] }[] = [];
    const map = new Map<number | null, Strategy[]>();
    for (const s of list) {
      const key = s.stock_id;
      if (!map.has(key)) map.set(key, []);
      map.get(key)!.push(s);
    }
    for (const [stockId, items] of map) {
      const name = stockId != null ? (stockNames[stockId] || `종목 #${stockId}`) : '공통';
      groups.push({ stockId, stockName: name, items });
    }
    return groups;
  };

  const realGroups = groupByStock(realStrategies);
  const mockGroups = groupByStock(mockStrategies);

  const renderGroups = (groups: ReturnType<typeof groupByStock>) =>
    groups.map((g) => (
      <div key={String(g.stockId)} className="mb-1">
        <div className="px-2 py-1 text-[10px] text-zinc-500 font-medium flex items-center gap-1.5">
          <span className="w-1.5 h-1.5 rounded-full bg-zinc-600" />
          {g.stockName}
          <span className="text-zinc-700">({g.items.length})</span>
        </div>
        {g.items.map((s) => (
          <StrategyItem
            key={s.id}
            strategy={s}
            selected={selectedStrategy?.id === s.id}
            onClick={() => handleSelect(s)}
          />
        ))}
      </div>
    ));

  return (
    <>
      <button
        onClick={toggleSidebar}
        className="fixed left-0 top-1/2 -translate-y-1/2 z-30 bg-zinc-800 hover:bg-zinc-700 text-zinc-400 hover:text-zinc-200 px-1 py-3 rounded-r-lg border border-l-0 border-zinc-700 transition-all"
        style={{ left: sidebarOpen ? '288px' : '0px', transition: 'left 300ms' }}
      >
        <span className="text-xs">{sidebarOpen ? '\u25C0' : '\u25B6'}</span>
      </button>

      <aside
        className={`flex-shrink-0 bg-[#1a1b23] border-r border-zinc-800 overflow-y-auto transition-all duration-300 ${
          sidebarOpen ? 'w-72' : 'w-0'
        }`}
      >
        <div className="w-72 min-h-full">
          <div className="px-4 py-3 border-b border-zinc-800 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-zinc-200">매매 전략</h2>
            <span className="text-[11px] text-zinc-500">{strategies.length}개</span>
          </div>

          <div className="p-2 space-y-1">
            {realStrategies.length > 0 && (
              <>
                <div className="px-2 py-1.5 text-[11px] font-semibold text-red-400 uppercase tracking-wider">
                  실전 (REAL)
                </div>
                {renderGroups(realGroups)}
              </>
            )}

            {mockStrategies.length > 0 && (
              <>
                <div className="px-2 py-1.5 mt-2 text-[11px] font-semibold text-blue-400 uppercase tracking-wider">
                  모의 (MOCK)
                </div>
                {renderGroups(mockGroups)}
              </>
            )}

            {strategies.length === 0 && (
              <div className="px-3 py-6 text-center text-xs text-zinc-500">
                등록된 전략이 없습니다
              </div>
            )}
          </div>

          {selectedStrategy && (
            <div className="border-t border-zinc-800">
              <StrategyDetail
                strategy={selectedStrategy}
                onRefresh={fetchStrategies}
              />
            </div>
          )}
        </div>
      </aside>
    </>
  );
}
