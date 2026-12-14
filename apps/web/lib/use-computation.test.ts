import { describe, expect, it } from "vitest";

import type { ApiOutcome } from "@/lib/call-api";
import { startRun, viewOf, type Stored } from "@/lib/use-computation";

// T-0101: a result is shown only for the inputs it was computed from, and a
// response that arrives after the inputs moved on never takes the screen back.

/** A request whose answer the test hands over when it chooses to. */
function deferred<R>() {
  let answer!: (outcome: ApiOutcome<R>) => void;
  const promise = new Promise<ApiOutcome<R>>((resolve) => {
    answer = resolve;
  });
  return { request: () => promise, answer };
}

/** The hook's state, outside React: what the panel would render from. */
function harness<R>() {
  let stored: Stored<R> | null = null;
  const counter = { current: 0 };
  return {
    counter,
    store: (s: Stored<R>) => {
      stored = s;
    },
    view: (currentKey: string | null) => viewOf(stored, currentKey),
  };
}

describe("viewOf", () => {
  it("shows the stored status only under the key it was stored with", () => {
    const done: Stored<number> = {
      key: "a",
      status: { kind: "done", result: 1 },
    };
    expect(viewOf(done, "a")).toEqual({ status: done.status, stale: false });
    expect(viewOf(done, "b")).toEqual({
      status: { kind: "idle" },
      stale: true,
    });
    expect(viewOf(done, null)).toEqual({
      status: { kind: "idle" },
      stale: true,
    });
    expect(viewOf<number>(null, "a")).toEqual({
      status: { kind: "idle" },
      stale: false,
    });
  });

  it("does not call an error or a running request a stale result", () => {
    const failed: Stored<number> = {
      key: "a",
      status: { kind: "error", message: "no" },
    };
    expect(viewOf(failed, "b")).toEqual({
      status: { kind: "idle" },
      stale: false,
    });
    const running: Stored<number> = { key: "a", status: { kind: "computing" } };
    expect(viewOf(running, "b").stale).toBe(false);
  });
});

describe("startRun", () => {
  it("files a late response under the inputs it was computed for (WEB-27)", async () => {
    const h = harness<number>();
    const slow = deferred<number>();
    const pending = startRun(h.counter, h.store, "a", slow.request);
    expect(h.view("a").status).toEqual({ kind: "computing" });

    // The user edits an input while the request is out: the key moves to "b".
    expect(h.view("b").status).toEqual({ kind: "idle" });
    slow.answer({ ok: true, data: 7 });
    await pending;

    // The answer lands, but not on the edited inputs.
    expect(h.view("b")).toEqual({ status: { kind: "idle" }, stale: true });
    // Back to the inputs it belongs to, it is shown again.
    expect(h.view("a").status).toEqual({ kind: "done", result: 7 });
  });

  it("keeps the newer answer when an older, slower one arrives after it", async () => {
    const h = harness<number>();
    const first = deferred<number>();
    const second = deferred<number>();
    const one = startRun(h.counter, h.store, "a", first.request);
    const two = startRun(h.counter, h.store, "b", second.request);

    second.answer({ ok: true, data: 22 });
    await two;
    expect(h.view("b").status).toEqual({ kind: "done", result: 22 });

    first.answer({ ok: true, data: 11 });
    await one;
    expect(h.view("b").status).toEqual({ kind: "done", result: 22 });
    expect(h.view("a").status).toEqual({ kind: "idle" });
  });

  it("files an error under the inputs the request started from", async () => {
    const h = harness<number>();
    await startRun(h.counter, h.store, "a", async () => ({
      ok: false,
      message: "refused",
    }));
    expect(h.view("a").status).toEqual({ kind: "error", message: "refused" });
    expect(h.view("b")).toEqual({ status: { kind: "idle" }, stale: false });
  });

  it("files a result under a key derived from it when asked to", async () => {
    // The sampling page's Design button: n and Ac are only known afterwards.
    const h = harness<{ n: number }>();
    await startRun(
      h.counter,
      h.store,
      null,
      async () => ({ ok: true, data: { n: 144 } }),
      (r) => `n=${r.n}`,
    );
    expect(h.view("n=144").status).toEqual({
      kind: "done",
      result: { n: 144 },
    });
    expect(h.view(null).status).toEqual({ kind: "idle" });
  });
});
