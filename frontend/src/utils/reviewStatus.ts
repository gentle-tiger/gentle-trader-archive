
import { api } from '../api/client';

let _cache: Set<string> = new Set();
let _loaded = false;

export async function loadReviewDoneMap(): Promise<Record<string, boolean>> {
  try {
    const res = await api.getReviewDone();
    _cache = new Set(res.dates);
    _loaded = true;
  } catch {
    // fallback: keep existing cache
  }
  const map: Record<string, boolean> = {};
  for (const d of _cache) map[d] = true;
  return map;
}

export function isReviewDone(date: string): boolean {
  return _cache.has(date);
}

/**
 * Toggle review-done for a date. Updates DB first, then cache.
 * Throws on failure so the caller can revert UI state.
 */
export async function setReviewDone(date: string, done: boolean): Promise<void> {
  const res = await api.setReviewDone(date, done);
  _cache = new Set(res.dates);
}

export function getReviewDoneMap(): Record<string, boolean> {
  const map: Record<string, boolean> = {};
  for (const d of _cache) map[d] = true;
  return map;
}

export function isLoaded(): boolean {
  return _loaded;
}
