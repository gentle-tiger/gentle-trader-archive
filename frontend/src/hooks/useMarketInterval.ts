import { useState, useEffect } from 'react';

export function useMarketInterval(onInterval: number, offInterval = 3_600_000): number {
  const [interval, setInterval_] = useState(() => getInterval(onInterval, offInterval));

  useEffect(() => {
    const id = setInterval(() => {
      setInterval_((prev) => {
        const next = getInterval(onInterval, offInterval);
        return prev === next ? prev : next;
      });
    }, 60_000);
    return () => clearInterval(id);
  }, [onInterval, offInterval]);

  return interval;
}

function getInterval(on: number, off: number): number {
  const now = new Date();
  const hhmm = now.getHours() * 100 + now.getMinutes();
  const weekday = now.getDay();
  const isMarketHours = weekday >= 1 && weekday <= 5 && hhmm >= 900 && hhmm < 1500;
  return isMarketHours ? on : off;
}
