import { useState, useEffect, useCallback } from 'react';
import { api } from '../../api/client';
import type { Strategy, StrategyTypeInfo, StockWithStrategies } from '../../types/strategy';

type Stock = {
  id: number;
  ticker: string;
  name: string;
  market: string;
  is_active: boolean;
  trading_enabled: boolean;
  allocation_pct: number;
};

export default function StrategyManagementPage() {
  const [data, setData] = useState<StockWithStrategies[]>([]);
  const [strategyTypes, setStrategyTypes] = useState<StrategyTypeInfo[]>([]);
  const [loading, setLoading] = useState(true);
  const [toast, setToast] = useState<string | null>(null);

  const [allocEdits, setAllocEdits] = useState<Record<number, string>>({});
  const [savingAllocId, setSavingAllocId] = useState<number | null>(null);

  const [addModalStock, setAddModalStock] = useState<StockWithStrategies['stock'] | null>(null);
  const [addType, setAddType] = useState('');
  const [addingStrategy, setAddingStrategy] = useState(false);

  const [editingStrategyId, setEditingStrategyId] = useState<number | null>(null);
  const [paramEdits, setParamEdits] = useState<Record<string, string>>({});
  const [savingParams, setSavingParams] = useState(false);

  const showToast = (msg: string, duration = 2500) => {
    setToast(msg);
    setTimeout(() => setToast(null), duration);
  };

  const fetchData = useCallback(async () => {
    setLoading(true);
    try {
      const [stocksRaw, stratRes, typesRes] = await Promise.all([
        api.getStocks() as Promise<Stock[]>,
        api.getStrategies(),
        api.getStrategyTypes(),
      ]);
      setStrategyTypes(typesRes.types);

      const stratsByStock = new Map<number, Strategy[]>();
      for (const s of stratRes.items) {
        if (s.stock_id == null) continue;
        if (!stratsByStock.has(s.stock_id)) stratsByStock.set(s.stock_id, []);
        stratsByStock.get(s.stock_id)!.push(s);
      }

      const items: StockWithStrategies[] = [];
      for (const stock of stocksRaw) {
        const strats = stratsByStock.get(stock.id);
        if (!strats || strats.length === 0) continue;
        items.push({
          stock: {
            id: stock.id,
            ticker: stock.ticker,
            name: stock.name,
            trading_enabled: stock.trading_enabled,
            allocation_pct: stock.allocation_pct,
          },
          strategies: strats,
        });
      }
      setData(items);

      const edits: Record<number, string> = {};
      for (const item of items) {
        edits[item.stock.id] = String(item.stock.allocation_pct);
      }
      setAllocEdits(edits);
    } catch { /* ignore */ }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { fetchData(); }, [fetchData]);

  const enabledItems = data.filter(d => d.stock.trading_enabled);
  const totalAllocation = enabledItems.reduce((sum, d) => {
    const v = parseFloat(allocEdits[d.stock.id] || '0');
    return sum + (isNaN(v) ? 0 : v);
  }, 0);

  const hasUnsavedAlloc = enabledItems.some(d => {
    const v = parseFloat(allocEdits[d.stock.id] || '0');
    return !isNaN(v) && Math.abs(v - d.stock.allocation_pct) >= 0.01;
  });

  const handleSaveAllocation = async (stockId: number) => {
    const raw = allocEdits[stockId];
    const val = parseFloat(raw);
    if (isNaN(val) || val < 0 || val > 100) {
      showToast('0~100 사이 값을 입력하세요');
      return;
    }
    setSavingAllocId(stockId);
    try {
      await api.updateAllocation(stockId, val);
      setData(prev => prev.map(d =>
        d.stock.id === stockId ? { ...d, stock: { ...d.stock, allocation_pct: val } } : d
      ));
      showToast('배분 저장 완료');
    } catch { showToast('저장 실패'); }
    finally { setSavingAllocId(null); }
  };

  const handleSaveAllAllocations = async () => {
    let ok = 0, fail = 0;
    for (const item of enabledItems) {
      const raw = allocEdits[item.stock.id];
      const val = parseFloat(raw);
      if (isNaN(val) || val < 0 || val > 100) { fail++; continue; }
      setSavingAllocId(item.stock.id);
      try {
        await api.updateAllocation(item.stock.id, val);
        setData(prev => prev.map(d =>
          d.stock.id === item.stock.id ? { ...d, stock: { ...d.stock, allocation_pct: val } } : d
        ));
        ok++;
      } catch { fail++; }
    }
    setSavingAllocId(null);
    showToast(fail > 0 ? `${ok}건 저장, ${fail}건 실패` : `${ok}건 모두 저장 완료`);
  };

  const handleEqualSplit = () => {
    if (enabledItems.length === 0) return;
    const each = Math.round(100 / enabledItems.length * 10) / 10;
    const edits = { ...allocEdits };
    for (const item of enabledItems) {
      edits[item.stock.id] = String(each);
    }
    setAllocEdits(edits);
  };

  const handlePause = async (strategyId: number) => {
    try {
      await api.pauseStrategy(strategyId);
      showToast('일시정지 완료');
      await fetchData();
    } catch { showToast('일시정지 실패'); }
  };

  const handleActivate = async (strategyId: number) => {
    try {
      await api.activateStrategy(strategyId);
      showToast('활성화 완료');
      await fetchData();
    } catch { showToast('활성화 실패'); }
  };

  const handleDelete = async (strategyId: number) => {
    if (!confirm('전략을 삭제하시겠습니까? 이 작업은 되돌릴 수 없습니다.')) return;
    try {
      await api.deleteStrategy(strategyId);
      showToast('삭제 완료');
      await fetchData();
    } catch { showToast('삭제 실패'); }
  };

  const openAddModal = (stock: StockWithStrategies['stock']) => {
    setAddModalStock(stock);
    setAddType(strategyTypes.length > 0 ? strategyTypes[0].strategy_type : '');
  };

  const handleAddStrategy = async () => {
    if (!addModalStock || !addType) return;
    setAddingStrategy(true);
    try {
      const typeInfo = strategyTypes.find(t => t.strategy_type === addType);
      const label = typeInfo?.label || addType;
      const stockItem = data.find(d => d.stock.id === addModalStock.id);
      const stockName = stockItem?.stock.name || '';
      const created = await api.createStrategy({
        name: `${stockName} ${label}`,
        mode: 'REAL',
        strategy_type: addType,
        params: typeInfo?.default_params,
        stock_id: addModalStock.id,
      });
      await api.activateStrategy(created.id);
      showToast('전략 추가 완료');
      setAddModalStock(null);
      await fetchData();
    } catch { showToast('전략 추가 실패'); }
    finally { setAddingStrategy(false); }
  };

  const startEditParams = (strategy: Strategy) => {
    setEditingStrategyId(strategy.id);
    const edits: Record<string, string> = {};
    if (strategy.params) {
      for (const [k, v] of Object.entries(strategy.params)) {
        edits[k] = String(v);
      }
    }
    setParamEdits(edits);
  };

  const handleSaveParams = async () => {
    if (editingStrategyId === null) return;
    setSavingParams(true);
    try {
      const params: Record<string, unknown> = {};
      for (const [k, v] of Object.entries(paramEdits)) {
        if (v === 'true') params[k] = true;
        else if (v === 'false') params[k] = false;
        else {
          const num = Number(v);
          params[k] = isNaN(num) ? v : num;
        }
      }
      await api.updateStrategy(editingStrategyId, { params });
      showToast('파라미터 저장 완료');
      setEditingStrategyId(null);
      await fetchData();
    } catch { showToast('파라미터 저장 실패'); }
    finally { setSavingParams(false); }
  };

  const activeItems = data.filter(d => d.stock.trading_enabled);
  const inactiveItems = data.filter(d => !d.stock.trading_enabled);

  if (loading) {
    return <div className="text-center py-8 text-zinc-600 text-xs">로딩 중...</div>;
  }

  const ALLOC_COLORS = ['bg-blue-500', 'bg-emerald-500', 'bg-purple-500', 'bg-amber-500', 'bg-red-500'];
  const DOT_COLORS = ['bg-blue-500', 'bg-emerald-500', 'bg-purple-500', 'bg-amber-500', 'bg-red-500'];

  return (
    <div className="max-w-4xl mx-auto space-y-5">
      <div>
        <h2 className="text-sm font-bold text-white">매매전략 관리</h2>
        <p className="text-[11px] text-zinc-500 mt-0.5">자산 배분과 종목별 전략을 관리합니다</p>
      </div>

      {toast && (
        <div className="bg-blue-500/20 border border-blue-500/30 rounded-lg px-4 py-2 text-xs text-blue-300 font-medium">
          {toast}
        </div>
      )}

      {enabledItems.length > 0 && (
        <div className="bg-[#1a1b23] rounded-lg border border-zinc-800 p-4 space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold text-zinc-300">자산 배분</span>
            <span className={`text-[11px] font-mono ${
              Math.abs(totalAllocation - 100) < 0.1 ? 'text-emerald-400' : 'text-amber-400'
            }`}>
              합계: {totalAllocation.toFixed(1)}%
              {Math.abs(totalAllocation - 100) >= 0.1 && ' (100% 권장)'}
            </span>
          </div>

          <div className="flex h-3 rounded-full overflow-hidden bg-zinc-800">
            {enabledItems.map((item, i) => {
              const pct = parseFloat(allocEdits[item.stock.id] || '0');
              return (
                <div
                  key={item.stock.id}
                  className={`${ALLOC_COLORS[i % ALLOC_COLORS.length]} transition-all`}
                  style={{ width: `${totalAllocation > 0 ? ((isNaN(pct) ? 0 : pct) / totalAllocation) * 100 : 0}%` }}
                  title={`${item.stock.name}: ${pct}%`}
                />
              );
            })}
          </div>

          <div className="space-y-2">
            {enabledItems.map((item, i) => {
              const editVal = allocEdits[item.stock.id] || '0';
              const isChanged = Math.abs(parseFloat(editVal) - item.stock.allocation_pct) >= 0.01;
              return (
                <div key={item.stock.id} className="flex items-center gap-3">
                  <span className={`w-2.5 h-2.5 rounded-full flex-shrink-0 ${DOT_COLORS[i % DOT_COLORS.length]}`} />
                  <span className="text-xs text-zinc-300 font-medium w-24 truncate">{item.stock.name}</span>
                  <span className="text-[10px] text-zinc-600 font-mono w-16">{item.stock.ticker}</span>
                  <div className="flex items-center gap-1 flex-shrink-0">
                    <input
                      type="number"
                      min="0" max="100" step="5"
                      value={editVal}
                      onChange={e => setAllocEdits(prev => ({ ...prev, [item.stock.id]: e.target.value }))}
                      onKeyDown={e => e.key === 'Enter' && handleSaveAllocation(item.stock.id)}
                      className={`w-16 bg-[#0f1117] border rounded px-2 py-1 text-xs text-zinc-200 text-right focus:outline-none ${
                        isChanged ? 'border-amber-500' : 'border-zinc-700 focus:border-blue-500'
                      }`}
                    />
                    <span className="text-[10px] text-zinc-500">%</span>
                  </div>
                  {isChanged && (
                    <button
                      onClick={() => handleSaveAllocation(item.stock.id)}
                      disabled={savingAllocId === item.stock.id}
                      className="text-[10px] px-2 py-0.5 rounded bg-blue-500/20 text-blue-400 hover:bg-blue-500/30 disabled:opacity-50 transition-colors flex-shrink-0"
                    >
                      {savingAllocId === item.stock.id ? '...' : '저장'}
                    </button>
                  )}
                  {!isChanged && <span className="w-8 flex-shrink-0" />}
                </div>
              );
            })}
          </div>

          <div className="flex items-center gap-2 pt-1 border-t border-zinc-800">
            <button
              onClick={handleEqualSplit}
              className="text-[11px] px-3 py-1.5 rounded bg-zinc-800 text-zinc-400 hover:text-zinc-200 hover:bg-zinc-700 transition-colors"
            >
              균등 배분
            </button>
            {hasUnsavedAlloc && (
              <button
                onClick={handleSaveAllAllocations}
                disabled={savingAllocId !== null}
                className="text-[11px] px-3 py-1.5 rounded bg-blue-600 text-white hover:bg-blue-500 disabled:opacity-50 transition-colors font-medium"
              >
                {savingAllocId !== null ? '저장 중...' : '모두 저장'}
              </button>
            )}
            {!hasUnsavedAlloc && enabledItems.length > 0 && (
              <span className="text-[10px] text-emerald-500/60 ml-1">저장됨</span>
            )}
          </div>
        </div>
      )}

      {activeItems.length > 0 && (
        <div>
          <div className="flex items-center gap-2 mb-3">
            <div className="w-2 h-2 rounded-full bg-emerald-400" />
            <h3 className="text-xs font-bold text-emerald-400">유지중 ({activeItems.length})</h3>
          </div>
          <div className="space-y-3">
            {activeItems.map(item => (
              <StockStrategyCard
                key={item.stock.id}
                item={item}
                editingStrategyId={editingStrategyId}
                paramEdits={paramEdits}
                savingParams={savingParams}
                onPause={handlePause}
                onActivate={handleActivate}
                onDelete={handleDelete}
                onStartEdit={startEditParams}
                onCancelEdit={() => setEditingStrategyId(null)}
                onParamChange={(k, v) => setParamEdits(prev => ({ ...prev, [k]: v }))}
                onSaveParams={handleSaveParams}
                onAddStrategy={() => openAddModal(item.stock)}
              />
            ))}
          </div>
        </div>
      )}

      {inactiveItems.length > 0 && (
        <div>
          <div className="flex items-center gap-2 mb-3">
            <div className="w-2 h-2 rounded-full bg-amber-400" />
            <h3 className="text-xs font-bold text-amber-400">비활성 ({inactiveItems.length})</h3>
          </div>
          <div className="space-y-3">
            {inactiveItems.map(item => (
              <StockStrategyCard
                key={item.stock.id}
                item={item}
                editingStrategyId={editingStrategyId}
                paramEdits={paramEdits}
                savingParams={savingParams}
                onPause={handlePause}
                onActivate={handleActivate}
                onDelete={handleDelete}
                onStartEdit={startEditParams}
                onCancelEdit={() => setEditingStrategyId(null)}
                onParamChange={(k, v) => setParamEdits(prev => ({ ...prev, [k]: v }))}
                onSaveParams={handleSaveParams}
                onAddStrategy={() => openAddModal(item.stock)}
              />
            ))}
          </div>
        </div>
      )}

      {data.length === 0 && (
        <div className="text-center py-12 text-zinc-600 text-xs">
          등록된 종목이 없습니다. 종목 관리에서 종목을 먼저 등록하세요.
        </div>
      )}

      {addModalStock && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60" onClick={() => setAddModalStock(null)}>
          <div className="bg-[#1a1b23] border border-zinc-700 rounded-xl p-6 w-96 shadow-2xl" onClick={e => e.stopPropagation()}>
            <h3 className="text-sm font-bold text-white mb-1">전략 추가</h3>
            <p className="text-[11px] text-zinc-500 mb-4">
              {addModalStock.name} ({addModalStock.ticker})
            </p>

            <div className="space-y-2 mb-4">
              {strategyTypes.map(t => (
                <label
                  key={t.strategy_type}
                  className={`flex items-center gap-3 p-3 rounded-lg border cursor-pointer transition-colors ${
                    addType === t.strategy_type
                      ? 'border-blue-500 bg-blue-500/10'
                      : 'border-zinc-700 hover:border-zinc-600'
                  }`}
                >
                  <input
                    type="radio"
                    name="addType"
                    value={t.strategy_type}
                    checked={addType === t.strategy_type}
                    onChange={() => setAddType(t.strategy_type)}
                    className="accent-blue-500"
                  />
                  <div>
                    <span className="text-xs font-bold text-white">{t.label}</span>
                    <span className="text-[10px] text-zinc-500 ml-2">{t.strategy_type}</span>
                  </div>
                </label>
              ))}
            </div>

            <div className="flex justify-end gap-2">
              <button
                onClick={() => setAddModalStock(null)}
                className="text-xs px-4 py-2 rounded-lg bg-zinc-800 text-zinc-400 hover:bg-zinc-700 transition-colors"
              >
                취소
              </button>
              <button
                onClick={handleAddStrategy}
                disabled={!addType || addingStrategy}
                className="text-xs px-4 py-2 rounded-lg bg-blue-600 text-white hover:bg-blue-500 disabled:opacity-50 transition-colors font-medium"
              >
                {addingStrategy ? '추가 중...' : '추가'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function StockStrategyCard({
  item,
  editingStrategyId,
  paramEdits,
  savingParams,
  onPause,
  onActivate,
  onDelete,
  onStartEdit,
  onCancelEdit,
  onParamChange,
  onSaveParams,
  onAddStrategy,
}: {
  item: StockWithStrategies;
  editingStrategyId: number | null;
  paramEdits: Record<string, string>;
  savingParams: boolean;
  onPause: (id: number) => void;
  onActivate: (id: number) => void;
  onDelete: (id: number) => void;
  onStartEdit: (s: Strategy) => void;
  onCancelEdit: () => void;
  onParamChange: (k: string, v: string) => void;
  onSaveParams: () => void;
  onAddStrategy: () => void;
}) {
  const { stock, strategies } = item;

  return (
    <div className={`rounded-lg border p-4 space-y-3 ${
      stock.trading_enabled
        ? 'bg-[#1a1b23] border-zinc-800'
        : 'bg-zinc-900/50 border-zinc-800/60'
    }`}>
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <span className="text-sm font-bold text-white">{stock.name}</span>
          <span className="text-[10px] text-zinc-500 font-mono">({stock.ticker})</span>
          <span className={`text-[10px] px-1.5 py-0.5 rounded font-medium ${
            stock.trading_enabled
              ? 'bg-emerald-500/15 text-emerald-400'
              : 'bg-zinc-700/50 text-zinc-500'
          }`}>
            {stock.trading_enabled ? '활성' : '비활성'}
          </span>
        </div>
        <span className="text-[11px] text-zinc-500 font-mono">{stock.allocation_pct}%</span>
      </div>

      {strategies.map(strat => (
        <StrategyRow
          key={strat.id}
          strategy={strat}
          isEditing={editingStrategyId === strat.id}
          paramEdits={paramEdits}
          savingParams={savingParams}
          onPause={() => onPause(strat.id)}
          onActivate={() => onActivate(strat.id)}
          onDelete={() => onDelete(strat.id)}
          onStartEdit={() => onStartEdit(strat)}
          onCancelEdit={onCancelEdit}
          onParamChange={onParamChange}
          onSaveParams={onSaveParams}
        />
      ))}

      <button
        onClick={onAddStrategy}
        className="w-full py-2 rounded-lg border border-dashed border-zinc-700 text-xs text-zinc-500 hover:text-zinc-300 hover:border-zinc-500 transition-colors"
      >
        + 전략 추가
      </button>
    </div>
  );
}

function StrategyRow({
  strategy,
  isEditing,
  paramEdits,
  savingParams,
  onPause,
  onActivate,
  onDelete,
  onStartEdit,
  onCancelEdit,
  onParamChange,
  onSaveParams,
}: {
  strategy: Strategy;
  isEditing: boolean;
  paramEdits: Record<string, string>;
  savingParams: boolean;
  onPause: () => void;
  onActivate: () => void;
  onDelete: () => void;
  onStartEdit: () => void;
  onCancelEdit: () => void;
  onParamChange: (k: string, v: string) => void;
  onSaveParams: () => void;
}) {
  const statusColor =
    strategy.status === 'ACTIVE'
      ? 'text-emerald-400'
      : strategy.status === 'PAUSED'
        ? 'text-amber-400'
        : 'text-zinc-500';

  const statusBg =
    strategy.status === 'ACTIVE'
      ? 'bg-emerald-500/10'
      : strategy.status === 'PAUSED'
        ? 'bg-amber-500/10'
        : 'bg-zinc-800';

  return (
    <div className="bg-[#0f1117] rounded-lg border border-zinc-800/50 p-3 space-y-2">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <span className="text-xs font-bold text-zinc-200">{strategy.name}</span>
          <span className={`text-[10px] px-1.5 py-0.5 rounded font-medium ${statusBg} ${statusColor}`}>
            {strategy.status}
          </span>
          {strategy.days_active != null && (
            <span className="text-[10px] text-zinc-600">D+{strategy.days_active}</span>
          )}
        </div>
        <div className="flex items-center gap-1.5">
          {strategy.status === 'ACTIVE' ? (
            <button
              onClick={onPause}
              className="text-[10px] px-2 py-1 rounded bg-amber-500/10 text-amber-400 hover:bg-amber-500/20 transition-colors"
            >
              일시정지
            </button>
          ) : (
            <button
              onClick={onActivate}
              className="text-[10px] px-2 py-1 rounded bg-emerald-500/10 text-emerald-400 hover:bg-emerald-500/20 transition-colors"
            >
              활성화
            </button>
          )}
          <button
            onClick={onDelete}
            className="text-[10px] px-2 py-1 rounded bg-red-500/10 text-red-400 hover:bg-red-500/20 transition-colors"
          >
            삭제
          </button>
        </div>
      </div>

      {strategy.params && !isEditing && (
        <div className="flex items-center gap-2 flex-wrap">
          {Object.entries(strategy.params).map(([k, v]) => (
            <span key={k} className="text-[10px] text-zinc-500 font-mono">
              {k}: <span className="text-zinc-400">{String(v)}</span>
            </span>
          ))}
          <button
            onClick={onStartEdit}
            className="text-[10px] px-2 py-0.5 rounded bg-zinc-800 text-zinc-400 hover:text-zinc-200 transition-colors ml-1"
          >
            편집
          </button>
        </div>
      )}

      {isEditing && (
        <div className="space-y-2 pt-1 border-t border-zinc-800">
          <div className="grid grid-cols-2 gap-2">
            {Object.entries(paramEdits).map(([k, v]) => (
              <div key={k} className="flex items-center gap-1.5">
                <label className="text-[10px] text-zinc-500 font-mono w-32 truncate flex-shrink-0">{k}</label>
                <input
                  type="text"
                  value={v}
                  onChange={e => onParamChange(k, e.target.value)}
                  className="flex-1 bg-[#1a1b23] border border-zinc-700 rounded px-2 py-1 text-[11px] text-zinc-200 font-mono focus:outline-none focus:border-blue-500"
                />
              </div>
            ))}
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={onSaveParams}
              disabled={savingParams}
              className="text-[10px] px-3 py-1 rounded bg-blue-600 text-white hover:bg-blue-500 disabled:opacity-50 transition-colors font-medium"
            >
              {savingParams ? '저장 중...' : '저장'}
            </button>
            <button
              onClick={onCancelEdit}
              className="text-[10px] px-3 py-1 rounded bg-zinc-800 text-zinc-400 hover:text-zinc-200 transition-colors"
            >
              취소
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
