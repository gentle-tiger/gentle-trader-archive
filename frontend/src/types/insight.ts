export interface StrategyInsight {
  id: number;
  ticker: string;
  mode: string;
  trade_date: string;
  insight_type: 'MISSED_BUY' | 'EARLY_EXIT' | 'LATE_ENTRY' | 'GOOD_CALL' | 'PARAM_TUNE' | 'FEEDBACK';
  title: string;
  description: string | null;
  day_summary: {
    open: number;
    high: number;
    low: number;
    close: number;
    volume: number;
    range_pct: number;
  } | null;
  actual_trades: { type: string; price: number; qty: number; time: string; pnl: number }[] | null;
  ideal_scenario: {
    entry_price: number;
    exit_price: number;
    qty: number;
    pnl: number;
    reasoning: string;
  } | null;
  gap_amount: number | null;
  hypothesis: string | null;
  expected_outcome: {
    param_name: string;
    old_value: number;
    new_value: number;
    expected_pnl_diff: number;
  } | null;
  validation_status: 'PENDING' | 'OBSERVING' | 'VALIDATED' | 'INVALIDATED' | 'REVERTED';
  validation_result: Record<string, unknown> | null;
  validated_at: string | null;
  validate_after: string | null;
  ai_review: string | null;
  ai_review_at: string | null;
  conclusion: string | null;
  conclusion_at: string | null;
  confidence: number;
  created_at: string;
}

export interface StrategyInsightListResponse {
  total: number;
  items: StrategyInsight[];
}

export interface InsightSummaryResponse {
  total: number;
  validated: number;
  invalidated: number;
  observing: number;
  reverted: number;
  pending: number;
  hit_rate: number;
  avg_gap: number;
  type_distribution: Record<string, number>;
}
