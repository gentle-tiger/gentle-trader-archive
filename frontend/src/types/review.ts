export interface EvalTimelineEntry {
  time: string | null;
  strategy: string;
  signal: 'BUY' | 'SELL' | 'HOLD';
  reason: string | null;
  price: number;
  position_qty: number;
  pnl_pct: number | null;
  available_cash: number | null;
  volume_surge: boolean | null;
  mtf_summary: {
    daily_above_ma20: boolean | null;
    weekly_above_ma20: boolean | null;
    '60m_above_ma20': boolean | null;
    '5m_above_ma5': boolean | null;
    '1m_above_ma5': boolean | null;
  } | null;
  metadata: Record<string, unknown> | null;
}

export interface ReviewTrade {
  id: number;
  type: 'BUY' | 'SELL';
  price: number;
  quantity: number;
  commission: number;
  tax: number;
  pnl: number;
  time: string | null;
}

export interface ReviewInsight {
  id: number;
  type: string;
  title: string;
  description: string | null;
  hypothesis: string | null;
  gap_amount: number | null;
  confidence: number;
  validation_status: string;
  ideal_scenario: {
    entry_price: number;
    exit_price: number;
    qty: number;
    pnl: number;
    reasoning: string;
  } | null;
  expected_outcome: {
    param_name: string;
    old_value: number;
    new_value: number;
    expected_pnl_diff: number;
  } | null;
}

export interface TfEventDetail {
  time: string;
  trigger_tf: string;
  event_type: string;
  event_subtype: string | null;
  price: number;
  ma_short_val: number | null;
  ma_long_val: number | null;
  price_vs_ma_short_pct: number | null;
  break_count: number;
  hold_count: number;
}

export interface StrategyParam {
  id: number;
  name: string;
  strategy_type: string;
  params: Record<string, unknown>;
  status: string;
}

export interface DailyReviewResponse {
  date: string;
  mode: string;
  data_source: 'eval_logs' | 'tf_breakdown_events' | 'none';
  summary: {
    total_evals: number;
    signal_counts: Record<string, number>;
    total_trades: number;
    buy_count: number;
    sell_count: number;
    total_pnl: number;
    total_commission: number;
    total_tax: number;
    net_profit: number;
    price_open: number;
    price_close: number;
    price_high: number;
    price_low: number;
    insight_count: number;
    tf_event_count: number;
  };
  eval_timeline: EvalTimelineEntry[];
  trades: ReviewTrade[];
  insights: ReviewInsight[];
  tf_events: TfEventDetail[];
  strategy_params: StrategyParam[];
}

export interface ReviewDateEntry {
  date: string;
  eval_count: number;
  tf_event_count?: number;
  tickers?: { ticker: string; name: string }[];
}
