"use client";

import { useEffect, useState } from "react";

import {
  designSamplingPlan,
  evaluateSamplingPlan,
  inspectLot,
  samplingOcCurve,
  type LotDecision,
  type OCCurve,
  type SamplingModel,
  type SamplingPlan,
  type SamplingPlanInput,
  type SamplingPlanReport,
} from "@/lib/api-client";
import { callApi, type ApiOutcome } from "@/lib/call-api";
import { readCount, readDecimal } from "@/lib/numbers";
import { useComputation } from "@/lib/use-computation";

import { OcCurveChart } from "./oc-curve-chart";
import { ErrorAlert } from "./error-alert";
import { NumericInput } from "./numeric-input";
import { StaleNote } from "./stale-note";

// The AccSamplingDesign vignette's worked example: 1 % acceptable at 2 %
// producer's risk, 5 % rejectable at 15 % consumer's risk. It designs to
// n = 144, Ac = 4 — a number the core's reference tests assert exactly, so the
// page reproduces a published result on first load rather than a plausible one.
export interface SamplingPlanInputs {
  aql: string;
  ltpd: string;
  producerRisk: string;
  consumerRisk: string;
  lotSize: string;
  sampleSize: string;
  acceptanceNumber: string;
  model: SamplingModel;
  defectives: string;
}

const EXAMPLE: SamplingPlanInputs = {
  aql: "1",
  ltpd: "5",
  producerRisk: "2",
  consumerRisk: "15",
  lotSize: "5000",
  sampleSize: "144",
  acceptanceNumber: "4",
  model: "binomial",
  defectives: "2",
};

export const EXAMPLE_PLAN_INPUTS = EXAMPLE;

/** What one "Design" / "Judge" produces: the report and its OC curve. */
interface Judged {
  report: SamplingPlanReport;
  curve: OCCurve;
}

function fmt(v: number | null | undefined, d = 4): string {
  return v == null || Number.isNaN(v) ? "—" : v.toFixed(d);
}

function pct(v: number | null | undefined, d = 2): string {
  return v == null || Number.isNaN(v) ? "—" : (v * 100).toFixed(d);
}

/**
 * A risk is comfortable, borderline, or bad — never an inline conditional.
 * With no target to judge against (the field is empty or unreadable) it is not
 * coloured at all; it used to fall back to a hidden 5 % / 10 % (T-0101).
 */
function riskTone(risk: number | null, allowed: number | null): string {
  if (risk == null || Number.isNaN(risk) || allowed == null) {
    return "text-muted";
  }
  if (risk <= allowed) return "text-emerald-700 dark:text-emerald-400";
  if (risk <= allowed * 1.5) return "text-amber-700 dark:text-amber-400";
  return "text-red-600 dark:text-red-400";
}

/** Percent in the box, fraction on the wire. Returns null when unusable. */
function asFraction(text: string): number | null {
  const read = readDecimal(text);
  if (!read.ok || read.value < 0 || read.value > 100) return null;
  return read.value / 100;
}

function asCount(text: string, minimum: number): number | null {
  const read = readCount(text, { min: minimum });
  return read.ok ? read.value : null;
}

/**
 * The plan a request may carry, taken from the plan a report describes.
 *
 * The report's plan is an *output* (`SamplingPlanOut`) and has a derived field,
 * `rejection_number`, that the request model (`SamplingPlanIn`, which forbids
 * extra fields) does not accept. Passing the whole object on compiled -- an
 * object that arrives through a variable is checked structurally, so extra
 * keys are fine to tsc -- and was answered with a 422 on every click
 * (T-0099, WEB-3). So the three input fields are picked out by name.
 */
function asPlanInput(plan: SamplingPlan): SamplingPlanInput {
  return {
    sample_size: plan.sample_size,
    acceptance_number: plan.acceptance_number,
    lot_size: plan.lot_size,
  };
}

export function AcceptanceSamplingPanel({
  initial = EXAMPLE,
  onInputsChange,
}: {
  initial?: SamplingPlanInputs;
  onInputsChange?: (inputs: SamplingPlanInputs) => void;
} = {}) {
  const [aqlText, setAqlText] = useState(initial.aql);
  const [ltpdText, setLtpdText] = useState(initial.ltpd);
  const [producerText, setProducerText] = useState(initial.producerRisk);
  const [consumerText, setConsumerText] = useState(initial.consumerRisk);
  const [lotText, setLotText] = useState(initial.lotSize);
  const [sampleText, setSampleText] = useState(initial.sampleSize);
  const [acceptText, setAcceptText] = useState(initial.acceptanceNumber);
  const [model, setModel] = useState<SamplingModel>(initial.model);
  const [defectivesText, setDefectivesText] = useState(initial.defectives);

  useEffect(() => {
    onInputsChange?.({
      aql: aqlText,
      ltpd: ltpdText,
      producerRisk: producerText,
      consumerRisk: consumerText,
      lotSize: lotText,
      sampleSize: sampleText,
      acceptanceNumber: acceptText,
      model,
      defectives: defectivesText,
    });
  }, [
    aqlText,
    ltpdText,
    producerText,
    consumerText,
    lotText,
    sampleText,
    acceptText,
    model,
    defectivesText,
    onInputsChange,
  ]);

  const aql = asFraction(aqlText);
  const ltpd = asFraction(ltpdText);
  const producerRisk = asFraction(producerText);
  const consumerRisk = asFraction(consumerText);
  const lotSize = lotText.trim() === "" ? null : asCount(lotText, 1);
  const sampleSize = asCount(sampleText, 1);
  const acceptanceNumber = asCount(acceptText, 0);
  const defectives = asCount(defectivesText, 0);

  const levelsOrdered = aql != null && ltpd != null && aql < ltpd;
  const risksValid =
    producerRisk != null &&
    consumerRisk != null &&
    producerRisk > 0 &&
    producerRisk < 1 &&
    consumerRisk > 0 &&
    consumerRisk < 1;
  const lotValid = lotText.trim() === "" || lotSize != null;
  const canDesign = levelsOrdered && risksValid && lotValid;
  const planValid = sampleSize != null && acceptanceNumber != null;
  const canEvaluate = planValid && levelsOrdered && lotValid;

  // Everything the report is computed from -- and judged against, for the risk
  // cards' colours. The report is shown only while this still matches the
  // inputs it was computed for (T-0101; lib/use-computation.ts).
  const reportKeyOf = (n: number | null, ac: number | null) =>
    JSON.stringify({
      aql,
      ltpd,
      producerRisk,
      consumerRisk,
      lotSize,
      model,
      sampleSize: n,
      acceptanceNumber: ac,
    });
  const reportKey = canEvaluate
    ? reportKeyOf(sampleSize, acceptanceNumber)
    : null;
  const { status, stale, run } = useComputation<Judged>(reportKey);
  const busy = status.kind === "computing";

  // The lot decision is a result of the report AND the defectives count.
  const decisionKey =
    status.kind === "done" && defectives != null
      ? JSON.stringify({ reportKey, defectives })
      : null;
  const decisionRun = useComputation<LotDecision>(decisionKey);

  const plan = planValid
    ? {
        sample_size: sampleSize,
        acceptance_number: acceptanceNumber,
        lot_size: lotSize,
      }
    : null;

  /** The report and the OC curve for one plan, as one outcome. */
  const judge = async (
    judged: { sample_size: number; acceptance_number: number },
    aqlNow: number,
    ltpdNow: number,
    lot: number | null,
    failure: string,
    curveFailure: string,
  ): Promise<ApiOutcome<Judged>> => {
    // Picked by name, not spread: `judged` may be the API's own plan, which
    // carries `rejection_number` and would be refused (T-0099).
    const withLot = {
      sample_size: judged.sample_size,
      acceptance_number: judged.acceptance_number,
      lot_size: lot,
    };
    const [evaluated, curved] = await Promise.all([
      callApi(
        () => evaluateSamplingPlan(withLot, aqlNow, ltpdNow, model),
        failure,
      ),
      callApi(() => samplingOcCurve(withLot, model), curveFailure),
    ]);
    if (!evaluated.ok) return evaluated;
    if (!curved.ok) return curved;
    return { ok: true, data: { report: evaluated.data, curve: curved.data } };
  };

  const evaluate = async () => {
    if (plan == null || aql == null || ltpd == null) return;
    await run(() =>
      judge(
        plan,
        aql,
        ltpd,
        lotSize,
        "The plan could not be judged.",
        "The OC curve could not be drawn.",
      ),
    );
  };

  const design = async () => {
    if (!canDesign || aql == null || ltpd == null) return;
    if (producerRisk == null || consumerRisk == null) return;
    // The plan is only known once the API has designed it, so the result is
    // filed under the key of the designed plan -- which is also what the live
    // fields read once n and Ac have been filled in below.
    await run(
      async () => {
        const designed = await callApi(
          () =>
            designSamplingPlan({
              aql,
              ltpd,
              producerRisk,
              consumerRisk,
              model,
              lotSize,
            }),
          "No plan could be designed.",
        );
        if (!designed.ok) return designed;
        const judged = await judge(
          designed.data,
          aql,
          ltpd,
          lotSize,
          "The designed plan could not be judged.",
          "The designed plan could not be judged.",
        );
        // Filled in only once the whole result exists. Doing it earlier moved
        // the live key while the request was still running, so a failure after
        // the design step would have been filed under inputs that had already
        // changed and never been shown.
        if (judged.ok) {
          setSampleText(String(designed.data.sample_size));
          setAcceptText(String(designed.data.acceptance_number));
        }
        return judged;
      },
      (r) =>
        reportKeyOf(r.report.plan.sample_size, r.report.plan.acceptance_number),
    );
  };

  /**
   * Judge a lot against the plan the report describes -- not against a plan
   * rebuilt from the live fields.
   *
   * Those two used to be the same thing until the user touched an input, and
   * then they were not: clearing "Sample size n" made the derived plan null, so
   * the click returned silently while the button stayed enabled (T-0061). The
   * decision belongs to the plan on screen; taking it from the report also
   * means there is no null case left to fall through.
   *
   * A failed decision is reported beside the Decide box, never as the panel's
   * error: it says nothing about the plan, so it must not replace the report
   * the user is reading (T-0099).
   */
  const decide = async (judged: SamplingPlan) => {
    if (defectives == null) return;
    await decisionRun.run(() =>
      callApi(
        () => inspectLot(asPlanInput(judged), defectives, model),
        "The lot could not be judged.",
      ),
    );
  };

  const decision =
    decisionRun.status.kind === "done" ? decisionRun.status.result : null;
  const decisionError =
    decisionRun.status.kind === "error" ? decisionRun.status.message : null;

  const report = status.kind === "done" ? status.result.report : null;
  const curve = status.kind === "done" ? status.result.curve : null;

  return (
    <section className="flex flex-col gap-6" aria-label="Acceptance sampling">
      <div className="flex flex-col gap-3">
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Field
            label="AQL %"
            value={aqlText}
            onChange={setAqlText}
            hint="Acceptable quality"
          />
          <Field
            label="LTPD %"
            value={ltpdText}
            onChange={setLtpdText}
            hint="Rejectable quality"
          />
          <Field
            label="Producer risk %"
            value={producerText}
            onChange={setProducerText}
            hint="Alpha"
          />
          <Field
            label="Consumer risk %"
            value={consumerText}
            onChange={setConsumerText}
            hint="Beta"
          />
        </div>

        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Field
            label="Lot size"
            value={lotText}
            onChange={setLotText}
            hint="Blank = treat as large"
            kind="integer"
          />
          <Field
            label="Sample size n"
            value={sampleText}
            onChange={setSampleText}
            kind="integer"
          />
          <Field
            label="Accept on Ac"
            value={acceptText}
            onChange={setAcceptText}
            kind="integer"
          />
          <label className="no-print flex flex-col gap-1">
            <span className="text-xs uppercase tracking-wide text-muted">
              Model
            </span>
            <select
              aria-label="Sampling model"
              value={model}
              onChange={(e) => setModel(e.target.value as SamplingModel)}
              className="h-10 rounded-lg border border-foreground/20 bg-transparent px-2 text-sm focus:border-foreground/50 focus:outline-none"
            >
              <option value="binomial">Binomial (Type B)</option>
              <option value="hypergeometric">Hypergeometric (Type A)</option>
              <option value="poisson">Poisson</option>
            </select>
          </label>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <button
          type="button"
          onClick={() => void design()}
          disabled={!canDesign || busy}
          className="h-10 rounded-lg bg-foreground px-4 text-sm font-medium text-background transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-40"
        >
          {busy ? "Computing…" : "Design the plan"}
        </button>
        <button
          type="button"
          onClick={() => void evaluate()}
          disabled={!canEvaluate || busy}
          className="h-10 rounded-lg border border-foreground/25 px-4 text-sm font-medium transition-opacity hover:opacity-80 disabled:cursor-not-allowed disabled:opacity-40"
        >
          Judge this plan
        </button>
        {!levelsOrdered && (
          <span className="text-xs text-amber-700 dark:text-amber-400">
            The AQL must be a percentage below the LTPD.
          </span>
        )}
        {levelsOrdered && !risksValid && (
          <span className="text-xs text-amber-700 dark:text-amber-400">
            Both risks must be percentages above 0 and below 100.
          </span>
        )}
      </div>

      <StaleNote show={stale} />

      {status.kind === "error" && <ErrorAlert message={status.message} />}

      {report && curve && (
        <div className="flex flex-col gap-4">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <Card
              label="Sample size"
              value={String(report.plan.sample_size)}
              emphasize
            />
            <Card
              label="Accept on"
              value={`${report.plan.acceptance_number} or fewer`}
            />
            <Card
              label="Producer risk"
              value={pct(report.producer_risk)}
              suffix=" %"
              tone={riskTone(report.producer_risk, producerRisk)}
            />
            <Card
              label="Consumer risk"
              value={pct(report.consumer_risk)}
              suffix=" %"
              tone={riskTone(report.consumer_risk, consumerRisk)}
            />
          </div>
          {/* A colour has to say what it means, on screen and on paper
              (UX-14); the bands are riskTone's, stated in words. */}
          <p className="text-xs text-muted" data-testid="risk-legend">
            Risk colours compare each risk with the one you allowed: green at or
            below it, amber up to one and a half times it, red beyond.
          </p>

          <div className="rounded-lg border border-foreground/15 p-4">
            <OcCurveChart
              fractionDefective={curve.fraction_defective}
              probabilityAccept={curve.probability_accept}
              aql={report.aql}
              ltpd={report.ltpd}
            />
          </div>

          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <Card
              label="Indifference quality"
              value={pct(report.indifference_quality)}
              suffix=" %"
            />
            <Card
              label="Limiting quality"
              value={pct(report.limiting_quality)}
              suffix=" %"
              tone={
                report.limiting_quality > report.ltpd
                  ? "text-amber-700 dark:text-amber-400"
                  : undefined
              }
            />
            <Card
              label="AOQL"
              value={report.aoql ? pct(report.aoql.aoql) : "—"}
              suffix={report.aoql ? " %" : ""}
            />
            <Card label="Inspected per lot" value={fmt(report.ati_at_aql, 1)} />
          </div>

          <p className="text-xs text-muted">
            At the AQL the plan accepts {pct(report.probability_accept_at_aql)}{" "}
            % of lots; at the LTPD it still accepts{" "}
            {pct(report.probability_accept_at_ltpd)} %. It is a coin flip at{" "}
            {pct(report.indifference_quality)} % defective. Its limiting quality
            — ISO 2859-1&apos;s LQ, the quality it still accepts one time in ten
            — is {pct(report.limiting_quality)} %.
            {report.aoql &&
              ` The AOQL occurs at ${pct(report.aoql.at_fraction_defective)} % incoming.`}
          </p>

          <div className="flex flex-col gap-2 rounded-lg border border-foreground/15 p-4">
            <span className="text-xs uppercase tracking-wide text-muted">
              Decide a lot
            </span>
            <div className="flex flex-wrap items-center gap-3">
              <label className="flex items-center gap-2 text-sm">
                <span className="text-foreground/60">Defectives found</span>
                <NumericInput
                  aria-label="Defectives found in the sample"
                  kind="integer"
                  min={0}
                  value={defectivesText}
                  onChange={setDefectivesText}
                  className="h-9 w-24 rounded-lg border border-foreground/20 bg-transparent px-3 text-sm tabular-nums focus:border-foreground/50 focus:outline-none"
                />
              </label>
              <button
                type="button"
                onClick={() => void decide(report.plan)}
                disabled={defectives == null}
                className="h-9 rounded-lg border border-foreground/25 px-3 text-sm font-medium transition-opacity hover:opacity-80 disabled:cursor-not-allowed disabled:opacity-40"
              >
                Decide the lot
              </button>
              {decision && (
                <span
                  className={[
                    "font-mono text-sm",
                    decision.accepted
                      ? "text-emerald-700 dark:text-emerald-400"
                      : "text-red-600 dark:text-red-400",
                  ].join(" ")}
                >
                  {decision.accepted ? "Accept" : "Reject"}
                </span>
              )}
            </div>
            {decisionError && <ErrorAlert message={decisionError} />}
            {decision && (
              <ul className="list-disc space-y-1 pl-5 text-xs text-foreground/60">
                {decision.warnings.map((w, i) => (
                  <li key={i} data-code={w.code}>
                    {w.message}
                  </li>
                ))}
              </ul>
            )}
          </div>

          {report.warnings.length > 0 && (
            <ul className="list-disc space-y-1 rounded-lg border border-amber-500/40 bg-amber-500/10 px-4 py-3 pl-8 text-sm text-amber-800 dark:text-amber-200/90">
              {report.warnings.map((w, i) => (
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

function Field({
  label,
  value,
  onChange,
  hint,
  kind = "decimal",
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  hint?: string;
  kind?: "decimal" | "integer";
}) {
  return (
    <label className="flex flex-col gap-1">
      <span className="text-xs uppercase tracking-wide text-muted">
        {label}
      </span>
      <NumericInput
        aria-label={label}
        kind={kind}
        value={value}
        onChange={onChange}
        className="h-10 rounded-lg border border-foreground/20 bg-transparent px-3 text-sm tabular-nums focus:border-foreground/50 focus:outline-none"
      />
      {hint && <span className="text-[11px] text-muted">{hint}</span>}
    </label>
  );
}

function Card({
  label,
  value,
  suffix,
  tone,
  emphasize = false,
}: {
  label: string;
  value: string;
  suffix?: string;
  tone?: string;
  emphasize?: boolean;
}) {
  return (
    <div className="rounded-lg border border-foreground/15 p-3">
      <div className="text-xs uppercase tracking-wide text-muted">{label}</div>
      <div
        className={[
          "font-mono tabular-nums",
          emphasize ? "text-2xl" : "text-xl",
          tone ?? "text-foreground",
        ].join(" ")}
      >
        {value}
        {suffix && value !== "—" ? suffix : ""}
      </div>
    </div>
  );
}
