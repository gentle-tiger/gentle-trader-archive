import { useState, useEffect, useCallback, useMemo } from 'react';
import { api } from '../../api/client';
import { useStore } from '../../store';
import { getReviewDoneMap, loadReviewDoneMap } from '../../utils/reviewStatus';
import type { StrategyInsight } from '../../types/insight';

function groupByDate(items: StrategyInsight[]): Record<string, StrategyInsight[]> {
  const groups: Record<string, StrategyInsight[]> = {};
  for (const item of items) {
    if (!groups[item.trade_date]) groups[item.trade_date] = [];
    groups[item.trade_date].push(item);
  }
  return groups;
}

type ThreadMessage = {
  id: number;
  role: 'user' | 'ai';
  content: string;
  time: string;
  insightId: number;
};

function buildThread(entries: StrategyInsight[]): ThreadMessage[] {
  const msgs: ThreadMessage[] = [];
  for (const e of entries) {
    if (e.description) {
      msgs.push({
        id: msgs.length,
        role: 'user',
        content: e.description,
        time: e.created_at,
        insightId: e.id,
      });
    }
    if (e.ai_review) {
      msgs.push({
        id: msgs.length,
        role: 'ai',
        content: e.ai_review,
        time: e.ai_review_at || e.created_at,
        insightId: e.id,
      });
    }
  }
  return msgs;
}

function renderConclusion(text: string) {
  const lines = text.split('\n');
  const sections: { heading?: string; items: string[] }[] = [];
  let current: { heading?: string; items: string[] } = { items: [] };

  for (const raw of lines) {
    const line = raw.trim();
    if (!line) continue;

    const h2Match = line.match(/^#{1,3}\s+(.+)/);
    const boldMatch = line.match(/^\*\*(.+)\*\*$/);
    const colonHeading = line.match(/^([^-\d].{2,}):$/);

    if (h2Match || boldMatch || colonHeading) {
      if (current.heading || current.items.length > 0) {
        sections.push(current);
      }
      current = {
        heading: h2Match?.[1] || boldMatch?.[1] || colonHeading?.[1],
        items: [],
      };
    } else {
      const cleaned = line.replace(/^[-•]\s+/, '').replace(/^\d+\.\s+/, '');
      current.items.push(cleaned);
    }
  }
  if (current.heading || current.items.length > 0) {
    sections.push(current);
  }

  if (sections.length <= 1 && !sections[0]?.heading) {
    return <p className="text-[11px] text-amber-200/90 leading-relaxed whitespace-pre-wrap">{text}</p>;
  }

  const renderInline = (str: string) => {
    const parts = str.split(/(\*\*[^*]+\*\*)/g);
    return parts.map((part, i) => {
      const boldInner = part.match(/^\*\*(.+)\*\*$/);
      if (boldInner) {
        return <span key={i} className="font-bold text-amber-300">{boldInner[1]}</span>;
      }
      return <span key={i}>{part}</span>;
    });
  };

  return (
    <div className="space-y-2.5">
      {sections.map((sec, si) => (
        <div key={si}>
          {si > 0 && <div className="border-t border-amber-500/10 mb-2.5" />}
          {sec.heading && (
            <p className="font-bold text-zinc-200 text-[11px] mb-1">{sec.heading}</p>
          )}
          <div className="space-y-0.5">
            {sec.items.map((item, ii) => (
              <p key={ii} className="text-[11px] text-amber-200/80 leading-relaxed">
                <span className="text-amber-500/60 mr-1">-</span>
                {renderInline(item)}
              </p>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}

export default function StrategyChangelogPage() {
  const [allFeedback, setAllFeedback] = useState<StrategyInsight[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedDate, setSelectedDate] = useState<string | null>(null);
  const [reviewDoneMap, setReviewDoneMap] = useState<Record<string, boolean>>({});

  const [feedbackText, setFeedbackText] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [copiedId, setCopiedId] = useState<number | null>(null);
  const [showRules, setShowRules] = useState(false);

  const { stocks } = useStore();
  const [selectedTicker, setSelectedTicker] = useState('');
  const today = useMemo(() => {
    const d = new Date();
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
  }, []);

  useEffect(() => {
    if (stocks.length > 0 && !selectedTicker) setSelectedTicker(stocks[0].ticker);
  }, [stocks, selectedTicker]);

  const stockTickers = useMemo(() => new Set(stocks.map(s => s.ticker)), [stocks]);
  const items = useMemo(() =>
    selectedTicker ? allFeedback.filter(i => i.ticker === selectedTicker) : [],
    [allFeedback, selectedTicker]
  );
  const legacyItems = useMemo(() =>
    allFeedback.filter(i => i.ticker && !stockTickers.has(i.ticker)),
    [allFeedback, stockTickers]
  );

  const fetchInsights = useCallback(async () => {
    setLoading(true);
    try {
      const res = await api.getInsights({ type: 'FEEDBACK', limit: 200 });
      setAllFeedback(res.items);
    } catch { /* ignore */ }
    finally { setLoading(false); }
  }, []);

  useEffect(() => {
    if (items.length > 0) {
      const hasToday = items.some(i => i.trade_date === today);
      setSelectedDate(prev => {
        if (prev && (prev === today || items.some(i => i.trade_date === prev))) return prev;
        return hasToday ? today : items[0].trade_date;
      });
    } else if (selectedTicker) {
      setSelectedDate(today);
    }
  }, [selectedTicker, items, today]);

  useEffect(() => {
    fetchInsights();
    loadReviewDoneMap().then(() => setReviewDoneMap(getReviewDoneMap()));
  }, [fetchInsights]);

  useEffect(() => {
    const onFocus = () => {
      loadReviewDoneMap().then(() => setReviewDoneMap(getReviewDoneMap()));
    };
    window.addEventListener('focus', onFocus);
    return () => window.removeEventListener('focus', onFocus);
  }, []);

  const handleSubmit = async () => {
    if (!feedbackText.trim() || submitting || !selectedDate || !selectedTicker) return;
    setSubmitting(true);
    try {
      const firstLine = feedbackText.trim().split('\n')[0].slice(0, 80);
      await api.createInsight({
        ticker: selectedTicker,
        trade_date: selectedDate,
        insight_type: 'FEEDBACK',
        title: firstLine,
        description: feedbackText.trim(),
        confidence: 50,
      });
      setFeedbackText('');
      await fetchInsights();
    } catch { /* ignore */ }
    finally { setSubmitting(false); }
  };

  const grouped = groupByDate(items);
  const legacyGrouped = groupByDate(legacyItems);
  const dateSet = new Set(Object.keys(grouped));
  dateSet.add(today);
  const sortedDates = [...dateSet].sort((a, b) => b.localeCompare(a));
  const legacyDates = Object.keys(legacyGrouped).sort((a, b) => b.localeCompare(a));
  const isLegacyDate = selectedDate ? !grouped[selectedDate] && !!legacyGrouped[selectedDate] : false;
  const currentEntries = selectedDate
    ? ((grouped[selectedDate] || legacyGrouped[selectedDate] || []).sort((a, b) => new Date(a.created_at).getTime() - new Date(b.created_at).getTime()))
    : [];
  const conclusionEntries = currentEntries.filter(e => e.conclusion);
  const thread = buildThread(currentEntries);

  const hasConclusion = conclusionEntries.length > 0;
  const lastMsg = thread[thread.length - 1];
  const waitingFor: 'ai' | 'user' | 'done' | null = hasConclusion
    ? 'done'
    : lastMsg
      ? (lastMsg.role === 'user' ? 'ai' : 'user')
      : null;

  return (
    <div className="flex gap-4">
      <div className="w-44 flex-shrink-0 space-y-2">
        <div className="flex items-center justify-between px-1">
          <h2 className="text-sm font-bold text-white">전략 피드백</h2>
          <button
            onClick={() => setShowRules(v => !v)}
            className={`text-[9px] px-1.5 py-0.5 rounded transition-colors ${showRules ? 'bg-amber-500/20 text-amber-400' : 'text-zinc-600 hover:text-zinc-400'}`}
            title="피드백 규칙"
          >
            규칙
          </button>
        </div>

        <div className="flex gap-1">
          {stocks.map(s => (
            <button
              key={s.ticker}
              onClick={() => { setSelectedTicker(s.ticker); setSelectedDate(null); setFeedbackText(''); }}
              className={`flex-1 text-[10px] py-1.5 rounded-md font-medium transition-colors truncate ${
                selectedTicker === s.ticker
                  ? 'bg-blue-600 text-white'
                  : 'bg-zinc-800 text-zinc-400 hover:text-zinc-200'
              }`}
            >
              {s.name}
            </button>
          ))}
        </div>

        <div className="overflow-y-auto max-h-[calc(100vh-240px)] space-y-0.5">
          {loading && sortedDates.length === 0 && (
            <div className="text-[10px] text-zinc-600 px-2 py-4 text-center">로딩 중...</div>
          )}
          {!loading && sortedDates.length === 0 && (
            <div className="text-[10px] text-zinc-600 px-2 py-4 text-center">항목 없음</div>
          )}
          {sortedDates.map(date => {
            const dateItems = grouped[date] || [];
            const hasAiReview = dateItems.some(e => e.ai_review);
            const hasConc = dateItems.some(e => e.conclusion);
            return (
              <button
                key={date}
                onClick={() => setSelectedDate(date)}
                className={`w-full text-left px-2.5 py-2 rounded-lg transition-colors flex items-center gap-1.5 ${
                  selectedDate === date && !isLegacyDate
                    ? 'bg-[#2563eb] text-white'
                    : 'text-zinc-400 hover:bg-zinc-800 hover:text-zinc-200'
                }`}
              >
                <div className="flex-1 min-w-0">
                  <div className="text-xs font-medium">
                    {date.slice(5)}
                    {date === today && <span className="text-[8px] text-emerald-400 ml-1">오늘</span>}
                  </div>
                  <div className="text-[10px] opacity-70 mt-0.5 flex items-center gap-1.5">
                    <span>{dateItems.length}건</span>
                    {hasAiReview && <span className="text-emerald-400">질문</span>}
                    {hasConc && <span className="text-amber-400">확정</span>}
                  </div>
                </div>
                {reviewDoneMap[date] && (
                  <svg className="w-4 h-4 flex-shrink-0" viewBox="0 0 20 20" fill="none">
                    <circle cx="10" cy="10" r="9" fill="#22c55e" opacity="0.25" stroke="#22c55e" strokeWidth="1.5" />
                    <path d="M6 10.5l2.5 2.5L14 8" stroke="#22c55e" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
                  </svg>
                )}
              </button>
            );
          })}

          {legacyDates.length > 0 && (
            <>
              <div className="text-[9px] text-zinc-600 px-2 pt-3 pb-1 font-medium border-t border-zinc-800 mt-2">
                이전 버전 피드백
              </div>
              {legacyDates.map(date => {
                const dateItems = legacyGrouped[date] || [];
                const ticker = dateItems[0]?.ticker || '';
                const hasAiReview = dateItems.some(e => e.ai_review);
                const hasConc = dateItems.some(e => e.conclusion);
                return (
                  <button
                    key={`legacy-${date}`}
                    onClick={() => setSelectedDate(date)}
                    className={`w-full text-left px-2.5 py-2 rounded-lg transition-colors flex items-center gap-1.5 ${
                      selectedDate === date && isLegacyDate
                        ? 'bg-zinc-700 text-white'
                        : 'text-zinc-500 hover:bg-zinc-800/50 hover:text-zinc-400'
                    }`}
                  >
                    <div className="flex-1 min-w-0">
                      <div className="text-xs font-medium">{date.slice(5)}</div>
                      <div className="text-[10px] opacity-70 mt-0.5 flex items-center gap-1.5">
                        <span>{dateItems.length}건</span>
                        <span className="text-zinc-600">{ticker}</span>
                        {hasAiReview && <span className="text-emerald-400">질문</span>}
                        {hasConc && <span className="text-amber-400">확정</span>}
                      </div>
                    </div>
                  </button>
                );
              })}
            </>
          )}
        </div>
      </div>

      {!selectedDate ? (
        <div className="flex-1 flex items-center justify-center text-zinc-500 text-sm">
          좌측에서 날짜를 선택하세요
        </div>
      ) : (
        <div className="flex-1 min-w-0 flex gap-4">
          <div className="flex-1 min-w-0 space-y-3">
            <div className="flex items-center gap-2">
              <h3 className="text-xs font-bold text-zinc-300">의견 교류</h3>
              <span className="text-[10px] text-zinc-600">{selectedDate}</span>
              {isLegacyDate ? (
                <span className="text-[10px] px-1.5 py-0.5 rounded bg-zinc-700 text-zinc-400 font-medium">
                  이전 · {currentEntries[0]?.ticker || ''}
                </span>
              ) : selectedTicker ? (
                <span className="text-[10px] px-1.5 py-0.5 rounded bg-blue-500/15 text-blue-400 font-medium">
                  {stocks.find(s => s.ticker === selectedTicker)?.name || selectedTicker}
                </span>
              ) : null}
              {thread.length > 0 && (
                <span className="text-[10px] text-zinc-600 ml-auto">
                  {Math.ceil(thread.length / 2)}회 교환
                </span>
              )}
            </div>

            <div className="overflow-y-auto max-h-[calc(100vh-300px)] scrollbar-wide">
              {thread.length === 0 ? (
                <div className="text-center py-8 text-zinc-600 text-xs">
                  피드백을 작성하면 대화가 시작됩니다
                </div>
              ) : (
                <div className="relative">
                  {thread.map((msg, i) => {
                    const isLast = i === thread.length - 1;
                    const isNextStep = isLast;
                    const hasNext = i < thread.length - 1;

                    return (
                      <div key={msg.id}>
                        <div className={`flex gap-2 ${msg.role === 'ai' ? 'pl-4' : ''}`}>
                          <div className="flex flex-col items-center flex-shrink-0 w-6">
                            <div className={`w-6 h-6 rounded-full flex items-center justify-center text-[8px] font-bold ${
                              msg.role === 'user'
                                ? 'bg-blue-500/20 text-blue-400'
                                : 'bg-emerald-500/20 text-emerald-400'
                            }`}>
                              {msg.role === 'user' ? '나' : '검'}
                            </div>
                          </div>

                          <div className={`flex-1 min-w-0 rounded-lg p-2.5 ${
                            msg.role === 'user'
                              ? 'bg-[#1a1b23] border border-zinc-800'
                              : 'bg-emerald-500/[0.04] border border-emerald-500/10'
                          }`}>
                            <div className="flex items-center gap-1.5 mb-1">
                              <span className={`text-[10px] font-bold ${
                                msg.role === 'user' ? 'text-blue-400' : 'text-emerald-400'
                              }`}>
                                {msg.role === 'user' ? '피드백' : '검토 질문'}
                              </span>
                              <span className="text-[9px] text-zinc-500 font-mono">#{msg.insightId}</span>
                              <span className="text-[9px] text-zinc-600">
                                {new Date(msg.time).toLocaleTimeString('ko-KR', { hour: '2-digit', minute: '2-digit' })}
                              </span>
                              <button
                                onClick={() => {
                                  navigator.clipboard.writeText(msg.content);
                                  setCopiedId(msg.id);
                                  setTimeout(() => setCopiedId(null), 1500);
                                }}
                                className="ml-auto text-[9px] text-zinc-600 hover:text-zinc-300 transition-colors px-1.5 py-0.5 rounded hover:bg-zinc-800"
                              >
                                {copiedId === msg.id ? '복사됨' : '복사'}
                              </button>
                            </div>
                            <div className="max-h-[120px] overflow-y-auto scrollbar-thin">
                              <p className={`text-xs leading-relaxed whitespace-pre-wrap ${
                                msg.role === 'user' ? 'text-zinc-300' : 'text-emerald-300/80'
                              }`}>{msg.content}</p>
                            </div>
                          </div>
                        </div>

                        {hasNext && (
                          <div className="flex items-center justify-center py-1">
                            <div className="flex flex-col items-center">
                              <div className="w-0.5 h-2 bg-zinc-700" />
                              <svg width="12" height="8" viewBox="0 0 12 8" className="text-zinc-600">
                                <path d="M1 1L6 6L11 1" stroke="currentColor" strokeWidth="1.5" fill="none" strokeLinecap="round" />
                              </svg>
                            </div>
                          </div>
                        )}

                        {isNextStep && waitingFor && waitingFor !== 'done' && (
                          <div className="flex items-center justify-center py-1.5">
                            <div className="flex flex-col items-center">
                              <div className="w-0.5 h-2" style={{ backgroundColor: '#22c55e' }} />
                              <svg width="14" height="10" viewBox="0 0 14 10">
                                <path d="M1 1L7 8L13 1" stroke="#22c55e" strokeWidth="2" fill="none" strokeLinecap="round" />
                              </svg>
                              <span
                                className="mt-1 text-[10px] font-bold px-2 py-0.5 rounded-full"
                                style={{ color: '#22c55e', backgroundColor: 'rgba(34,197,94,0.1)' }}
                              >
                                {waitingFor === 'ai' ? '검토 질문 대기 중' : '피드백 입력 대기 중'}
                              </span>
                            </div>
                          </div>
                        )}
                        {isNextStep && waitingFor === 'done' && (
                          <div className="flex items-center justify-center py-2">
                            <span
                              className="text-[10px] font-bold px-3 py-1 rounded-full"
                              style={{ color: '#f59e0b', backgroundColor: 'rgba(245,158,11,0.1)', border: '1px solid rgba(245,158,11,0.3)' }}
                            >
                              확정 완료
                            </span>
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}
            </div>

            <div className="bg-[#1a1b23] border border-zinc-800 rounded-xl p-3">
              <textarea
                value={feedbackText}
                onChange={e => setFeedbackText(e.target.value)}
                placeholder={waitingFor === 'user' || !waitingFor
                  ? '피드백을 작성하세요...'
                  : '검토 질문을 확인하고 추가 피드백을 작성하세요...'
                }
                rows={3}
                className="w-full bg-[#0f1117] border border-zinc-700 rounded-lg px-3 py-2 text-sm text-zinc-200 focus:outline-none focus:border-[#2563eb] resize-y leading-relaxed"
              />
              <div className="flex justify-end mt-2">
                <button
                  onClick={handleSubmit}
                  disabled={!feedbackText.trim() || submitting}
                  className="px-4 py-1.5 text-xs font-medium rounded-lg bg-[#2563eb] text-white hover:bg-[#1d4ed8] disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
                >
                  {submitting ? '저장 중...' : '저장'}
                </button>
              </div>
            </div>
          </div>

          <div className="w-[320px] flex-shrink-0 space-y-3">
            <h3 className="text-xs font-bold text-amber-400">확정 정리</h3>

            <div className="space-y-2 overflow-y-auto max-h-[calc(100vh-220px)]">
              {conclusionEntries.length === 0 ? (
                <div className="bg-[#1a1b23] border border-zinc-800 rounded-xl p-5 text-center">
                  <p className="text-zinc-600 text-xs">확정된 내용 없음</p>
                  <p className="text-zinc-700 text-[10px] mt-1">의견 교류가 끝나면 이곳에 정리합니다</p>
                </div>
              ) : (
                conclusionEntries.map(entry => (
                  <div key={entry.id} className="bg-[#1a1b23] border border-amber-500/20 rounded-xl p-3 space-y-2">
                    <div className="flex items-center gap-2">
                      <div className="w-5 h-5 rounded-full bg-amber-500/20 flex items-center justify-center flex-shrink-0">
                        <svg width="10" height="10" viewBox="0 0 20 20" fill="none">
                          <path d="M6 10.5l2.5 2.5L14 8" stroke="#f59e0b" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
                        </svg>
                      </div>
                      <span className="text-[10px] font-bold text-amber-300">확정</span>
                      <span className="text-[9px] text-zinc-500 font-mono">#{entry.id}</span>
                      {entry.conclusion_at && (
                        <span className="text-[9px] text-zinc-600 ml-auto">
                          {new Date(entry.conclusion_at).toLocaleDateString('ko-KR')}
                        </span>
                      )}
                      <button
                        onClick={() => {
                          navigator.clipboard.writeText(entry.conclusion || '');
                          setCopiedId(entry.id);
                          setTimeout(() => setCopiedId(null), 1500);
                        }}
                        className="text-[9px] text-zinc-600 hover:text-zinc-300 transition-colors px-1.5 py-0.5 rounded hover:bg-zinc-800"
                      >
                        {copiedId === entry.id ? '복사됨' : '복사'}
                      </button>
                    </div>
                    <div className="border-t border-amber-500/10" />
                    <div className="overflow-y-auto scrollbar-thin">
                      {renderConclusion(entry.conclusion || '')}
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>

          {showRules && (
            <div
              className="fixed inset-0 z-50 flex items-center justify-center"
              onClick={() => setShowRules(false)}
            >
              <div className="absolute inset-0 bg-black/60 backdrop-blur-sm" />
              <div
                className="relative bg-[#1a1b23] border border-amber-500/30 rounded-2xl p-5 w-[480px] max-h-[80vh] overflow-y-auto shadow-2xl scrollbar-thin"
                onClick={e => e.stopPropagation()}
              >
                <div className="flex items-center justify-between mb-4">
                  <h3 className="text-sm font-bold text-amber-400">피드백 규칙</h3>
                  <button
                    onClick={() => setShowRules(false)}
                    className="text-zinc-500 hover:text-zinc-300 transition-colors text-lg leading-none px-1"
                  >
                    &times;
                  </button>
                </div>
                <div className="text-[11px] text-zinc-400 space-y-3 leading-relaxed">
                  <div className="space-y-1.5">
                    <p className="font-bold text-zinc-200 text-xs">흐름</p>
                    <p>1. 복기 문서를 내려받아 분석</p>
                    <p>2. 분석 내용을 피드백에 저장</p>
                    <p>3. 코드 기준으로 다시 검토</p>
                    <p>4. 검토 결과를 분석에 반영</p>
                    <p>5. <span className="text-amber-400">양쪽 모두 동의할 때까지 반복</span></p>
                    <p>6. 합의 완료 → 확정 정리에 저장</p>
                  </div>

                  <div className="border-t border-zinc-700/50" />
                  <div className="space-y-1.5">
                    <p className="font-bold text-zinc-200 text-xs">대화 원칙</p>
                    <p>- 데이터 기반 반박 (감상 아닌 수치)</p>
                    <p>- 한쪽만의 의견은 <span className="text-blue-400">"제안"</span>, 양쪽 동의는 <span className="text-amber-400">"확정"</span></p>
                    <p>- 확정 정리는 양쪽 모두 동의한 내용만</p>
                    <p>- 불확실한 원인은 단정하지 않고 가능성 열거</p>
                    <p>- 추가 논의 가능성을 항상 열어둠</p>
                  </div>

                  <div className="border-t border-zinc-700/50" />
                  <div className="space-y-1.5">
                    <p className="font-bold text-zinc-200 text-xs">유저 결정 프로세스</p>
                    <p>- 직접 판단해야 할 내용이 있으면 먼저 정하기</p>
                    <p>- CLI에서 <span className="text-cyan-400">객관식 + 주관식</span> 선택지 제시</p>
                    <p>- 정한 내용을 반영한 뒤 검토 질문 등록</p>
                  </div>

                  <div className="border-t border-zinc-700/50" />
                  <div className="space-y-1.5">
                    <p className="font-bold text-zinc-200 text-xs">매일 확인 사항</p>
                    <p>- 이전 확정 사항 이행 여부</p>
                    <p>- 인프라 설정 검증 (daily_buy_limit, 자금 등)</p>
                    <p>- 전략 파라미터 변경 효과 검증</p>
                    <p>- 보류 항목 재논의 필요 여부</p>
                  </div>

                  <div className="border-t border-zinc-700/50" />
                  <div className="space-y-1.5">
                    <p className="font-bold text-zinc-200 text-xs">피드백 실전 가이드</p>
                    <p className="text-zinc-500 italic">분석과 검토가 서로 질문하고 반박하는 구조</p>
                    <p>- 질문에 답할 때 <span className="text-cyan-400">근거 데이터</span>를 함께 제시</p>
                    <p>- 동의 시에도 보완점이 있다면 추가</p>
                    <p>- 반론 시 대안을 함께 제안</p>
                    <p>- "확인 필요" 사항은 <span className="text-amber-400">레이어별</span> 열거 (실행→제약→전략→시장)</p>
                    <p>- 합의 테이블로 진행 상태 추적</p>
                    <p>- 종목 비종속 인프라와 종목 특화 파라미터 분리</p>
                    <p>- 코드 변경 전 분석과 검토 <span className="text-emerald-400">양쪽 동의 필수</span></p>
                    <p>- 구현 순서: 인프라 → 실전 검증 → 종목 전환 → 파라미터 재산정</p>
                    <p>- 파라미터 변경 시 <span className="text-blue-400">백테스트 20일</span> 이상 후 실전 적용</p>
                    <p>- rejection_reason enum으로 미체결 원인 구분</p>
                    <p>- /api/v1/system-check로 장 시작 전 인프라 자동 검증</p>
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
