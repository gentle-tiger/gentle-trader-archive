export interface Strategy {
  id: number;
  stock_id: number | null;
  name: string;
  description: string;
  mode: 'REAL' | 'MOCK';
  status: 'NEW' | 'ACTIVE' | 'PAUSED';
  strategy_type: string;
  params: Record<string, unknown> | null;
  activated_at: string | null;
  days_active: number | null;
  created_at: string;
  updated_at: string;
}

export interface StrategyListResponse {
  total: number;
  items: Strategy[];
}

export interface StrategyCreate {
  name: string;
  description?: string;
  mode: 'REAL' | 'MOCK';
  strategy_type: string;
  params?: Record<string, unknown>;
  stock_id?: number;
}

export interface StrategyTypeInfo {
  strategy_type: string;
  label: string;
  default_params: Record<string, unknown>;
}

export interface StockWithStrategies {
  stock: {
    id: number;
    ticker: string;
    name: string;
    trading_enabled: boolean;
    allocation_pct: number;
  };
  strategies: Strategy[];
}

export interface StrategyAnalysis {
  id: number;
  strategy_id: number;
  analysis_type: string;
  timeframe: string;
  ticker: string;
  data: Record<string, unknown> | null;
  summary: string | null;
  status: 'PENDING' | 'RUNNING' | 'COMPLETED' | 'FAILED';
  error_message: string | null;
  created_at: string;
  completed_at: string | null;
}

export interface StrategyAnalysisListResponse {
  total: number;
  items: StrategyAnalysis[];
}
