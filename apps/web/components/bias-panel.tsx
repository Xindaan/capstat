"use client";

import { useEffect, useState } from "react";

import { biasStudy, type BiasReport } from "@/lib/api-client";
import { readDecimal, readNumberList } from "@/lib/numbers";
import { ErrorAlert } from "./error-alert";
import { NumericInput, ReadingsNote } from "./numeric-input";
import { callApi } from "@/lib/call-api";

const EXAMPLE = "36.1, 35.9, 36.0, 36.05, 35.95, 36.2, 35.85, 36.0, 36.1, 35.9";

type Status =
  | { kind: "idle" }
  | { kind: "computing" }
  | { kind: "done"; result: BiasReport }
  | { kind: "error"; message: string };

function fmt(v: number | null | undefined, d = 4): string {
  return v == null || Number.isNaN(v) ? "—" : v.toFixed(d);
}

export interface BiasInputs {
  readings: string;
  reference: string;
}

export const EXAMPLE_BIAS_INPUTS: BiasInputs = {
  readings: EXAMPLE,
  reference: "36",
};

export function BiasPanel({
  initial = EXAMPLE_BIAS_INPUTS,
  onInputsChange,
}: {
  initial?: BiasInputs;
  onInputsChange?: (inputs: BiasInputs) => void;
} = {}) {
  const [readings, setReadings] = useState(initial.readings);
  const [reference, setReference] = useState(initial.reference);

  useEffect(() => {
    onInputsChange?.({ readings, reference });
  }, [readings, reference, onInputsChange]);
  const [status, setStatus] = useState<Status>({ kind: "idle" });

  const list = readNumberList(readings);
  const values = list.ok ? list.value.values : null;
  const refRead = readDecimal(reference);
  const ref = refRead.ok ? refRead.value : null;
  const valid = values != null && values.length >= 2 && ref != null;

  const compute = async () => {
    if (!valid) return;
    setStatus({ kind: "computing" });
    const outcome = await callApi(
      () => biasStudy(values, ref),
      "Bias could not be computed.",
    );
    if (!outcome.ok) {
      setStatus({ kind: "error", message: outcome.message });
      return;
    }
    setStatus({ kind: "done", result: outcome.data });
  };

  const result = status.kind === "done" ? status.result : null;

  return (
    <section className="flex flex-col gap-4" aria-label="Bias study">
      <div>
        <h2 className="text-lg font-medium">Bias</h2>
        <p className="text-sm text-foreground/60">
          Measure one part whose true value you know, several times. Is the
          average significantly off it?
        </p>
      </div>

      <div className="flex flex-col gap-3 sm:flex-row sm:items-start">
        <label className="flex flex-1 flex-col gap-1">
          <span className="text-xs uppercase tracking-wide text-muted">
            Readings
          </span>
          <textarea
            value={readings}
            onChange={(e) => setReadings(e.target.value)}
            rows={3}
            className="rounded-lg border border-foreground/20 bg-transparent p-3 font-mono text-sm tabular-nums focus:border-foreground/50 focus:outline-none"
          />
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-xs uppercase tracking-wide text-muted">
            Reference
          </span>
          <NumericInput
            aria-label="Reference"
            value={reference}
            onChange={setReference}
            className="h-10 w-28 rounded-lg border border-foreground/20 bg-transparent px-3 text-sm tabular-nums focus:border-foreground/50 focus:outline-none"
          />
        </label>
      </div>

      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={() => void compute()}
          disabled={!valid || status.kind === "computing"}
          className="h-10 rounded-lg bg-foreground px-4 text-sm font-medium text-background transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-40"
        >
          {status.kind === "computing" ? "Computing…" : "Compute bias"}
        </button>
        <ReadingsNote read={list} />
        {!valid && (list.ok || list.empty) && (
          <span className="text-xs text-amber-700 dark:text-amber-400">
            Need at least two numeric readings and a numeric reference.
          </span>
        )}
      </div>

      {status.kind === "error" && <ErrorAlert message={status.message} />}

      {result && (
        <div className="flex flex-col gap-3">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <Stat
              label="Bias"
              value={fmt(result.bias)}
              big
              tone={
                result.bias_significant
                  ? "text-red-600 dark:text-red-400"
                  : undefined
              }
            />
            {/* Not green when the test is not significant (MSA-6): an interval
                that straddles zero is no evidence of bias, not evidence of
                none -- with three readings it straddles almost anything. */}
            <Stat
              label="Verdict"
              value={result.bias_significant ? "Biased" : "Not detected"}
              tone={
                result.bias_significant
                  ? "text-red-600 dark:text-red-400"
                  : undefined
              }
            />
            <Stat label="Repeatability" value={fmt(result.repeatability)} />
            <Stat label="p-value" value={fmt(result.p_value, 4)} />
          </div>
          <p className="text-xs text-muted">
            95% interval for the bias: [{fmt(result.ci_lower)},{" "}
            {fmt(result.ci_upper)}] —{" "}
            {result.bias_significant
              ? "it excludes zero, so the bias is real."
              : `it straddles zero, so ${result.n} readings show no bias — but a bias anywhere inside that interval would have gone unseen too.`}
          </p>
          {result.warnings.length > 0 && (
            <ul className="list-disc space-y-1 rounded-lg border border-amber-500/40 bg-amber-500/10 px-4 py-3 pl-8 text-sm text-amber-800 dark:text-amber-200/90">
              {result.warnings.map((w, i) => (
                <li key={i} data-code={w.code}>
                  {w.message}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </section>
  );
}

function Stat({
  label,
  value,
  tone,
  big = false,
}: {
  label: string;
  value: string;
  tone?: string;
  big?: boolean;
}) {
  return (
    <div className="rounded-lg border border-foreground/15 p-3">
      <div className="text-xs uppercase tracking-wide text-muted">{label}</div>
      <div
        className={[
          "font-mono tabular-nums",
          big ? "text-xl" : "text-lg",
          tone ?? "text-foreground",
        ].join(" ")}
      >
        {value}
      </div>
    </div>
  );
}
