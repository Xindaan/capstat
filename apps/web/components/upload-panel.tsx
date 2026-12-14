"use client";

import { useCallback, useEffect, useId, useRef, useState } from "react";

import {
  ingestFile,
  type IngestColumn,
  type IngestResponse,
} from "@/lib/api-client";
import { callApi } from "@/lib/call-api";
import { columnStats, looksLikeRowIndex } from "@/lib/stats";
import { ErrorAlert } from "./error-alert";

type Status =
  | { kind: "idle" }
  | { kind: "uploading"; filename: string }
  | { kind: "done"; filename: string; result: IngestResponse }
  | { kind: "error"; message: string };

const ACCEPT = ".csv,.xlsx,.xlsm";

const numberFormat = new Intl.NumberFormat(undefined, {
  maximumSignificantDigits: 6,
});

export function UploadPanel({
  onSelect,
}: {
  /** Fires with the chosen numeric column, or null on reset / no selection. */
  onSelect?: (column: IngestColumn | null) => void;
}) {
  const [status, setStatus] = useState<Status>({ kind: "idle" });
  const [selected, setSelected] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const inputId = useId();
  // Numbers the uploads, as `startRun` in lib/use-computation.ts numbers runs:
  // only the newest may write, so a slow earlier upload cannot replace a later
  // one, and a reset discards whatever is still in flight (T-0124).
  const runs = useRef(0);

  const upload = useCallback(async (file: File) => {
    const mine = ++runs.current;
    setSelected(null);
    setStatus({ kind: "uploading", filename: file.name });
    const outcome = await callApi(
      () => ingestFile(file),
      "The file could not be ingested.",
      // This panel is a user's first contact with the API, so it is the one
      // place worth saying where to look. It used to be a private copy of the
      // whole error path; now only the sentence differs.
      "Could not reach the API. Is it running on the configured URL?",
    );
    if (mine !== runs.current) return; // a newer upload or a reset owns the panel
    if (!outcome.ok) {
      setStatus({ kind: "error", message: outcome.message });
      return;
    }
    setStatus({ kind: "done", filename: file.name, result: outcome.data });
    // Preselect a column so the panel is immediately useful -- but skip the
    // row index a spreadsheet usually starts with. Landing on it analyses the
    // row numbers, and nothing downstream objects, because 1, 2, 3 ... is
    // perfectly good numeric data. (This sits outside the request now: it used
    // to be inside the try, so a fault here reported the API as unreachable.)
    const measured = outcome.data.columns.find(
      (c) => !looksLikeRowIndex(c.values),
    );
    setSelected((measured ?? outcome.data.columns[0])?.name ?? null);
  }, []);

  const onFiles = useCallback(
    (files: FileList | null) => {
      const file = files?.[0];
      if (file) void upload(file);
    },
    [upload],
  );

  const onDrop = useCallback(
    (event: React.DragEvent) => {
      event.preventDefault();
      setDragging(false);
      onFiles(event.dataTransfer.files);
    },
    [onFiles],
  );

  const reset = useCallback(() => {
    runs.current += 1;
    setStatus({ kind: "idle" });
    setSelected(null);
    if (inputRef.current) inputRef.current.value = "";
  }, []);

  const busy = status.kind === "uploading";
  const result = status.kind === "done" ? status.result : null;
  const selectedColumn =
    result?.columns.find((c) => c.name === selected) ?? null;

  // Lift the chosen column so a parent can drive the capability dashboard; the
  // upload/parse state itself stays private to this component.
  useEffect(() => {
    onSelect?.(selectedColumn);
  }, [selectedColumn, onSelect]);

  return (
    <section className="flex flex-col gap-6" aria-label="Data upload">
      {/* Dropzone */}
      <label
        htmlFor={inputId}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
        className={[
          // no-print: the dropzone is an action, not part of the report.
          "no-print flex cursor-pointer flex-col items-center justify-center gap-2",
          "rounded-xl border-2 border-dashed px-6 py-12 text-center transition-colors",
          dragging
            ? "border-blue-500 bg-blue-500/5"
            : "border-foreground/20 hover:border-foreground/40",
          busy ? "pointer-events-none opacity-60" : "",
        ].join(" ")}
      >
        <input
          id={inputId}
          ref={inputRef}
          type="file"
          accept={ACCEPT}
          className="sr-only"
          disabled={busy}
          onChange={(e) => onFiles(e.target.files)}
        />
        <span className="text-base font-medium">
          {busy
            ? `Ingesting ${status.filename}…`
            : "Drop a CSV or Excel file, or click to browse"}
        </span>
        <span className="text-sm text-muted">
          .csv, .xlsx or .xlsm — parsed locally by your API, nothing is stored
        </span>
      </label>

      {/* Error */}
      {status.kind === "error" && <ErrorAlert message={status.message} />}

      {/* Result */}
      {result && (
        <div className="flex flex-col gap-5">
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <h2 className="text-sm font-medium text-foreground/70">
              Parsed{" "}
              <span className="font-mono text-foreground">
                {status.kind === "done" ? status.filename : ""}
              </span>{" "}
              — {result.n_rows} row{result.n_rows === 1 ? "" : "s"},{" "}
              {result.columns.length} numeric column
              {result.columns.length === 1 ? "" : "s"}
            </h2>
            <button
              type="button"
              onClick={reset}
              className="text-sm text-muted underline underline-offset-4 hover:text-foreground"
            >
              Upload another file
            </button>
          </div>

          {/* Ingestion warnings — the whole point of surfacing ingestion. */}
          {result.warnings.length > 0 && (
            <div className="rounded-lg border border-amber-500/40 bg-amber-500/10 px-4 py-3">
              <p className="mb-1 text-sm font-medium text-amber-700 dark:text-amber-300">
                Ingestion notes
              </p>
              <ul className="list-disc space-y-1 pl-5 text-sm text-amber-800 dark:text-amber-200/90">
                {result.warnings.map((w, i) => (
                  <li key={i} data-code={w.code}>
                    {w.message}
                  </li>
                ))}
              </ul>
              {result.ignored_columns.length > 0 && (
                <div className="mt-2 flex flex-wrap items-center gap-1.5 text-xs text-amber-800/80 dark:text-amber-200/70">
                  <span>Ignored:</span>
                  {result.ignored_columns.map((name) => (
                    <span
                      key={name}
                      className="rounded bg-amber-500/20 px-1.5 py-0.5 font-mono"
                    >
                      {name}
                    </span>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* Column selection */}
          {result.columns.length > 0 ? (
            <fieldset className="flex flex-col gap-2">
              <legend className="mb-1 text-sm font-medium text-foreground/70">
                Choose the column to analyse
              </legend>
              <div className="grid gap-2 sm:grid-cols-2">
                {result.columns.map((col) => (
                  <ColumnOption
                    key={col.name}
                    column={col}
                    checked={selected === col.name}
                    onSelect={() => setSelected(col.name)}
                  />
                ))}
              </div>
            </fieldset>
          ) : (
            <p className="text-sm text-foreground/60">
              No numeric columns were found in this file.
            </p>
          )}

          {selectedColumn && <ColumnSummary column={selectedColumn} />}
        </div>
      )}
    </section>
  );
}

function ColumnOption({
  column,
  checked,
  onSelect,
}: {
  column: IngestColumn;
  checked: boolean;
  onSelect: () => void;
}) {
  return (
    <label
      className={[
        "flex cursor-pointer items-center justify-between gap-3 rounded-lg border px-3 py-2.5 transition-colors",
        checked
          ? "border-blue-500 bg-blue-500/10"
          : "border-foreground/15 hover:border-foreground/30",
      ].join(" ")}
    >
      <span className="flex items-center gap-2.5 truncate">
        <input
          type="radio"
          name="analysis-column"
          className="accent-blue-500"
          checked={checked}
          onChange={onSelect}
        />
        <span className="truncate font-mono text-sm">{column.name}</span>
      </span>
      <span className="flex shrink-0 items-center gap-2 text-xs text-muted">
        <span>{column.values.length} values</span>
        {column.dropped_missing > 0 && (
          <span className="rounded bg-amber-500/20 px-1.5 py-0.5 text-amber-700 dark:text-amber-300">
            −{column.dropped_missing}
          </span>
        )}
      </span>
    </label>
  );
}

function ColumnSummary({ column }: { column: IngestColumn }) {
  if (column.values.length === 0) {
    return (
      <p className="text-sm text-foreground/60">
        Column <span className="font-mono">{column.name}</span> has no usable
        values.
      </p>
    );
  }
  const { min, max, mean } = columnStats(column.values);
  const rowIndex = looksLikeRowIndex(column.values);
  return (
    <div className="rounded-lg border border-foreground/15 p-4">
      <p className="mb-3 text-sm font-medium">
        <span className="font-mono">{column.name}</span>{" "}
        <span className="text-muted">— selected</span>
      </p>
      <dl className="grid grid-cols-2 gap-x-6 gap-y-2 text-sm sm:grid-cols-4">
        <Stat label="n" value={String(column.values.length)} />
        <Stat label="min" value={numberFormat.format(min)} />
        <Stat label="max" value={numberFormat.format(max)} />
        <Stat label="mean" value={numberFormat.format(mean)} />
      </dl>
      {rowIndex ? (
        <p className="mt-3 rounded border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-xs text-amber-800 dark:text-amber-200/90">
          These values run {numberFormat.format(min)},{" "}
          {numberFormat.format(min + 1)}, {numberFormat.format(min + 2)} … —
          this looks like a row number, not a measurement. Analysing it will
          produce indices that are arithmetically correct and meaningless. Pick
          the column you actually measured.
        </p>
      ) : (
        <p className="mt-3 text-xs text-muted">
          Ready for the capability report and the control charts below.
        </p>
      )}
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex flex-col">
      <dt className="text-xs uppercase tracking-wide text-muted">{label}</dt>
      <dd className="font-mono tabular-nums">{value}</dd>
    </div>
  );
}
