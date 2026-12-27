import { create } from 'zustand';
import type {
  TradingStatus,
  Position,
  Order,
  Trade,
  LogEntry,
  Candle,
  BacktestResult,
  Settings,
} from '../types';
import type { Strategy } from '../types/strategy';

export interface StockInfo {
  id: number;
  ticker: string;
  name: string;
  trading_enabled: boolean;
}

interface AppState {
  tradingStatus: TradingStatus;
  currentPrice: number | null;
  priceChange: number;
  priceChangePct: number;
  volume: number;

  stocks: StockInfo[];
  selectedStock: StockInfo | null;

  positions: Position[];
  orders: Order[];
  trades: Trade[];
  candles: Candle[];
  logs: LogEntry[];
  backtests: BacktestResult[];
  settings: Settings;

  strategies: Strategy[];
  selectedStrategy: Strategy | null;
  sidebarOpen: boolean;

  lastSignal: {
    type: string;
    price: number;
    ticker: string;
    strategy: string;
    reason: string;
    timestamp: string;
  } | null;

  orderFlowEvents: {
    timestamp: string;
    stage: string;       // PREPARING | SUBMITTED | CONFIRMING | FILLED | PENDING | REJECTED | ERROR
    order_type: string;
    detail: string;
    price: number;
    quantity: number;
    strategy: string;
    ticker: string;
    order_id: number | null;
  }[];

  strategyEvals: {
    timestamp: string;
    strategy: string;
    ticker: string;
    signal: string;
    reason: string;
    price: number;
    position_qty: number;
    pnl_pct: number | null;
    available_cash: number;
    volume_surge: boolean;
    mtf_summary: {
      daily_above_ma20: boolean | null;
      weekly_above_ma20: boolean | null;
      '60m_above_ma20': boolean | null;
      '5m_above_ma5': boolean | null;
      '1m_above_ma5': boolean | null;
    };
    metadata: Record<string, unknown>;
  }[];

  activeTab: string;
  wsConnected: boolean;

  setTradingStatus: (status: TradingStatus) => void;
  setPrice: (price: number, change: number, changePct: number, volume: number) => void;
  setPositions: (positions: Position[]) => void;
  setOrders: (orders: Order[]) => void;
  setTrades: (trades: Trade[]) => void;
  setCandles: (candles: Candle[]) => void;
  addLog: (log: LogEntry) => void;
  setLogs: (logs: LogEntry[]) => void;
  setBacktests: (backtests: BacktestResult[]) => void;
  setSettings: (settings: Settings) => void;
  setActiveTab: (tab: string) => void;
  setWsConnected: (connected: boolean) => void;
  setLastSignal: (signal: AppState['lastSignal']) => void;
  addStrategyEval: (eval_: AppState['strategyEvals'][0]) => void;
  addOrderFlow: (event: AppState['orderFlowEvents'][0]) => void;
  setStrategies: (strategies: Strategy[]) => void;
  setSelectedStrategy: (strategy: Strategy | null) => void;
  toggleSidebar: () => void;
  setStocks: (stocks: StockInfo[]) => void;
  setSelectedStock: (stock: StockInfo | null) => void;
}

export const useStore = create<AppState>((set) => ({
  tradingStatus: {
    is_running: false,
    mode: 'REAL',
    uptime_seconds: null,
    last_signal: null,
    current_price: null,
  },
  currentPrice: null,
  priceChange: 0,
  priceChangePct: 0,
  volume: 0,
  positions: [],
  orders: [],
  trades: [],
  candles: [],
  logs: [],
  backtests: [],
  settings: {},
  lastSignal: null,
  orderFlowEvents: [],
  strategyEvals: [],
  stocks: [],
  selectedStock: null,
  strategies: [],
  selectedStrategy: null,
  sidebarOpen: false,
  activeTab: localStorage.getItem('gt_active_tab') || 'stock-005930',
  wsConnected: false,

  setTradingStatus: (status) => set({ tradingStatus: status }),
  setPrice: (price, change, changePct, volume) =>
    set({ currentPrice: price, priceChange: change, priceChangePct: changePct, volume }),
  setPositions: (positions) => set({ positions }),
  setOrders: (orders) => set({ orders }),
  setTrades: (trades) => set({ trades }),
  setCandles: (candles) => set({ candles }),
  addLog: (log) => set((state) => ({ logs: [log, ...state.logs].slice(0, 500) })),
  setLogs: (logs) => set({ logs }),
  setBacktests: (backtests) => set({ backtests }),
  setSettings: (settings) => set({ settings }),
  setActiveTab: (tab) => {
    localStorage.setItem('gt_active_tab', tab);
    set({ activeTab: tab });
  },
  setWsConnected: (connected) => set({ wsConnected: connected }),
  setLastSignal: (signal) => set({ lastSignal: signal }),
  addStrategyEval: (eval_) =>
    set((state) => ({ strategyEvals: [eval_, ...state.strategyEvals].slice(0, 200) })),
  addOrderFlow: (event) =>
    set((state) => ({ orderFlowEvents: [event, ...state.orderFlowEvents].slice(0, 50) })),
  setStrategies: (strategies) => set({ strategies }),
  setSelectedStrategy: (strategy) => set({ selectedStrategy: strategy }),
  toggleSidebar: () => set((state) => ({ sidebarOpen: !state.sidebarOpen })),
  setStocks: (stocks) => set({ stocks }),
  setSelectedStock: (stock) => set({ selectedStock: stock }),
}));
