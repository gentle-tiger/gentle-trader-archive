import { useState, useEffect } from 'react';
import { useStore } from '../../store';
import { api } from '../../api/client';


function useCurrentTime() {
  const [now, setNow] = useState(new Date());
  useEffect(() => {
    const id = setInterval(() => setNow(new Date()), 1000);
    return () => clearInterval(id);
  }, []);
  return now;
}

function isMarketOpen(now: Date): boolean {
  const hhmm = now.getHours() * 100 + now.getMinutes();
  return hhmm >= 900 && hhmm < 1530 && now.getDay() >= 1 && now.getDay() <= 5;
}

export default function SystemCard() {
  const { tradingStatus, wsConnected, setTradingStatus } = useStore();
  const [switching, setSwitching] = useState(false);
  const now = useCurrentTime();

  const timeStr = now.toLocaleTimeString('ko-KR', {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  });

  const marketOpen = isMarketOpen(now);

  const formatUptime = (seconds: number | null) => {
    if (!seconds) return '--:--:--';
    const h = Math.floor(seconds / 3600);
    const m = Math.floor((seconds % 3600) / 60);
    const s = Math.floor(seconds % 60);
    return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
  };

  const handleToggleTrading = async () => {
    setSwitching(true);
    try {
      if (tradingStatus.is_running) {
        await api.stopTrading();
        setTradingStatus({ ...tradingStatus, is_running: false });
      } else {
        await api.startTrading();
        setTradingStatus({ ...tradingStatus, is_running: true });
      }
    } catch (e) {
      console.error('Trading toggle failed:', e);
    } finally {
      setSwitching(false);
    }
  };

  const handleSwitchMode = async () => {
    if (tradingStatus.is_running) {
      alert('트레이딩을 먼저 중지해주세요.');
      return;
    }
    const newMode = tradingStatus.mode === 'MOCK' ? 'REAL' : 'MOCK';
    if (newMode === 'REAL') {
      const ok = confirm('실전 모드로 전환하시겠습니까?\n실제 매매가 실행됩니다.');
      if (!ok) return;
    }
    setSwitching(true);
    try {
      await api.switchMode(newMode);
      setTradingStatus({ ...tradingStatus, mode: newMode });
    } catch (e) {
      console.error('Mode switch failed:', e);
    } finally {
      setSwitching(false);
    }
  };

  return (
    <div className="bg-[#1a1b23] rounded-xl p-4 border border-zinc-800 h-full flex flex-col">
      <h4 className="text-[10px] font-medium text-zinc-500 uppercase tracking-wider mb-2">System</h4>

      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <span className="text-[11px] text-zinc-400">시간</span>
          <div className="flex items-center gap-2">
            <span className="text-[11px] text-green-400 font-mono">{timeStr}</span>
            <span className={`flex items-center gap-1 text-[11px] ${marketOpen ? 'text-green-400' : 'text-zinc-500'}`}>
              <span className={`w-1.5 h-1.5 rounded-full ${marketOpen ? 'bg-green-400' : 'bg-zinc-600'}`} />
              {marketOpen ? '개장' : '폐장'}
            </span>
          </div>
        </div>

        <div className="flex items-center justify-between">
          <span className="text-[11px] text-zinc-400">Trading</span>
          <button
            onClick={handleToggleTrading}
            disabled={switching}
            className={`px-2.5 py-0.5 rounded text-[11px] font-bold cursor-pointer transition-colors ${
              tradingStatus.is_running
                ? 'bg-green-500/20 text-green-400 hover:bg-green-500/30'
                : 'bg-zinc-700/20 text-zinc-500 hover:bg-zinc-700/30'
            } ${switching ? 'opacity-50 cursor-not-allowed' : ''}`}
          >
            {tradingStatus.is_running ? 'ON' : 'OFF'}
          </button>
        </div>

        <div className="flex items-center justify-between">
          <span className="text-[11px] text-zinc-400">Mode</span>
          <button
            onClick={handleSwitchMode}
            disabled={switching}
            className={`px-2.5 py-0.5 rounded text-[11px] font-bold cursor-pointer transition-colors ${
              tradingStatus.mode === 'REAL'
                ? 'bg-red-500/20 text-red-400 hover:bg-red-500/30'
                : 'bg-blue-500/20 text-blue-400 hover:bg-blue-500/30'
            } ${switching ? 'opacity-50 cursor-not-allowed' : ''}`}
          >
            {tradingStatus.mode === 'REAL' ? '실전' : '모의'}
          </button>
        </div>

        <div className="flex items-center justify-between">
          <span className="text-[11px] text-zinc-400">WS</span>
          <span className={`flex items-center gap-1 text-[11px] ${
            wsConnected ? 'text-green-400' : 'text-zinc-500'
          }`}>
            <span className={`w-1.5 h-1.5 rounded-full ${
              wsConnected ? 'bg-green-400' : 'bg-zinc-600'
            }`} />
            {wsConnected ? '연결됨' : '미연결'}
          </span>
        </div>

        <div className="flex items-center justify-between">
          <span className="text-[11px] text-zinc-400">Uptime</span>
          <span className="text-[11px] text-zinc-300 font-mono">
            {formatUptime(tradingStatus.uptime_seconds)}
          </span>
        </div>
      </div>
    </div>
  );
}
