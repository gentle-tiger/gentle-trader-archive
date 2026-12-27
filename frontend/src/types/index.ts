export interface Stock {
  id: number;
  ticker: string;
  name: string;
  market: string;
  is_active: boolean;
}

export interface Candle {
  open_time: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

export interface Position {
  id: number;
  stock_id: number;
  mode: string;
  quantity: number;
  avg_price: number;
  add_buy_count: number;
  unrealized_pnl: number;
}

export interface Order {
  id: number;
  stock_id: number;
  mode: string;
  order_type: string;
  price: number;
  quantity: number;
  filled_quantity: number;
  status: string;
  kis_order_no: string | null;
  idempotency_key: string;
  created_at: string;
}

export interface Trade {
  id: number;
  order_id: number;
  stock_id: number;
  mode: string;
  trade_type: string;
  price: number;
  quantity: number;
  commission: number;
  tax: number;
  realized_pnl: number;
  executed_at: string;
}

export interface TradingStatus {
  is_running: boolean;
  mode: string;
  uptime_seconds: number | null;
  last_signal: string | null;
  current_price: number | null;
}

export interface BacktestResult {
  id: number;
  name: string;
  params: Record<string, unknown>;
  results: {
    initial_capital: number;
    final_capital: number;
    total_return_pct: number;
    max_drawdown_pct: number;
    total_trades: number;
    win_trades: number;
    lose_trades: number;
    win_rate: number;
    sharpe_ratio: number;
    equity_curve: number[];
  } | null;
  status: string;
  created_at: string;
}

export interface LogEntry {
  id: number;
  level: string;
  module: string;
  message: string;
  extra: Record<string, unknown> | null;
  created_at: string;
}

export interface WSMessage {
  event: string;
  data: unknown;
  channel?: string;
}

export interface Holding {
  ticker: string;
  name: string;
  quantity: number;
  avg_price: number;
  current_price: number;
  pnl: number;
  pnl_pct: number;
  sell_order_qty?: number;
}

export interface Balance {
  total_eval: number;
  available_cash: number;
  total_pnl: number;
  stocks_eval: number;
  holdings: Holding[];
}

export interface Settings {
  [key: string]: string;
}
