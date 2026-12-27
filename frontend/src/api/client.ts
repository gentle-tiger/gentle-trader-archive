const BASE = '/api/v1';

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const headers: Record<string, string> = {};
  if (options?.body) headers['Content-Type'] = 'application/json';
  const res = await fetch(`${BASE}${path}`, {
    headers,
    ...options,
  });
  if (!res.ok) throw new Error(`API ${res.status}: ${res.statusText}`);
  return res.json();
}

export const api = {
  getStocks: () => request<{ id: number; ticker: string; name: string; market: string; is_active: boolean; trading_enabled: boolean }[]>('/stocks'),
  getTradingStocks: () => request<{ id: number; ticker: string; name: string; market: string; is_active: boolean; trading_enabled: boolean }[]>('/stocks/trading'),
  createStock: (ticker: string, name: string) =>
    request('/stocks', { method: 'POST', body: JSON.stringify({ ticker, name }) }),
  toggleTrading: (stockId: number, enabled: boolean) =>
    request<{ id: number; ticker: string; name: string; trading_enabled: boolean }>(`/stocks/${stockId}/trading`, {
      method: 'PATCH', body: JSON.stringify({ trading_enabled: enabled }),
    }),
  updateAllocation: (stockId: number, allocationPct: number) =>
    request<{ id: number; ticker: string; name: string; allocation_pct: number }>(`/stocks/${stockId}/allocation`, {
      method: 'PATCH', body: JSON.stringify({ allocation_pct: allocationPct }),
    }),

  getCandles: (ticker: string, timeframe: string, limit = 500) =>
    request<unknown[]>(`/candles/${ticker}/${timeframe}?limit=${limit}`),

  getPrice: (ticker: string) =>
    request<{ ticker: string; price: number; change: number; change_pct: number; volume: number; high: number; low: number; open: number }>(`/market/price/${ticker}`),
  getMarketCandles: (ticker: string, period = 'D', startDate = '', endDate = '') => {
    const params = new URLSearchParams({ period });
    if (startDate) params.set('start_date', startDate);
    if (endDate) params.set('end_date', endDate);
    return request<{ open_time: string; open: number; high: number; low: number; close: number; volume: number }[]>(`/market/candles/${ticker}?${params}`);
  },
  getMinuteCandles: (ticker: string, timeUnit = '1') =>
    request<{ open_time: string; open: number; high: number; low: number; close: number; volume: number }[]>(`/market/minute-candles/${ticker}?time_unit=${timeUnit}`),

  getBalance: () => request<import('../types').Balance>('/balance'),

  getPositions: () => request<unknown[]>('/positions'),

  getOrders: (limit = 100, ticker?: string) => {
    const p = new URLSearchParams({ limit: String(limit) });
    if (ticker) p.set('ticker', ticker);
    return request<unknown[]>(`/orders?${p}`);
  },

  getTrades: (limit = 100, ticker?: string) => {
    const p = new URLSearchParams({ limit: String(limit) });
    if (ticker) p.set('ticker', ticker);
    return request<unknown[]>(`/trades?${p}`);
  },
  getTradeSummary: (ticker?: string) => {
    const p = new URLSearchParams();
    if (ticker) p.set('ticker', ticker);
    const qs = p.toString();
    return request<unknown>(`/trades/summary${qs ? `?${qs}` : ''}`);
  },
  getDailyPnl: (limit = 90, ticker?: string) => {
    const p = new URLSearchParams({ limit: String(limit) });
    if (ticker) p.set('ticker', ticker);
    return request<{
      daily: { date: string; trades: number; pnl: number; commission: number; tax: number; volume: number }[];
      cumulative_pnl: number;
      cumulative_commission: number;
      cumulative_tax: number;
      net_profit: number;
    }>(`/trades/daily-pnl?${p}`);
  },

  getBacktests: () => request<unknown[]>('/backtests'),
  createBacktest: (params: unknown) =>
    request('/backtests', { method: 'POST', body: JSON.stringify(params) }),
  deleteBacktest: (id: number) =>
    request(`/backtests/${id}`, { method: 'DELETE' }),

  getSettings: () => request<{ settings: Record<string, string> }>('/settings'),
  updateSettings: (settings: Record<string, string>) =>
    request('/settings', { method: 'PUT', body: JSON.stringify({ settings }) }),

  getTradingStatus: () => request<unknown>('/trading/status'),
  startTrading: () => request('/trading/start', { method: 'POST' }),
  stopTrading: () => request('/trading/stop', { method: 'POST' }),
  switchMode: (mode: string) =>
    request('/trading/mode', { method: 'POST', body: JSON.stringify({ mode }) }),

  getApiLogs: (limit = 100, success?: boolean, category?: string) => {
    const params = new URLSearchParams({ limit: String(limit) });
    if (success !== undefined) params.set('success', String(success));
    if (category) params.set('category', category);
    return request<{
      id: number; method: string; path: string; tr_id: string | null;
      status_code: number; success: boolean; duration_ms: number;
      summary: string; error_msg: string | null; category: string;
      created_at: string;
    }[]>(`/api-logs?${params}`);
  },
  clearApiLogs: () => request('/api-logs', { method: 'DELETE' }),

  getTfBreakdownEvents: (limit = 100, source?: string, eventType?: string, ticker?: string) => {
    const params = new URLSearchParams({ limit: String(limit) });
    if (source) params.set('source', source);
    if (eventType) params.set('event_type', eventType);
    if (ticker) params.set('ticker', ticker);
    return request<import('../types/tfBreakdown').TfBreakdownEventListResponse>(`/tf-breakdown?${params}`);
  },

  getLogs: (level?: string, limit = 200) => {
    const params = new URLSearchParams({ limit: String(limit) });
    if (level) params.set('level', level);
    return request<unknown[]>(`/logs?${params}`);
  },

  getStrategyTypes: () =>
    request<{ types: import('../types/strategy').StrategyTypeInfo[] }>('/strategies/types'),
  registerStock: (stockId: number, strategyType: string, mode = 'REAL') =>
    request<{ ok: boolean; stock_id: number; strategy_id: number; strategy_name: string }>(
      `/stocks/${stockId}/register`, {
        method: 'POST', body: JSON.stringify({ strategy_type: strategyType, mode }),
      }),
  getStocksWithStrategies: () =>
    request<{ items: import('../types/strategy').StockWithStrategies[] }>('/stocks/with-strategies'),

  getStrategies: (mode?: string, status?: string) => {
    const params = new URLSearchParams();
    if (mode) params.set('mode', mode);
    if (status) params.set('status', status);
    const qs = params.toString();
    return request<import('../types/strategy').StrategyListResponse>(`/strategies${qs ? `?${qs}` : ''}`);
  },
  createStrategy: (body: import('../types/strategy').StrategyCreate) =>
    request<import('../types/strategy').Strategy>('/strategies', {
      method: 'POST', body: JSON.stringify(body),
    }),
  getStrategy: (id: number) =>
    request<import('../types/strategy').Strategy>(`/strategies/${id}`),
  updateStrategy: (id: number, body: Record<string, unknown>) =>
    request<import('../types/strategy').Strategy>(`/strategies/${id}`, {
      method: 'PUT', body: JSON.stringify(body),
    }),
  activateStrategy: (id: number) =>
    request<import('../types/strategy').Strategy>(`/strategies/${id}/activate`, { method: 'POST' }),
  pauseStrategy: (id: number) =>
    request<import('../types/strategy').Strategy>(`/strategies/${id}/pause`, { method: 'POST' }),
  deleteStrategy: (id: number) =>
    request(`/strategies/${id}`, { method: 'DELETE' }),

  runAnalysis: (strategyId: number, ticker = '000660') =>
    request<import('../types/strategy').StrategyAnalysis>(
      `/strategies/${strategyId}/analyses/run?ticker=${ticker}`, { method: 'POST' }
    ),
  getAnalyses: (strategyId: number, limit = 50) =>
    request<import('../types/strategy').StrategyAnalysisListResponse>(
      `/strategies/${strategyId}/analyses?limit=${limit}`
    ),
  getLatestAnalysis: (strategyId: number) =>
    request<import('../types/strategy').StrategyAnalysis>(
      `/strategies/${strategyId}/analyses/latest`
    ),

  createInsight: (body: {
    ticker: string; trade_date: string; insight_type: string; title: string;
    description?: string; hypothesis?: string; expected_outcome?: Record<string, unknown>;
    gap_amount?: number; confidence?: number; validation_status?: string;
    validate_after?: string;
  }) => request<import('../types/insight').StrategyInsight>('/insights', {
    method: 'POST', body: JSON.stringify(body),
  }),
  updateInsight: (id: number, body: Record<string, unknown>) =>
    request<import('../types/insight').StrategyInsight>(`/insights/${id}`, {
      method: 'PATCH', body: JSON.stringify(body),
    }),
  getInsights: (params?: { mode?: string; type?: string; exclude_type?: string; ticker?: string; status?: string; limit?: number; offset?: number }) => {
    const p = new URLSearchParams();
    if (params?.mode) p.set('mode', params.mode);
    if (params?.type) p.set('type', params.type);
    if (params?.exclude_type) p.set('exclude_type', params.exclude_type);
    if (params?.ticker) p.set('ticker', params.ticker);
    if (params?.status) p.set('status', params.status);
    if (params?.limit) p.set('limit', String(params.limit));
    if (params?.offset) p.set('offset', String(params.offset));
    const qs = p.toString();
    return request<import('../types/insight').StrategyInsightListResponse>(`/insights${qs ? `?${qs}` : ''}`);
  },
  getInsightSummary: (mode?: string) => {
    const p = new URLSearchParams();
    if (mode) p.set('mode', mode);
    const qs = p.toString();
    return request<import('../types/insight').InsightSummaryResponse>(`/insights/summary${qs ? `?${qs}` : ''}`);
  },
  triggerInsightGeneration: (tradeDate?: string) => {
    const p = new URLSearchParams();
    if (tradeDate) p.set('trade_date', tradeDate);
    const qs = p.toString();
    return request<{ status: string; trade_date: string }>(`/insights/generate${qs ? `?${qs}` : ''}`, { method: 'POST' });
  },
  triggerInsightValidation: () =>
    request<{ status: string }>('/insights/validate', { method: 'POST' }),

  getDailyReview: (date?: string, ticker?: string) => {
    const p = new URLSearchParams();
    if (date) p.set('date', date);
    if (ticker) p.set('ticker', ticker);
    const qs = p.toString();
    return request<import('../types/review').DailyReviewResponse>(`/review${qs ? `?${qs}` : ''}`);
  },
  getReviewDates: (limit = 30, ticker?: string) => {
    const p = new URLSearchParams({ limit: String(limit) });
    if (ticker) p.set('ticker', ticker);
    return request<{ dates: import('../types/review').ReviewDateEntry[] }>(`/review/dates?${p}`);
  },
  getReviewDone: () =>
    request<{ dates: string[] }>('/review/done'),
  setReviewDone: (date: string, done: boolean) =>
    request<{ date: string; done: boolean; dates: string[] }>(`/review/done/${date}`, {
      method: 'PUT', body: JSON.stringify({ done }),
    }),

  getHealth: () => request<unknown>('/health'),

  seedSectorStocks: () =>
    request<{ status: string; upserted: number; total: number }>('/sector/seed', { method: 'POST' }),
  getSectorStocks: (category?: string) => {
    const p = new URLSearchParams();
    if (category) p.set('category', category);
    const qs = p.toString();
    return request<{ category: string; label: string; stocks: { id: number; ticker: string; name: string; market: string; category: string }[] }[]>(`/sector/stocks${qs ? `?${qs}` : ''}`);
  },
  getSectorPrices: () =>
    request<{ prices: Record<string, { ticker: string; price: number; change: number; change_pct: number; volume: number; high: number; low: number; open: number }>; cached: boolean }>('/sector/prices'),
  getSectorCandles: (ticker: string, timeframe = 'D', limit = 200) =>
    request<{ open_time: string; open: number; high: number; low: number; close: number; volume: number }[]>(`/sector/candles/${ticker}?timeframe=${timeframe}&limit=${limit}`),
  getSectorCandlesBatch: (timeframe = 'D', limit = 200) =>
    request<Record<string, { open_time: string; open: number; high: number; low: number; close: number; volume: number }[]>>(`/sector/candles/batch?timeframe=${timeframe}&limit=${limit}`),
  getSectorSignals: () =>
    request<{
      ma_proximity: { ticker: string; name: string; category: string; price: number; ma_gaps: { period: number; ma: number; gap_pct: number }[]; close_count: number; min_gap: number }[];
      support_strength: { ticker: string; name: string; category: string; score: number; support_price: number; test_count: number; avg_bounce_pct: number }[];
    }>('/sector/signals'),
  collectSectorCandles: (days = 365) =>
    request<{ status: string; message: string }>(`/sector/collect?days=${days}`, { method: 'POST' }),
};
