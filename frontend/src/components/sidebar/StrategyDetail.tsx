import { useEffect, useState } from 'react';
import { api } from '../../api/client';
import { useStore } from '../../store';
import type { Strategy, StrategyAnalysis } from '../../types/strategy';

const PARAM_LABEL: Record<string, string> = {
  take_profit_pct: '익절 목표(%)',
  max_add_buys: '추가매수 횟수 제한',
  add_buy_drop_pct: '추가매수 하락폭(%)',
  aggressive_ratio: '공격모드 투자비율',
  defensive_ratio: '방어모드 투자비율',
  dip_buy_pct: '매수 진입 하락폭(%)',
  max_dca_count: '물타기 횟수 제한',
  hold_on_surge: '거래량 폭증 시 홀드',
  buy_qty: '1회 매수 수량(주)',
  max_position: '최대 보유 수량(주)',
  ma_short: '단기 이동평균',
  ma_long: '장기 이동평균',
  period: '기간',
  std_dev: '표준편차',
};

const PARAM_STEP: Record<string, number> = {
  take_profit_pct: 0.1,
  add_buy_drop_pct: 0.1,
  aggressive_ratio: 0.05,
  defensive_ratio: 0.05,
  dip_buy_pct: 0.1,
  std_dev: 0.1,
};

function formatParamValue(key: string, val: unknown): string {
  if (typeof val === 'boolean') return val ? 'ON' : 'OFF';
  if (typeof val === 'number') {
    if (key.includes('pct') || key.includes('ratio')) return `${val}%`;
    return String(val);
  }
  return String(val);
}

interface Props {
  strategy: Strategy;
  onRefresh: () => void;
}

export default function StrategyDetail({ strategy, onRefresh }: Props) {
  const ticker = useStore(s => s.selectedStock?.ticker);
  const [analysis, setAnalysis] = useState<StrategyAnalysis | null>(null);
  const [running, setRunning] = useState(false);
  const [editing, setEditing] = useState(false);
  const [editParams, setEditParams] = useState<Record<string, unknown>>({});
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);

  useEffect(() => {
    api.getLatestAnalysis(strategy.id)
      .then(setAnalysis)
      .catch(() => setAnalysis(null));
  }, [strategy.id]);

  useEffect(() => {
    setEditing(false);
  }, [strategy.id]);

  const handleActivate = async () => {
    await api.activateStrategy(strategy.id);
    onRefresh();
  };

  const handlePause = async () => {
    await api.pauseStrategy(strategy.id);
    onRefresh();
  };

  const handleRunAnalysis = async () => {
    setRunning(true);
    try {
      const a = await api.runAnalysis(strategy.id, ticker);
      setAnalysis(a);
    } catch {
      /* ignore */
    } finally {
      setRunning(false);
    }
  };

  const startEditing = () => {
    setEditParams({ ...(strategy.params || {}) });
    setSaveError(null);
    setEditing(true);
  };

  const cancelEditing = () => {
    setEditing(false);
    setEditParams({});
  };

  const handleParamChange = (key: string, raw: string | boolean) => {
    if (typeof raw === 'boolean') {
      setEditParams((prev) => ({ ...prev, [key]: raw }));
      return;
    }
    const num = Number(raw);
    setEditParams((prev) => ({ ...prev, [key]: isNaN(num) ? raw : num }));
  };

  const handleSave = async () => {
    setSaving(true);
    setSaveError(null);
    try {
      await api.updateStrategy(strategy.id, { params: editParams });
      setEditing(false);
      onRefresh();
    } catch {
      setSaveError('저장 실패. 다시 시도해주세요.');
    } finally {
      setSaving(false);
    }
  };

  const hasChanges = () => {
    if (!strategy.params) return Object.keys(editParams).length > 0;
    return JSON.stringify(strategy.params) !== JSON.stringify(editParams);
  };

  return (
    <div className="p-3 space-y-3">
      <div>
        <h3 className="text-sm font-semibold text-zinc-100">{strategy.name}</h3>
        {strategy.description && (
          <p className="text-xs text-zinc-400 mt-1">{strategy.description}</p>
        )}
      </div>

      {strategy.params && Object.keys(strategy.params).length > 0 && (
        <div className="bg-zinc-800/50 rounded-lg p-2">
          <div className="flex items-center justify-between mb-1">
            <span className="text-[11px] text-zinc-500">파라미터</span>
            {!editing && (
              <button
                onClick={startEditing}
                className="text-[10px] text-blue-400 hover:text-blue-300 transition-colors"
              >
                편집
              </button>
            )}
          </div>

          {editing ? (
            <div className="space-y-1.5">
              {Object.entries(editParams).map(([key, val]) => (
                <div key={key} className="flex items-center justify-between gap-2">
                  <span className="text-xs text-zinc-400 shrink-0">{PARAM_LABEL[key] || key}</span>
                  {typeof val === 'boolean' ? (
                    <button
                      onClick={() => handleParamChange(key, !val)}
                      className={`text-[11px] px-2 py-0.5 rounded ${
                        val
                          ? 'bg-green-500/20 text-green-400'
                          : 'bg-zinc-700/50 text-zinc-500'
                      }`}
                    >
                      {val ? 'ON' : 'OFF'}
                    </button>
                  ) : (
                    <input
                      type="number"
                      step={PARAM_STEP[key] || 1}
                      value={String(val)}
                      onChange={(e) => handleParamChange(key, e.target.value)}
                      className="w-20 bg-[#0f1117] border border-zinc-700 rounded px-2 py-0.5 text-xs text-zinc-200 text-right focus:outline-none focus:border-blue-500"
                    />
                  )}
                </div>
              ))}
              {saveError && (
                <div className="text-[10px] text-red-400 bg-red-500/10 rounded px-2 py-1">
                  {saveError}
                </div>
              )}
              <div className="flex gap-1.5 pt-1">
                <button
                  onClick={handleSave}
                  disabled={saving || !hasChanges()}
                  className="flex-1 px-2 py-1 text-[11px] font-medium rounded bg-blue-600/20 text-blue-400 hover:bg-blue-600/30 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
                >
                  {saving ? '저장중...' : '저장'}
                </button>
                <button
                  onClick={cancelEditing}
                  className="flex-1 px-2 py-1 text-[11px] font-medium rounded bg-zinc-700/30 text-zinc-400 hover:bg-zinc-700/50 transition-colors"
                >
                  취소
                </button>
              </div>
            </div>
          ) : (
            <div className="space-y-0.5">
              {Object.entries(strategy.params).map(([key, val]) => (
                <div key={key} className="flex justify-between text-xs">
                  <span className="text-zinc-400">{PARAM_LABEL[key] || key}</span>
                  <span className="text-zinc-300">{formatParamValue(key, val)}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      <div className="flex gap-2">
        {strategy.status !== 'ACTIVE' && (
          <button
            onClick={handleActivate}
            className="flex-1 px-3 py-1.5 text-xs font-medium rounded-lg bg-green-600/20 text-green-400 hover:bg-green-600/30 transition-colors"
          >
            활성화
          </button>
        )}
        {strategy.status === 'ACTIVE' && (
          <button
            onClick={handlePause}
            className="flex-1 px-3 py-1.5 text-xs font-medium rounded-lg bg-yellow-600/20 text-yellow-400 hover:bg-yellow-600/30 transition-colors"
          >
            일시정지
          </button>
        )}
        <button
          onClick={handleRunAnalysis}
          disabled={running}
          className="flex-1 px-3 py-1.5 text-xs font-medium rounded-lg bg-blue-600/20 text-blue-400 hover:bg-blue-600/30 transition-colors disabled:opacity-50"
        >
          {running ? '분석중...' : '분석 실행'}
        </button>
      </div>

      {analysis && (
        <div className="bg-zinc-800/50 rounded-lg p-2">
          <div className="flex items-center justify-between mb-1">
            <span className="text-[11px] text-zinc-500">최신 분석</span>
            <span className={`text-[10px] px-1.5 py-0.5 rounded ${
              analysis.status === 'COMPLETED'
                ? 'bg-green-500/20 text-green-400'
                : analysis.status === 'FAILED'
                ? 'bg-red-500/20 text-red-400'
                : 'bg-yellow-500/20 text-yellow-400'
            }`}>
              {analysis.status}
            </span>
          </div>
          {analysis.summary && (
            <p className="text-xs text-zinc-300 leading-relaxed">{analysis.summary}</p>
          )}
          {analysis.error_message && (
            <p className="text-xs text-red-400 mt-1">{analysis.error_message}</p>
          )}
          <div className="text-[10px] text-zinc-600 mt-1">
            {new Date(analysis.created_at).toLocaleString('ko-KR')}
          </div>
        </div>
      )}
    </div>
  );
}
