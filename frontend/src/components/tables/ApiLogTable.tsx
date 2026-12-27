import { api } from '../../api/client';
import { usePoll } from '../../hooks/usePoll';

type ApiLogEntry = {
  id: number;
  method: string;
  path: string;
  tr_id: string | null;
  status_code: number;
  success: boolean;
  duration_ms: number;
  summary: string;
  error_msg: string | null;
  category: string;
  created_at: string;
};

const PER_CATEGORY = 20;

const CATEGORY_GROUPS = [
  { key: 'auth', label: '인증', categories: ['auth'], color: 'purple' },
  { key: 'account', label: '계좌', categories: ['account'], color: 'pink' },
  { key: 'market', label: '시세', categories: ['market'], color: 'blue' },
  { key: 'order', label: '주문', categories: ['order'], color: 'amber' },
  { key: 'realtime', label: '실시간', categories: ['realtime'], color: 'cyan' },
] as const;

const DOT_COLORS: Record<string, string> = {
  purple: 'bg-purple-400',
  pink: 'bg-pink-400',
  blue: 'bg-blue-400',
  amber: 'bg-amber-400',
  cyan: 'bg-cyan-400',
};

const BORDER_COLORS: Record<string, string> = {
  purple: 'border-purple-500/30',
  pink: 'border-pink-500/30',
  blue: 'border-blue-500/30',
  amber: 'border-amber-500/30',
  cyan: 'border-cyan-500/30',
};

function formatTime(iso: string): string {
  const d = new Date(iso);
  return d.toLocaleTimeString('ko-KR', { hour: '2-digit', minute: '2-digit', second: '2-digit' });
}

function LogRow({ log }: { log: ApiLogEntry }) {
  return (
    <div className={`flex items-center gap-1 px-1.5 py-0.5 text-[10px] rounded ${
      !log.success ? 'bg-red-500/5' : 'hover:bg-zinc-800/30'
    }`}>
      <span className="text-zinc-600 font-mono w-[44px] flex-shrink-0">
        {formatTime(log.created_at)}
      </span>
      <span className={`flex-1 truncate ${log.success ? 'text-zinc-300' : 'text-red-400'}`}
        title={log.error_msg || log.summary}>
        {log.success ? log.summary : (log.error_msg || 'Error')}
      </span>
      <span className={`font-mono flex-shrink-0 ${log.success ? 'text-green-500/70' : 'text-red-400'}`}>
        {log.status_code}
      </span>
    </div>
  );
}

export default function ApiLogTable() {
  const { data: logs, loading } = usePoll<ApiLogEntry[]>(
    () => api.getApiLogs(100),
    3000,
  );
  const displayLogs = logs || [];

  const grouped = CATEGORY_GROUPS.map((group) => {
    const items = displayLogs
      .filter((l) => (group.categories as readonly string[]).includes(l.category))
      .slice(0, PER_CATEGORY);
    return { ...group, items };
  });

  return (
    <div className="bg-[#1a1b23] rounded-xl border border-zinc-800 overflow-hidden">
      <div className="px-4 py-3 border-b border-zinc-800">
        <h4 className="text-xs font-medium text-zinc-500 uppercase tracking-wider">
          API 호출 로그
        </h4>
      </div>

      {loading ? (
        <div className="flex items-center justify-center h-24 text-zinc-600 text-sm">
          로딩 중...
        </div>
      ) : displayLogs.length === 0 ? (
        <div className="flex items-center justify-center h-24 text-zinc-600 text-sm">
          API 호출 기록이 없습니다
        </div>
      ) : (
        <div className="grid grid-cols-5 gap-px bg-zinc-800/50">
          {grouped.map((group) => (
            <div key={group.key} className="bg-[#1a1b23] min-h-[120px]">
              <div className={`px-3 py-1.5 border-b ${BORDER_COLORS[group.color]} flex items-center gap-1.5`}>
                <span className={`w-1.5 h-1.5 rounded-full ${DOT_COLORS[group.color]}`} />
                <span className="text-[10px] font-medium text-zinc-400 uppercase tracking-wider">
                  {group.label}
                </span>
                <span className="text-[10px] text-zinc-600 ml-auto">
                  {group.items.length}건
                </span>
              </div>
              <div className="overflow-y-auto max-h-[200px] scrollbar-thin p-1">
                {group.items.length === 0 ? (
                  <div className="flex items-center justify-center h-[80px] text-zinc-700 text-[11px]">
                    기록 없음
                  </div>
                ) : (
                  group.items.map((l) => <LogRow key={l.id} log={l} />)
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
