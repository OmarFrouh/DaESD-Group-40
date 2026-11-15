import { setTimeout } from 'node:timers/promises';

export async function readAfterIndexing<T>(read: () => Promise<T>, waitMs = 40_000): Promise<T> {
  const deadline = Date.now() + waitMs;
  for (;;) {
    try { return await read(); }
    catch (error) {
      if (!error || typeof error !== 'object' || !('status' in error) || error.status !== 404 || Date.now() >= deadline) throw error;
      await setTimeout(Math.min(400, Math.max(0, deadline - Date.now())));
    }
  }
}
