import { useRef, useState } from "react";

import type { ApiOutcome } from "@/lib/call-api";

/**
 * A result that belongs to the inputs it was computed from -- and to nothing else.
 *
 * Every analysis panel used to keep its result in a bare `status` that nothing
 * invalidated: edit a spec limit, a reading, the method, and the old verdict
 * stayed on screen, coloured and unmarked, beside the new inputs (T-0101,
 * WEB-4 / UX-1 / UX-4). Worse, a response that arrived after an edit wrote
 * itself over the panel's reset (WEB-27).
 *
 * - The caller passes `currentKey`: a string that changes whenever any input the
 *   result depends on changes (`null` while the inputs cannot be computed at
 *   all). Build it from the same values the request is built from.
 * - `run` stores the outcome *with* the key it was computed for. `status` is the
 *   stored outcome only while that key is still the current one; otherwise the
 *   panel sees `idle`. A late response therefore cannot reappear under inputs
 *   that moved on, and nothing has to remember to clear anything.
 * - Only the newest `run` may write: a slower, older response is dropped, so
 *   two quick computes cannot swap their results.
 *
 * The logic lives in the pure `viewOf` and `startRun` so it can be unit-tested
 * without a DOM; the hook only wires them to React state.
 */
export type Computation<R> =
  | { kind: "idle" }
  | { kind: "computing" }
  | { kind: "done"; result: R }
  | { kind: "error"; message: string };

export interface Stored<R> {
  key: string | null;
  status: Computation<R>;
}

/** What `run` files a result under: a key, or one derived from the result. */
export type ResultKey<R> = string | null | ((result: R) => string);

const IDLE = { kind: "idle" } as const;

/**
 * The status a panel shows for `currentKey`, and whether a finished result
 * exists that belongs to other inputs (so the panel can say why it is gone).
 */
export function viewOf<R>(
  stored: Stored<R> | null,
  currentKey: string | null,
): { status: Computation<R>; stale: boolean } {
  if (stored === null) return { status: IDLE, stale: false };
  if (stored.key === currentKey) return { status: stored.status, stale: false };
  return { status: IDLE, stale: stored.status.kind === "done" };
}

/**
 * Run `request` and file its outcome. `startKey` is the key of the inputs at
 * the moment the request starts; `key` is what a success is filed under (a
 * designed sampling plan, for one, is only known from the result). `counter`
 * numbers the runs: an outcome whose run is no longer the newest is dropped.
 */
export async function startRun<R>(
  counter: { current: number },
  store: (s: Stored<R>) => void,
  startKey: string | null,
  request: () => Promise<ApiOutcome<R>>,
  key: ResultKey<R> = startKey,
): Promise<void> {
  const mine = ++counter.current;
  store({ key: startKey, status: { kind: "computing" } });
  const outcome = await request();
  if (mine !== counter.current) return; // a newer run owns the panel now
  if (!outcome.ok) {
    store({
      key: startKey,
      status: { kind: "error", message: outcome.message },
    });
    return;
  }
  store({
    key: typeof key === "function" ? key(outcome.data) : key,
    status: { kind: "done", result: outcome.data },
  });
}

export function useComputation<R>(currentKey: string | null) {
  const [stored, setStored] = useState<Stored<R> | null>(null);
  const counter = useRef(0);
  const { status, stale } = viewOf(stored, currentKey);

  /** Start a request for the current inputs (see `startRun`). */
  const run = (request: () => Promise<ApiOutcome<R>>, key?: ResultKey<R>) =>
    startRun(counter, setStored, currentKey, request, key);

  return { status, stale, run };
}
