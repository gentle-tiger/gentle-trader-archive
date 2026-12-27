import { useState } from 'react';
import { api } from '../../api/client';
import type { BacktestResult } from '../../types';

export default function BacktestPanel() {
  const [params, setParams] = useState({
    name: 'SK하이닉스 MA 전략',
    ticker: '000660',
    start_date: '2022-01-01',
    end_date: '2024-12-31',
    ma_short: 5,
    ma_long: 20,
    take_profit_pct: 3.0,
    initial_capital: 10000000,
  });

  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<BacktestResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleRunBacktest = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.createBacktest(params) as BacktestResult;
      setResult(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Backtest failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="bg-[#1a1b23] rounded-xl border border-zinc-800 p-5">
        <h3 className="text-sm font-medium text-zinc-300 mb-4">Backtest Parameters</h3>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <div>
            <label className="text-xs text-zinc-500 block mb-1">Name</label>
            <input
              type="text"
              value={params.name}
              onChange={(e) => setParams({ ...params, name: e.target.value })}
              className="w-full bg-[#0f1117] border border-zinc-700 rounded px-3 py-1.5 text-sm text-white"
            />
          </div>
          <div>
            <label className="text-xs text-zinc-500 block mb-1">Start Date</label>
            <input
              type="date"
              value={params.start_date}
              onChange={(e) => setParams({ ...params, start_date: e.target.value })}
              className="w-full bg-[#0f1117] border border-zinc-700 rounded px-3 py-1.5 text-sm text-white"
            />
          </div>
          <div>
            <label className="text-xs text-zinc-500 block mb-1">End Date</label>
            <input
              type="date"
              value={params.end_date}
              onChange={(e) => setParams({ ...params, end_date: e.target.value })}
              className="w-full bg-[#0f1117] border border-zinc-700 rounded px-3 py-1.5 text-sm text-white"
            />
          </div>
          <div>
            <label className="text-xs text-zinc-500 block mb-1">Initial Capital</label>
            <input
              type="number"
              value={params.initial_capital}
              onChange={(e) => setParams({ ...params, initial_capital: Number(e.target.value) })}
              className="w-full bg-[#0f1117] border border-zinc-700 rounded px-3 py-1.5 text-sm text-white"
            />
          </div>
          <div>
            <label className="text-xs text-zinc-500 block mb-1">MA Short</label>
            <input
              type="number"
              value={params.ma_short}
              onChange={(e) => setParams({ ...params, ma_short: Number(e.target.value) })}
              className="w-full bg-[#0f1117] border border-zinc-700 rounded px-3 py-1.5 text-sm text-white"
            />
          </div>
          <div>
            <label className="text-xs text-zinc-500 block mb-1">MA Long</label>
            <input
              type="number"
              value={params.ma_long}
              onChange={(e) => setParams({ ...params, ma_long: Number(e.target.value) })}
              className="w-full bg-[#0f1117] border border-zinc-700 rounded px-3 py-1.5 text-sm text-white"
            />
          </div>
          <div>
            <label className="text-xs text-zinc-500 block mb-1">Take Profit %</label>
            <input
              type="number"
              step="0.1"
              value={params.take_profit_pct}
              onChange={(e) => setParams({ ...params, take_profit_pct: Number(e.target.value) })}
              className="w-full bg-[#0f1117] border border-zinc-700 rounded px-3 py-1.5 text-sm text-white"
            />
          </div>
          <div className="flex items-end">
            <button
              onClick={handleRunBacktest}
              disabled={loading}
              className="w-full bg-[#2563eb] hover:bg-[#1d4ed8] disabled:opacity-50 disabled:cursor-not-allowed text-white rounded px-4 py-1.5 text-sm font-medium transition-colors flex items-center justify-center gap-2"
            >
              {loading && (
                <svg className="animate-spin h-4 w-4" viewBox="0 0 24 24" fill="none">
                  <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                  <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
                </svg>
              )}
              {loading ? 'Running...' : 'Run Backtest'}
            </button>
          </div>
        </div>
      </div>

      {error && (
        <div className="bg-red-900/20 border border-red-800 rounded-xl p-4 text-red-400 text-sm">
          {error}
        </div>
      )}

      <div className="bg-[#1a1b23] rounded-xl border border-zinc-800 p-5">
        <h3 className="text-sm font-medium text-zinc-300 mb-4">Results</h3>
        {(() => {
          const r = result?.results;
          const metrics = r
            ? [
                { label: 'Total Return', value: `${r.total_return_pct >= 0 ? '+' : ''}${r.total_return_pct.toFixed(1)}%`, color: r.total_return_pct >= 0 ? 'text-green-400' : 'text-red-400' },
                { label: 'MDD', value: `${r.max_drawdown_pct.toFixed(1)}%`, color: 'text-red-400' },
                { label: 'Win Rate', value: `${r.win_rate.toFixed(1)}%`, color: 'text-white' },
                { label: 'Sharpe', value: r.sharpe_ratio.toFixed(2), color: 'text-white' },
                { label: 'Trades', value: String(r.total_trades), color: 'text-white' },
              ]
            : [
                { label: 'Total Return', value: '--', color: 'text-zinc-600' },
                { label: 'MDD', value: '--', color: 'text-zinc-600' },
                { label: 'Win Rate', value: '--', color: 'text-zinc-600' },
                { label: 'Sharpe', value: '--', color: 'text-zinc-600' },
                { label: 'Trades', value: '--', color: 'text-zinc-600' },
              ];

          return (
            <div className="grid grid-cols-2 md:grid-cols-5 gap-4 text-center">
              {metrics.map((m) => (
                <div key={m.label} className="bg-[#0f1117] rounded-lg p-3">
                  <div className="text-xs text-zinc-500 mb-1">{m.label}</div>
                  <div className={`text-lg font-bold ${m.color}`}>{m.value}</div>
                </div>
              ))}
            </div>
          );
        })()}
        <div className="mt-4 h-48 bg-[#0f1117] rounded-lg flex items-center justify-center text-zinc-600 text-sm">
          {loading
            ? 'Running backtest...'
            : result?.results
              ? 'Equity Curve Chart'
              : 'Run a backtest to see results'}
        </div>
      </div>
    </div>
  );
}
