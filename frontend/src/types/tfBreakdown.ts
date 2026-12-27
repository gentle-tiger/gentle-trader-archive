export interface TfStatusEntry {
  status: string;       // BREAK / HOLD / RECOVER
  ma_short: number | null;
  ma_long: number | null;
  close: number;
}

export interface TfBreakdownEvent {
  id: number;
  ticker: string;
  mode: string;
  source: string;
  trigger_tf: string;
  event_type: string;
  event_subtype: string | null;
  price: number;
  ma_short_val: number | null;
  ma_long_val: number | null;
  price_vs_ma_short_pct: number | null;
  price_vs_ma_long_pct: number | null;
  tf_status_json: Record<string, TfStatusEntry> | null;
  bounce_tf: string | null;
  break_count: number;
  hold_count: number;
  memo: string | null;
  event_at: string | null;
  created_at: string;
}

export interface TfBreakdownEventListResponse {
  total: number;
  items: TfBreakdownEvent[];
}
