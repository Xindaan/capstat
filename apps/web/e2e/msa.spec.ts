import type { Page } from "@playwright/test";

import { test, expect } from "./fixtures";

import { answerLate, gotoReady } from "./support";

// Faithful-shaped responses for the three MSA endpoints. The panels are
// pre-filled, so a single click on each posts real data.
const BIAS = {
  n: 10,
  reference: 36.0,
  mean: 36.005,
  bias: 0.005,
  repeatability: 0.1092,
  std_error: 0.0345,
  t_statistic: 0.1448,
  p_value: 0.888,
  alpha: 0.05,
  ci_lower: -0.0731,
  ci_upper: 0.0831,
  warnings: [],
  bias_significant: false,
};

const LINEARITY = {
  n: 20,
  n_parts: 5,
  slope: -0.132,
  intercept: 1.408,
  r_squared: 0.9442,
  slope_std_error: 0.0075,
  slope_t_statistic: -17.6,
  slope_p_value: 1e-12,
  intercept_std_error: 0.09,
  intercept_t_statistic: 15.6,
  intercept_p_value: 1e-11,
  alpha: 0.05,
  percent_linearity: 13.2,
  process_variation: null,
  linearity: null,
  references: [7, 9, 11, 13, 15],
  part_mean_biases: [0.49, 0.16, 0.02, -0.28, -0.61],
  band_lower: [0.41, 0.17, -0.07, -0.33, -0.6],
  band_upper: [0.55, 0.27, 0.03, -0.21, -0.44],
  warnings: [
    {
      code: "mock.bias-changes-across-the-range-the-measur",
      message:
        "bias changes across the range; the measurement system is not linear",
    },
  ],
  linearity_significant: true,
};

const POINTS = Array.from({ length: 20 }, (_, i) => 10 + (i % 3) * 0.01);
const STABILITY = {
  stable: false,
  warnings: [
    {
      code: "stability.not-stable",
      message:
        "the measurement system is not stable: 2 out-of-control point(s)",
    },
  ],
  chart: {
    in_control: false,
    sigma_within: 0.02,
    subgroup_size: 1,
    subgroups: POINTS.length,
    warnings: [],
    location: {
      name: "individuals",
      points: POINTS,
      limits: { center: 10.01, lower: 9.95, upper: 10.07 },
      violations: [18, 19],
      in_control: false,
    },
    dispersion: {
      name: "moving range",
      points: POINTS.slice(1).map(() => 0.01),
      limits: { center: 0.01, lower: 0, upper: 0.03 },
      violations: [],
      in_control: true,
    },
  },
};

async function mockApi(page: Page) {
  const json = (body: unknown) => ({
    status: 200,
    contentType: "application/json",
    body: JSON.stringify(body),
  });
  await page.route("**/compute/bias", (r) => r.fulfill(json(BIAS)));
  await page.route("**/compute/linearity", (r) => r.fulfill(json(LINEARITY)));
  await page.route("**/compute/stability", (r) => r.fulfill(json(STABILITY)));
}

test("msa: the three studies compute and report", async ({ page }) => {
  await mockApi(page);
  await gotoReady(page, "/msa");

  await page.getByRole("button", { name: "Compute bias" }).click();
  await expect(page.getByText("Not detected")).toBeVisible();
  await expect(page.getByText(/straddles zero/)).toBeVisible();
  // A test that found nothing is not a clean bill of health (MSA-6): neither
  // the bias nor the verdict is painted green.
  await expect(
    page.locator('[aria-label="Bias study"] .text-emerald-700'),
  ).toHaveCount(0);

  await page.getByRole("button", { name: "Compute linearity" }).click();
  await expect(page.getByText("% Linearity")).toBeVisible();
  await expect(page.getByText("Mean bias")).toBeVisible();
  // MSA-4: the intercept's test and the band of the line are shown, not only
  // the slope (decided 2026-10-07).
  await expect(page.getByText("95% band of the line")).toBeVisible();
  await expect(page.getByText("[0.410, 0.550]")).toBeVisible();
  await expect(page.getByText("Intercept (p = 0.000)")).toBeVisible();
  await expect(page.getByText(/not linear/)).toBeVisible();

  await page.getByRole("button", { name: "Check stability" }).click();
  // exact: the warning below also contains "not stable".
  await expect(page.getByText("Not stable", { exact: true })).toBeVisible();
  // Both control charts draw (SVG, so the report prints as vector). Scoped to
  // the panel: Next's dev overlay has SVGs of its own.
  await expect(page.locator('[aria-label="Stability study"] svg')).toHaveCount(
    2,
  );
});

test("printing drops the controls and keeps the report", async ({ page }) => {
  await mockApi(page);
  await gotoReady(page, "/msa");
  await page.getByRole("button", { name: "Check stability" }).click();
  await expect(page.locator('[aria-label="Stability study"] svg')).toHaveCount(
    2,
  );

  // The app's own navigation, by name: the dev overlay brings a <nav> of its
  // own, and a bare "nav" locator then matches two elements (T-0123). Visible
  // first, so the print check below cannot pass on an empty match.
  const nav = page.locator('nav[aria-label="Main"]');
  await expect(nav).toBeVisible();

  await page.emulateMedia({ media: "print" });

  // Navigation and actions are not part of a report.
  await expect(nav).toBeHidden();
  await expect(
    page.getByRole("button", { name: "Check stability" }),
  ).toBeHidden();
  await expect(
    page.getByRole("button", { name: "Print / save as PDF" }),
  ).toBeHidden();

  // The substance survives, charts included (SVG -> vector in the PDF).
  // exact: the page h1 ("Bias, linearity, stability") contains this word too.
  await expect(
    page.getByRole("heading", { name: "Stability", exact: true }),
  ).toBeVisible();
  await expect(page.getByText("Not stable", { exact: true })).toBeVisible();
  await expect(
    page.locator('[aria-label="Stability study"] svg').first(),
  ).toBeVisible();
});

test("printing keeps every reading, not just what fits the box (WEB-13)", async ({
  page,
}) => {
  await mockApi(page);
  await gotoReady(page, "/msa");
  const readings = Array.from({ length: 60 }, (_, i) =>
    (10 + (i % 7) * 0.01).toFixed(2),
  ).join("\n");
  const textarea = page.getByLabel("Stability study").getByLabel("Readings");
  await textarea.fill(readings);
  const row = page.getByLabel("Readings for part 1");
  await row.fill(
    "10.92, 10.97, 11.07, 11.12, 11.05, 10.99, 11.03, 11.08, 10.95, 11.01",
  );

  await page.emulateMedia({ media: "print" });

  // Nothing hidden behind a scrollbar: the box is as large as its content.
  const clipped = async (el: typeof textarea) =>
    el.evaluate(
      (node) =>
        node.scrollHeight > node.clientHeight + 1 ||
        node.scrollWidth > node.clientWidth + 1,
    );
  expect(await clipped(textarea)).toBe(false);
  expect(await clipped(row)).toBe(false);
});

test("msa is reachable from the nav", async ({ page }) => {
  await gotoReady(page, "/");
  await page.getByRole("link", { name: "Bias & linearity" }).click();
  await expect(page).toHaveURL(/\/msa$/);
  await expect(
    page.getByRole("button", { name: "Compute bias" }),
  ).toBeVisible();
});

test("an msa study saves all three panels and loads them back", async ({
  page,
}) => {
  await gotoReady(page, "/msa");

  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("button", { name: "Save study" }).click(),
  ]);
  const stream = await download.createReadStream();
  const chunks: Buffer[] = [];
  for await (const chunk of stream) chunks.push(Buffer.from(chunk));
  const saved = JSON.parse(Buffer.concat(chunks).toString());

  expect(saved.page).toBe("msa");
  // The three studies are independent, and the document keeps them apart.
  expect(Object.keys(saved.inputs).sort()).toEqual([
    "bias",
    "linearity",
    "stability",
  ]);
  expect(saved.inputs.bias.reference).toBe("36");
  expect(saved).not.toHaveProperty("results");

  await page.getByLabel("Load study file").setInputFiles({
    name: "study.json",
    mimeType: "application/json",
    buffer: Buffer.from(
      JSON.stringify({
        format: "capstat-study",
        schema_version: 1,
        page: "msa",
        inputs: {
          bias: { readings: "1, 2, 3", reference: "2.5" },
          linearity: {
            rows: [{ reference: "7", readings: "7.1, 7.2" }],
            processVariation: "14.1",
          },
          stability: { readings: "5, 6, 7" },
        },
      }),
    ),
  });

  // Scope per panel: "Reference" also names the linearity rows' own inputs.
  // All three studies must come back, not just the first.
  await expect(
    page.getByLabel("Bias study").getByLabel("Reference", { exact: true }),
  ).toHaveValue("2.5");
  await expect(
    page.getByLabel("Linearity study").getByLabel("Process variation"),
  ).toHaveValue("14.1");
  await expect(
    page.getByLabel("Stability study").getByLabel("Readings"),
  ).toHaveValue("5, 6, 7");
});

// T-0101: a result belongs to the inputs it was computed from.
test.describe("results follow their inputs", () => {
  test("bias: an edited reading or reference clears the verdict and says why", async ({
    page,
  }) => {
    await mockApi(page);
    await gotoReady(page, "/msa");
    const panel = page.getByLabel("Bias study");
    const verdict = panel.getByText("Not detected");
    await panel.getByRole("button", { name: "Compute bias" }).click();
    await expect(verdict).toBeVisible();

    const readings = panel.getByRole("textbox", { name: "Readings" });
    const original = await readings.inputValue();
    await readings.fill("36.1, 35.9, 36.0");
    await expect(verdict).toHaveCount(0);
    await expect(panel.getByTestId("stale-note")).toBeVisible();

    // Back to the inputs it was computed from: it is their result again.
    await readings.fill(original);
    await expect(verdict).toBeVisible();
    await expect(panel.getByTestId("stale-note")).toHaveCount(0);

    await panel.getByLabel("Reference", { exact: true }).fill("36.5");
    await expect(verdict).toHaveCount(0);
  });

  test("bias: an answer that arrives after an edit stays away (WEB-27)", async ({
    page,
  }) => {
    await mockApi(page);
    await answerLate(page, "**/compute/bias", BIAS);
    await gotoReady(page, "/msa");
    const panel = page.getByLabel("Bias study");
    await panel.getByRole("button", { name: "Compute bias" }).click();
    await panel.getByLabel("Reference", { exact: true }).fill("37");

    await expect(panel.getByTestId("stale-note")).toBeVisible();
    await expect(panel.getByText("Not detected")).toHaveCount(0);
  });
});
