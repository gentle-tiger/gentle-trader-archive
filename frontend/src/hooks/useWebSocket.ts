import { useEffect, useRef, useCallback } from 'react';
import { useStore } from '../store';
import type { WSMessage } from '../types';

export function useWebSocket() {
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const selectedTickerRef = useRef<string | undefined>(undefined);
  const { setWsConnected, setPrice, setTradingStatus, setLastSignal, addLog, addStrategyEval, addOrderFlow } = useStore();

  // 웹소켓 콜백이 항상 지금 선택된 종목을 보게 한다
  useEffect(() => {
    return useStore.subscribe(
      (state) => { selectedTickerRef.current = state.selectedStock?.ticker; }
    );
  }, []);

  const connect = useCallback(() => {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.host}/ws`;

    const ws = new WebSocket(wsUrl);
    wsRef.current = ws;

    ws.onopen = () => {
      setWsConnected(true);
      ws.send(JSON.stringify({ event: 'SUBSCRIBE', channel: 'price' }));
      ws.send(JSON.stringify({ event: 'SUBSCRIBE', channel: 'trading' }));
      ws.send(JSON.stringify({ event: 'SUBSCRIBE', channel: 'signal' }));
      ws.send(JSON.stringify({ event: 'SUBSCRIBE', channel: 'strategy_eval' }));
      ws.send(JSON.stringify({ event: 'SUBSCRIBE', channel: 'order_flow' }));
      ws.send(JSON.stringify({ event: 'SUBSCRIBE', channel: 'logs' }));
    };

    ws.onmessage = (event) => {
      try {
        const msg: WSMessage = JSON.parse(event.data);
        switch (msg.event) {
          case 'PRICE_TICK': {
            const d = msg.data as {
              ticker: string;
              price: number;
              change: number;
              change_pct: number;
              volume: number;
            };
            if (!selectedTickerRef.current || d.ticker === selectedTickerRef.current) {
              setPrice(d.price, d.change, d.change_pct, d.volume);
            }
            break;
          }
          case 'TRADING_STATUS':
            setTradingStatus(msg.data as Parameters<typeof setTradingStatus>[0]);
            break;
          case 'SIGNAL': {
            const sig = msg.data as Parameters<typeof setLastSignal>[0];
            if (!selectedTickerRef.current || (sig && sig.ticker === selectedTickerRef.current)) {
              setLastSignal(sig);
            }
            break;
          }
          case 'STRATEGY_EVAL':
            addStrategyEval(msg.data as Parameters<typeof addStrategyEval>[0]);
            break;
          case 'ORDER_FLOW':
            addOrderFlow(msg.data as Parameters<typeof addOrderFlow>[0]);
            break;
          case 'LOG':
            addLog(msg.data as Parameters<typeof addLog>[0]);
            break;
        }
      } catch {
        // ignore parse errors
      }
    };

    ws.onclose = () => {
      setWsConnected(false);
      reconnectTimer.current = setTimeout(connect, 3000);
    };

    ws.onerror = () => {
      ws.close();
    };
  }, [setWsConnected, setPrice, setTradingStatus, setLastSignal, addLog, addStrategyEval, addOrderFlow]);

  useEffect(() => {
    connect();
    return () => {
      clearTimeout(reconnectTimer.current);
      wsRef.current?.close();
    };
  }, [connect]);

  const send = useCallback((event: string, data?: unknown, channel?: string) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ event, data, channel }));
    }
  }, []);

  return { send };
}
