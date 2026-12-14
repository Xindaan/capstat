import type { Page } from "@playwright/test";

import { test, expect } from "./fixtures";

import { answerLate, gotoReady, requestDuring } from "./support";

// Faithful-shaped SamplingPlanOut / SamplingPlanReportOut / OCCurveOut /
// LotDecisionOut. The page is pre-filled with the published example that
// designs to n = 144, Ac = 4, so a single click posts real inputs and these
// stand in for the API's replies.
const PLAN = {
  sample_size: 144,
  acceptance_number: 4,
  lot_size: 5000,
  rejection_number: 5,
};

const REPORT = {
  plan: PLAN,
  model: "binomial",
  aql: 0.01,
  ltpd: 0.05,
  producer_risk: 0.01534843,
  consumer_risk: 0.1487162,
  probability_accept_at_aql: 0.98465157,
  probability_accept_at_ltpd: 0.1487162,
  indifference_quality: 0.03242,
  limiting_quality: 0.0455,
  aoql: { aoql: 0.0182, at_fraction_defective: 0.0243 },
  ati_at_aql: 218.5,
  warnings: [
    {
      code: "mock.aoq-the-aoql-and-ati-describe-rectifying",
      message:
        "AOQ, the AOQL and ATI describe rectifying inspection -- rejected lots screened 100 % and their defectives replaced. Without that screening they do not apply.",
    },
    {
      code: "mock.the-aoql-0-0182-is-the-worst-average-out",
      message:
        "the AOQL (0.0182) is the worst *average* outgoing quality over a stream of lots. Individual outgoing lots can be worse; it bounds no single lot.",
    },
  ],
};

const CURVE = {
  plan: PLAN,
  model: "binomial",
  fraction_defective: [0.0, 0.01, 0.02, 0.03, 0.05, 0.08],
  probability_accept: [1.0, 0.98465157, 0.81, 0.5656415, 0.1487162, 0.004],
};

const DECISION = {
  plan: PLAN,
  defectives: 2,
  accepted: true,
  sample_fraction_defective: 0.0139,
  warnings: [
    {
      code: "mock.accepting-this-lot-is-a-decision-about-a",
      message:
        "accepting this lot is a decision about a stream of lots, not evidence that this lot is good: a plan is chosen so that lots as bad as the LTPD are usually caught, and 'usually' is the whole guarantee.",
    },
  ],
};

const json = (body: unknown) => ({
  status: 200,
  contentType: "application/json",
  body: JSON.stringify(body),
});

async function mockApi(page: Page) {
  // One route per endpoint the page calls: an unmocked fetch would hang, since
  // no Python backend runs during e2e.
  await page.route("**/compute/acceptance-sampling/design", (r) =>
    r.fulfill(json(PLAN)),
  );
  await page.route("**/compute/acceptance-sampling/evaluate", (r) =>
    r.fulfill(json(REPORT)),
  );
  await page.route("**/compute/acceptance-sampling/oc-curve", (r) =>
    r.fulfill(json(CURVE)),
  );
  await page.route("**/compute/acceptance-sampling/inspect", (r) =>
    r.fulfill(json(DECISION)),
  );
}

test("acceptance sampling: design the pre-filled plan and show the risks", async ({
  page,
}) => {
  await mockApi(page);
  await gotoReady(page, "/acceptance-sampling");

  await page.getByRole("button", { name: "Design the plan" }).click();

  // exact: getByText matches case-insensitive substrings, and both the input
  // label ("Sample size n") and the intro prose contain these words. Only the
  // result card is exactly "Sample size", and the card is what the click made.
  await expect(page.getByText("Sample size", { exact: true })).toBeVisible();
  // exact: the intro paragraph mentions n = 144 too.
  await expect(page.getByText("144", { exact: true })).toBeVisible();
  await expect(page.getByText("4 or fewer")).toBeVisible();
  // exact: the input labels above are "Producer risk %" / "Consumer risk %";
  // these two are the result cards, which is what the click produced.
  await expect(page.getByText("Producer risk", { exact: true })).toBeVisible();
  await expect(page.getByText("Consumer risk", { exact: true })).toBeVisible();
  // The risk colours are explained in words (UX-14).
  await expect(page.getByTestId("risk-legend")).toContainText(
    "amber up to one and a half times it",
  );
  // The OC curve is the substance of the page, and it is an SVG. Scope the
  // locator to the panel: Next's dev overlay injects SVGs of its own.
  await expect(
    page.locator('[aria-label="Acceptance sampling"] svg').first(),
  ).toBeVisible();
  // The warning that the AOQL bounds no single lot must survive to the page.
  await expect(page.getByText(/bounds no single lot/)).toBeVisible();
});

test("acceptance sampling: the plan actually posted is the one on screen", async ({
  page,
}) => {
  const requested: unknown[] = [];
  await mockApi(page);
  await page.route("**/compute/acceptance-sampling/evaluate", async (r) => {
    requested.push(r.request().postDataJSON());
    await r.fulfill(json(REPORT));
  });
  await gotoReady(page, "/acceptance-sampling");

  await page.getByRole("button", { name: "Judge this plan" }).click();

  // Percent in the boxes, fractions on the wire: the conversion is the one
  // place a unit slip would be invisible in the rendered output.
  expect(requested.at(-1)).toEqual({
    plan: { sample_size: 144, acceptance_number: 4, lot_size: 5000 },
    aql: 0.01,
    ltpd: 0.05,
    model: "binomial",
  });
});

test("acceptance sampling: a lot decision is accept or reject, and says so", async ({
  page,
}) => {
  await mockApi(page);
  await gotoReady(page, "/acceptance-sampling");
  await page.getByRole("button", { name: "Judge this plan" }).click();

  await page.getByRole("button", { name: "Decide the lot" }).click();

  await expect(page.getByText("Accept", { exact: true })).toBeVisible();
  await expect(
    page.getByText(/not evidence that this lot is good/),
  ).toBeVisible();
});

test("acceptance sampling is reachable from the nav", async ({ page }) => {
  await gotoReady(page, "/");
  await page.getByRole("link", { name: "Acceptance sampling" }).click();
  await expect(page).toHaveURL(/\/acceptance-sampling$/);
  await expect(
    page.getByRole("button", { name: "Design the plan" }),
  ).toBeVisible();
});

test("acceptance sampling prints its report without the controls", async ({
  page,
}) => {
  await mockApi(page);
  await gotoReady(page, "/acceptance-sampling");
  await page.getByRole("button", { name: "Design the plan" }).click();
  await expect(page.getByText("4 or fewer")).toBeVisible();

  // The app's own navigation, by name: the dev overlay brings a <nav> of its
  // own, and a bare "nav" locator then matches two elements (T-0123). Visible
  // first, so the print check below cannot pass on an empty match.
  const nav = page.locator('nav[aria-label="Main"]');
  await expect(nav).toBeVisible();

  await page.emulateMedia({ media: "print" });

  await expect(nav).toBeHidden();
  await expect(
    page.getByRole("button", { name: "Design the plan" }),
  ).toBeHidden();
  await expect(page.getByLabel("Sampling model")).toBeHidden();
  // The result and its chart are what the printed page is for.
  await expect(page.getByText("4 or fewer")).toBeVisible();
  await expect(
    page.locator('[aria-label="Acceptance sampling"] svg').first(),
  ).toBeVisible();
});

// Faithful-shaped SchemeHistoryOut for the switching-rules panel. The example
// series tightens at lot 6 and earns normal inspection back at lot 12.
const SCHEME = {
  steps: [
    {
      lot: 1,
      accepted: true,
      severity: "normal",
      severity_after: "normal",
      switching_score: 2,
      switched: false,
    },
    {
      lot: 2,
      accepted: true,
      severity: "normal",
      severity_after: "normal",
      switching_score: 4,
      switched: false,
    },
    {
      lot: 3,
      accepted: false,
      severity: "normal",
      severity_after: "normal",
      switching_score: 0,
      switched: false,
    },
    {
      lot: 4,
      accepted: true,
      severity: "normal",
      severity_after: "normal",
      switching_score: 2,
      switched: false,
    },
    {
      lot: 5,
      accepted: true,
      severity: "normal",
      severity_after: "normal",
      switching_score: 4,
      switched: false,
    },
    {
      lot: 6,
      accepted: false,
      severity: "normal",
      severity_after: "tightened",
      switching_score: 0,
      switched: true,
    },
    {
      lot: 7,
      accepted: true,
      severity: "tightened",
      severity_after: "tightened",
      switching_score: null,
      switched: false,
    },
    {
      lot: 8,
      accepted: true,
      severity: "tightened",
      severity_after: "tightened",
      switching_score: null,
      switched: false,
    },
    {
      lot: 9,
      accepted: true,
      severity: "tightened",
      severity_after: "tightened",
      switching_score: null,
      switched: false,
    },
    {
      lot: 10,
      accepted: true,
      severity: "tightened",
      severity_after: "tightened",
      switching_score: null,
      switched: false,
    },
    {
      lot: 11,
      accepted: true,
      severity: "tightened",
      severity_after: "normal",
      switching_score: null,
      switched: true,
    },
    {
      lot: 12,
      accepted: true,
      severity: "normal",
      severity_after: "normal",
      switching_score: 2,
      switched: false,
    },
    {
      lot: 13,
      accepted: true,
      severity: "normal",
      severity_after: "normal",
      switching_score: 4,
      switched: false,
    },
  ],
  final_severity: "normal",
  rules: {
    tighten_on_non_acceptable: 2,
    within_consecutive_lots: 5,
    relax_after_consecutive_acceptable: 5,
    discontinue_on_non_accepted: 5,
    reduce_at_switching_score: 30,
  },
  warnings: [
    {
      code: "mock.these-outcomes-are-read-as-original-insp",
      message:
        "these outcomes are read as original inspection only. A lot resubmitted after screening counts towards none of the rules, and capstat cannot tell one from the other -- if resubmissions were included, the severities below are wrong.",
    },
  ],
};

test("switching rules: the pre-filled series tightens and recovers", async ({
  page,
}) => {
  await mockApi(page);
  await page.route("**/compute/acceptance-sampling/switching-rules", (r) =>
    r.fulfill(json(SCHEME)),
  );
  await gotoReady(page, "/acceptance-sampling");

  const panel = page.getByLabel("Switching rules");
  await panel
    .getByRole("button", { name: "Apply the switching rules" })
    .click();

  await expect(panel.getByText("Ends on")).toBeVisible();
  // The trigger lot is still shown under the severity it was inspected under,
  // with the switch it caused beside it.
  await expect(panel.getByText("Normal → Tightened")).toBeVisible();
  await expect(panel.getByText("Tightened → Normal")).toBeVisible();
  // The score is absent, not zero, wherever the standard does not keep it.
  await expect(panel.getByText("—").first()).toBeVisible();
  await expect(panel.getByText(/original inspection only/)).toBeVisible();
});

test("switching rules: what reaches the API is the parsed series", async ({
  page,
}) => {
  await mockApi(page);
  await page.route("**/compute/acceptance-sampling/switching-rules", (r) =>
    r.fulfill(json(SCHEME)),
  );
  await gotoReady(page, "/acceptance-sampling");

  const panel = page.getByLabel("Switching rules");
  await panel.getByLabel("Lot outcomes").fill("A R A");

  // One click, one request -- so wait on the request rather than polling a
  // captured array against a fixed budget. That budget is what expired under
  // load, twice (T-0038, T-0049); see requestDuring in support.ts.
  const body = await requestDuring<{
    lots?: unknown[];
    reduced_inspection_authorised?: boolean;
    acceptance_number?: number | null;
  }>(page, "**/compute/acceptance-sampling/switching-rules", () =>
    panel.getByRole("button", { name: "Apply the switching rules" }).click(),
  );
  // Left empty, the acceptance number is "not known", never a guessed 0 or 1
  // that would let the switching score count lots the standard might reset.
  expect(body.acceptance_number).toBeNull();

  expect(body.lots).toEqual([
    { accepted: true, accepted_at_tighter_aql: null },
    { accepted: false, accepted_at_tighter_aql: null },
    { accepted: true, accepted_at_tighter_aql: null },
  ]);
  // Authorisation is off unless the box is ticked: the scheme never relaxes on
  // its own, and that has to survive the wire.
  expect(body.reduced_inspection_authorised).toBe(false);
});

test("switching rules: the plan's acceptance number reaches the API (T-0107)", async ({
  page,
}) => {
  await mockApi(page);
  await page.route("**/compute/acceptance-sampling/switching-rules", (r) =>
    r.fulfill(json(SCHEME)),
  );
  await gotoReady(page, "/acceptance-sampling");

  const panel = page.getByLabel("Switching rules");
  const button = panel.getByRole("button", {
    name: "Apply the switching rules",
  });
  await panel.getByLabel("Acceptance number of the normal plan").fill("x");
  await expect(
    panel.getByText("The acceptance number is a whole"),
  ).toBeVisible();
  await expect(button).toBeDisabled();

  await panel.getByLabel("Acceptance number of the normal plan").fill("2");
  const body = await requestDuring<{ acceptance_number?: number | null }>(
    page,
    "**/compute/acceptance-sampling/switching-rules",
    () => button.click(),
  );
  expect(body.acceptance_number).toBe(2);
});

test("switching rules: an unusable series disables the button and says why", async ({
  page,
}) => {
  await mockApi(page);
  await gotoReady(page, "/acceptance-sampling");

  const panel = page.getByLabel("Switching rules");
  await panel.getByLabel("Lot outcomes").fill("A R X");

  await expect(panel.getByText("Use A for an acceptable lot")).toBeVisible();
  await expect(
    panel.getByRole("button", { name: "Apply the switching rules" }),
  ).toBeDisabled();
});

test("a study saves the inputs, and only the inputs", async ({ page }) => {
  await mockApi(page);
  await gotoReady(page, "/acceptance-sampling");

  await page.getByLabel("AQL %").fill("0.4");
  await page.getByLabel("Sample size n").fill("200");
  await page.getByLabel("Lot outcomes").fill("A R R A");

  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("button", { name: "Save study" }).click(),
  ]);
  const stream = await download.createReadStream();
  const chunks: Buffer[] = [];
  for await (const chunk of stream) chunks.push(Buffer.from(chunk));
  const saved = JSON.parse(Buffer.concat(chunks).toString());

  expect(saved.format).toBe("capstat-study");
  expect(saved.page).toBe("acceptance-sampling");
  expect(saved.inputs.plan.aql).toBe("0.4");
  expect(saved.inputs.plan.sampleSize).toBe("200");
  expect(saved.inputs.scheme.outcomes).toBe("A R R A");
  // The whole point of the format: a saved study carries no computed numbers,
  // so it can never show figures this version would not produce.
  expect(Object.keys(saved).sort()).toEqual([
    "format",
    "inputs",
    "page",
    "saved",
    "schema_version",
  ]);
  expect(download.suggestedFilename()).toMatch(
    /^capstat-acceptance-sampling-\d{4}-\d{2}-\d{2}\.json$/,
  );
});

test("a saved study loads back into the fields it came from", async ({
  page,
}) => {
  await mockApi(page);
  await gotoReady(page, "/acceptance-sampling");

  const study = {
    format: "capstat-study",
    schema_version: 1,
    page: "acceptance-sampling",
    saved: "2026-07-22",
    inputs: {
      plan: {
        aql: "0.65",
        ltpd: "4",
        producerRisk: "5",
        consumerRisk: "10",
        lotSize: "1200",
        sampleSize: "80",
        acceptanceNumber: "1",
        model: "hypergeometric",
        defectives: "3",
      },
      scheme: { outcomes: "R R A A", authorised: true },
    },
  };
  await page.getByLabel("Load study file").setInputFiles({
    name: "study.json",
    mimeType: "application/json",
    buffer: Buffer.from(JSON.stringify(study)),
  });

  await expect(page.getByLabel("AQL %")).toHaveValue("0.65");
  await expect(page.getByLabel("Sample size n")).toHaveValue("80");
  await expect(page.getByLabel("Sampling model")).toHaveValue("hypergeometric");
  await expect(page.getByLabel("Lot outcomes")).toHaveValue("R R A A");
  await expect(page.getByRole("checkbox")).toBeChecked();
});

test("a study from another page is refused, and says which", async ({
  page,
}) => {
  await mockApi(page);
  await gotoReady(page, "/acceptance-sampling");

  await page.getByLabel("Load study file").setInputFiles({
    name: "elsewhere.json",
    mimeType: "application/json",
    buffer: Buffer.from(
      JSON.stringify({
        format: "capstat-study",
        schema_version: 1,
        page: "gage-rr",
        inputs: {},
      }),
    ),
  });

  // Scope to the controls: Next injects its own role="alert" route
  // announcer, so an unscoped locator is ambiguous.
  const controls = page.getByLabel("Study file");
  await expect(controls.getByRole("alert")).toContainText("gage-rr");
  // And nothing was half-restored on the way to refusing.
  await expect(page.getByLabel("AQL %")).toHaveValue("1");
});

test("a study from a newer capstat is refused rather than half-read", async ({
  page,
}) => {
  await mockApi(page);
  await gotoReady(page, "/acceptance-sampling");

  await page.getByLabel("Load study file").setInputFiles({
    name: "future.json",
    mimeType: "application/json",
    buffer: Buffer.from(
      JSON.stringify({
        format: "capstat-study",
        schema_version: 99,
        page: "acceptance-sampling",
        inputs: { plan: { aql: "9" } },
      }),
    ),
  });

  const controls = page.getByLabel("Study file");
  await expect(controls.getByRole("alert")).toContainText("newer capstat");
  await expect(page.getByLabel("AQL %")).toHaveValue("1");
});

test("the OC curve carries an accessible name quoting the two risk points", async ({
  page,
}) => {
  // The curve *is* the argument on this page -- how steeply the plan falls
  // between the two quality levels. A bare div said none of it (T-0060).
  await mockApi(page);
  await gotoReady(page, "/acceptance-sampling");
  await page.getByRole("button", { name: "Judge this plan" }).click();

  const chart = page.getByRole("img", {
    name: /Operating characteristic curve/,
  });
  await expect(chart).toBeVisible();
  await expect(chart).toHaveAccessibleName(/At the AQL \(1\.00 %\)/);
  await expect(chart).toHaveAccessibleName(/at the LTPD \(5\.00 %\)/);
});

test("deciding a lot judges the plan on screen, not whatever is left in the fields", async ({
  page,
}) => {
  // T-0061. The button was enabled on the defectives field alone, while the
  // handler read a plan rebuilt from the live inputs -- so clearing "Sample
  // size n" after judging left an enabled button that did nothing at all: no
  // request, no message, no reason. The decision belongs to the plan the report
  // describes. Since T-0101 an edited plan takes the report, and with it the
  // Decide box, off the screen, so no button is left that cannot act.
  await mockApi(page);
  await page.route("**/acceptance-sampling/inspect", (r) =>
    r.fulfill(json(DECISION)),
  );

  await gotoReady(page, "/acceptance-sampling");
  await page.getByRole("button", { name: "Judge this plan" }).click();
  await expect(page.getByText("Decide a lot")).toBeVisible();

  await page.getByLabel("Sample size n").fill("");
  await expect(
    page.getByRole("button", { name: "Decide the lot" }),
  ).toHaveCount(0);
  // The plan the report was computed for: the report, and the box, are back.
  await page.getByLabel("Sample size n").fill(String(PLAN.sample_size));
  await page.getByLabel("Defectives found in the sample").fill("2");

  const body = await requestDuring<{ plan?: unknown }>(
    page,
    "**/acceptance-sampling/inspect",
    () => page.getByRole("button", { name: "Decide the lot" }).click(),
  );

  await expect(page.getByText("Accept", { exact: true })).toBeVisible();
  // Exactly the three input fields. The report's plan also carries the derived
  // `rejection_number`, which the endpoint forbids (T-0099); `toMatchObject`
  // here used to let that extra key through.
  expect(body.plan).toEqual({
    sample_size: PLAN.sample_size,
    acceptance_number: PLAN.acceptance_number,
    lot_size: PLAN.lot_size,
  });
});

test("a refused lot decision is reported beside the decision, and keeps the report", async ({
  page,
}) => {
  // T-0099. The decision failed with a 422 and the old handler turned that into
  // the page-wide error status, which discards the report and OC curve the user
  // was reading -- one click replaced the whole analysis with a red box.
  await mockApi(page);
  await page.route("**/acceptance-sampling/inspect", (r) =>
    r.fulfill({
      status: 422,
      contentType: "application/json",
      body: JSON.stringify({ detail: "the lot could not be judged here" }),
    }),
  );
  await gotoReady(page, "/acceptance-sampling");
  await page.getByRole("button", { name: "Judge this plan" }).click();
  await expect(page.getByText("4 or fewer")).toBeVisible();

  await page.getByRole("button", { name: "Decide the lot" }).click();

  await expect(
    page.locator('[aria-label="Acceptance sampling"] [role="alert"]'),
  ).toContainText("the lot could not be judged here");
  // The report and the OC curve are still there.
  await expect(page.getByText("4 or fewer")).toBeVisible();
  await expect(
    page.locator('[aria-label="Acceptance sampling"] svg').first(),
  ).toBeVisible();
});

// A guard on the suite itself rather than on the page.
//
// Three fixes have now gone into this suite for the same shape: the tests
// acting on a page that had not finished becoming interactive (T-0038, T-0049,
// and T-0083). The first two were about *waiting long enough* for a result.
// This one was worse, because nothing waited and nothing timed out: a `fill`
// that lands before hydration is not lost, it is merged. Playwright selects the
// server-rendered text, React re-renders and drops the selection, and the typed
// text is inserted in front of what was already there. The suite posted a
// sixteen-lot series for a test that had written three lots, and the only
// symptom was a deep-equality diff on the request body.
//
// The CPU throttle is the point of the test: it widens the hydration window
// until it reliably contains the fill, which is what a loaded CI runner does by
// accident. Remove the wait in gotoReady and this goes red.
test("a control is not driven before it can listen", async ({ page }) => {
  test.setTimeout(90_000);
  const cdp = await page.context().newCDPSession(page);
  await cdp.send("Emulation.setCPUThrottlingRate", { rate: 20 });

  await mockApi(page);
  await page.route("**/compute/acceptance-sampling/switching-rules", (r) =>
    r.fulfill(json(SCHEME)),
  );
  await gotoReady(page, "/acceptance-sampling");

  const panel = page.getByLabel("Switching rules");
  await panel.getByLabel("Lot outcomes").fill("A R A");

  const body = await requestDuring<{ lots?: unknown[] }>(
    page,
    "**/compute/acceptance-sampling/switching-rules",
    () =>
      panel.getByRole("button", { name: "Apply the switching rules" }).click(),
  );

  // Assert the series itself, not its length: a length alone would also be
  // satisfied by three lots of the wrong outcomes.
  expect(body.lots).toEqual([
    { accepted: true, accepted_at_tighter_aql: null },
    { accepted: false, accepted_at_tighter_aql: null },
    { accepted: true, accepted_at_tighter_aql: null },
  ]);
  await expect(panel.getByLabel("Lot outcomes")).toHaveValue("A R A");
});

// T-0101: a result belongs to the inputs it was computed from.
test.describe("results follow their inputs", () => {
  test("an edited plan input clears the report and the lot decision", async ({
    page,
  }) => {
    await mockApi(page);
    await gotoReady(page, "/acceptance-sampling");
    const panel = page.getByLabel("Acceptance sampling");
    const report = panel.getByText("4 or fewer");
    await panel.getByRole("button", { name: "Design the plan" }).click();
    await expect(report).toBeVisible();
    await panel.getByRole("button", { name: "Decide the lot" }).click();
    await expect(panel.getByText("Accept", { exact: true })).toBeVisible();

    // The defectives are an input of the decision, not of the report.
    await panel.getByLabel("Defectives found in the sample").fill("9");
    await expect(panel.getByText("Accept", { exact: true })).toHaveCount(0);
    await expect(report).toBeVisible();

    await panel.getByLabel("AQL %").fill("0.5");
    await expect(report).toHaveCount(0);
    await expect(panel.getByTestId("stale-note")).toBeVisible();
  });

  test("a report that arrives after an edit stays away (WEB-27)", async ({
    page,
  }) => {
    await mockApi(page);
    await answerLate(page, "**/compute/acceptance-sampling/evaluate", REPORT);
    await gotoReady(page, "/acceptance-sampling");
    const panel = page.getByLabel("Acceptance sampling");
    await panel.getByRole("button", { name: "Judge this plan" }).click();
    await panel.getByLabel("Sample size n").fill("150");

    await expect(panel.getByTestId("stale-note")).toBeVisible();
    await expect(panel.getByText("4 or fewer")).toHaveCount(0);
  });
});
