import { useEffect } from 'react';
import { useStore } from './store';
import { api } from './api/client';
import { useWebSocket } from './hooks/useWebSocket';
import type { TradingStatus } from './types';
import TabBar from './components/layout/TabBar';
import StockCard from './components/cards/StockCard';
import SignalCard from './components/cards/SignalCard';
import AssetCard from './components/cards/AssetCard';
import SystemCard from './components/cards/SystemCard';
import MiniChart from './components/charts/MiniChart';
import TradeHistory from './components/tables/TradeHistory';
import OrderStatus from './components/tables/OrderStatus';
import ApiLogTable from './components/tables/ApiLogTable';
import TfBreakdownTable from './components/tables/TfBreakdownTable';
import PerformanceCard from './components/cards/PerformanceCard';
import StrategyMonitor from './components/cards/StrategyMonitor';
import InsightJournal from './components/tables/InsightJournal';
import ReviewPage from './components/pages/ReviewPage';
import StrategyManagementPage from './components/pages/StrategyManagementPage';
import StrategyChangelogPage from './components/pages/StrategyChangelogPage';
import SemiconductorPage from './components/pages/SemiconductorPage';
import StatusBanner from './components/cards/StatusBanner';
import OrderFlow from './components/tables/OrderFlow';
import StockManagementPage from './components/pages/StockManagementPage';
import StrategySidebar from './components/sidebar/StrategySidebar';

function Dashboard() {
  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-12 gap-4">
      <div className="sm:col-span-2 lg:col-span-12">
        <StatusBanner />
      </div>

      <div className="sm:col-span-2 lg:col-span-12 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
        <StockCard />
        <SignalCard />
        <AssetCard />
        <PerformanceCard />
        <SystemCard />
      </div>

      <div className="sm:col-span-2 lg:col-span-12 grid grid-cols-1 lg:grid-cols-12 gap-4 max-h-[480px]">
        <div className="lg:col-span-4 min-h-0">
          <StrategyMonitor />
        </div>
        <div className="lg:col-span-8 min-h-0">
          <InsightJournal />
        </div>
      </div>

      <div className="sm:col-span-2 lg:col-span-12">
        <MiniChart />
      </div>

      <div className="sm:col-span-2 lg:col-span-12">
        <OrderFlow />
      </div>

      <div className="lg:col-span-6">
        <TradeHistory />
      </div>
      <div className="lg:col-span-6">
        <OrderStatus />
      </div>

      <div className="sm:col-span-2 lg:col-span-12">
        <TfBreakdownTable />
      </div>

      <div className="sm:col-span-2 lg:col-span-12">
        <ApiLogTable />
      </div>
    </div>
  );
}

export default function App() {
  const { wsConnected, tradingStatus, setTradingStatus, activeTab, selectedStock, setStocks, setSelectedStock } = useStore();
  useWebSocket();

  useEffect(() => {
    api.getTradingStatus()
      .then((data) => setTradingStatus(data as TradingStatus))
      .catch(() => { /* backend not yet available */ });

    api.getTradingStocks()
      .then((data) => {
        const stockInfos = data.map(s => ({
          id: s.id,
          ticker: s.ticker,
          name: s.name,
          trading_enabled: s.trading_enabled,
        }));
        setStocks(stockInfos);
        if (stockInfos.length > 0) {
          const savedTab = localStorage.getItem('gt_active_tab') || '';
          const match = savedTab.match(/^stock-(\d+)$/);
          const found = match ? stockInfos.find(s => s.ticker === match[1]) : null;
          setSelectedStock(found || stockInfos[0]);
        }
      })
      .catch(() => { /* backend not yet available */ });
  }, [setTradingStatus, setStocks, setSelectedStock]);

  return (
    <div className="min-h-screen flex flex-col bg-[#0f1117] text-zinc-200">
      <header className="border-b border-zinc-800 px-6 py-3 flex items-center justify-between">
        <div className="flex items-center gap-4 min-w-0 flex-1">
          <h1 className="text-lg font-bold text-white tracking-tight flex-shrink-0">
            Gentle<span className="text-[#2563eb]">Trader</span>
          </h1>
          <TabBar />
        </div>
        <div className="flex items-center gap-3 text-xs text-zinc-500 flex-shrink-0 ml-4">
          {selectedStock && (
            <>
              <span>{selectedStock.name} ({selectedStock.ticker})</span>
              {!selectedStock.trading_enabled && (
                <span className="text-[9px] px-1.5 py-0.5 rounded bg-red-500/20 text-red-400">매매 OFF</span>
              )}
              <span className="w-1 h-1 rounded-full bg-zinc-600" />
            </>
          )}
          <span className={`font-semibold ${
            tradingStatus.mode === 'REAL' ? 'text-red-400' : 'text-blue-400'
          }`}>
            {tradingStatus.mode === 'REAL' ? '실전투자' : '모의투자'}
          </span>
        </div>
      </header>

      <div className="flex-1 flex overflow-hidden">
        <StrategySidebar />
        <main className="flex-1 p-6 overflow-y-auto">
          {activeTab === 'changelog' ? <StrategyChangelogPage />
              : activeTab === 'semiconductor' ? <SemiconductorPage />
              : activeTab === 'strategy-mgmt' ? <StrategyManagementPage />
              : activeTab === 'review' ? <ReviewPage />
              : activeTab === 'stock-mgmt' ? <StockManagementPage />
              : <Dashboard />}
        </main>
      </div>

      <footer className="border-t border-zinc-800 px-6 py-2 flex items-center justify-between text-xs text-zinc-500">
        <div className="flex items-center gap-4">
          <div className="flex items-center gap-1.5">
            <span
              className={`w-1.5 h-1.5 rounded-full ${wsConnected ? 'bg-green-500' : 'bg-red-500'}`}
            />
            <span>{wsConnected ? 'Connected' : 'Disconnected'}</span>
          </div>
          <span className="text-zinc-700">|</span>
          <span>{tradingStatus.mode === 'REAL' ? '실전투자' : '모의투자'}</span>
          {tradingStatus.is_running && (
            <>
              <span className="text-zinc-700">|</span>
              <span className="text-green-400">Trading Active</span>
            </>
          )}
          {selectedStock && (
            <>
              <span className="text-zinc-700">|</span>
              <span>{selectedStock.name}</span>
            </>
          )}
        </div>
        <span className="text-zinc-600">GentleTrader v0.1</span>
      </footer>
    </div>
  );
}
