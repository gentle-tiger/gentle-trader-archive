import { useStore } from '../../store';

const utilityTabs = [
  { id: 'semiconductor', label: '반도체 섹터' },
  { id: 'strategy-mgmt', label: '매매전략' },
  { id: 'review', label: '복기' },
  { id: 'changelog', label: '전략 피드백' },
  { id: 'stock-mgmt', label: '종목 관리' },
];

export default function TabBar() {
  const { activeTab, setActiveTab, stocks, setSelectedStock } = useStore();

  return (
    <div className="flex gap-1 bg-[#1a1b23] p-1 rounded-lg overflow-x-auto min-w-0">
      {stocks.map((stock) => {
        const tabId = `stock-${stock.ticker}`;
        return (
          <button
            key={tabId}
            onClick={() => {
              setActiveTab(tabId);
              setSelectedStock(stock);
            }}
            className={`px-4 py-2 rounded-md text-sm font-medium transition-colors flex items-center gap-1.5 flex-shrink-0 whitespace-nowrap ${
              activeTab === tabId
                ? stock.trading_enabled
                  ? 'bg-[#2563eb] text-white'
                  : 'bg-zinc-700 text-zinc-300'
                : stock.trading_enabled
                  ? 'text-zinc-300 hover:text-zinc-100 hover:bg-[#252630]'
                  : 'text-zinc-600 hover:text-zinc-400 hover:bg-[#1e1f28]'
            }`}
          >
            {stock.trading_enabled && (
              <span className="w-1.5 h-1.5 rounded-full bg-green-500 flex-shrink-0" />
            )}
            {stock.name}
            {!stock.trading_enabled && (
              <span className="text-[9px] px-1 py-0.5 rounded bg-zinc-800 text-zinc-600">OFF</span>
            )}
          </button>
        );
      })}

      {stocks.length > 0 && (
        <div className="w-px bg-zinc-700 mx-1 flex-shrink-0" />
      )}

      {utilityTabs.map((tab) => (
        <button
          key={tab.id}
          onClick={() => setActiveTab(tab.id)}
          className={`px-4 py-2 rounded-md text-sm font-medium transition-colors flex-shrink-0 whitespace-nowrap ${
            activeTab === tab.id
              ? 'bg-[#2563eb] text-white'
              : 'text-zinc-400 hover:text-zinc-200 hover:bg-[#252630]'
          }`}
        >
          {tab.label}
        </button>
      ))}
    </div>
  );
}
