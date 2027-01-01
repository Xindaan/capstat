# TASK.md — capstat

## Doing

<!-- max 3 -->

- (Doing is clear. What is left of the old T-0018 split: T-0036 increment 3, a
  code-letter lookup, only worth revisiting if something real needs it; and
  T-0038, parked. **T-0041 is finished** -- the study file is wired on all three
  hand-entered pages, and `/` is deliberately without one because its input is
  an uploaded CSV. This block said otherwise until 2026-09-02, three weeks after
  the work landed; a stale Doing block is the one that costs a session.)

## Backlog
- T-0130 **TypeScript 7 in the web app waits for its tools (PR #69).** Checked
  2026-12-27 with `npm view`: `openapi-typescript` 7.13.0 (latest) accepts
  `^5.x` only, `typescript-eslint` 8.77.0 (latest) `<6.1.0`. Both have to move
  first. Open for the maintainer: leave the pull request open, or let dependabot
  ignore this major. The eslint half is done, see `## Done`.
- T-0131 **The control chart labels the raw ends of its value axis.** Seen
  2026-12-27 while re-shooting the README figures: `9.817666116206594` and
  `-0.019735999999999906` stand on the axis and squeeze the plot, because
  `yAxisExtent` (`apps/web/lib/control-chart-option.ts`) hands ECharts unrounded
  bounds. The CL label also runs into the line on the moving-range chart.
  Likely fix, not tried: `axisLabel.showMinLabel` and `showMaxLabel` off.
  Acceptance: no label with more digits than the limits; then re-shoot
  `docs/images`, whose control chart still shows the warning text from before
  T-0078.

- **Third review 2026-10-01 (Opus 5.5 orchestrating nine Sonnet reviewers and
  four Opus verification gates; source read plus execution, a live browser
  run, and 589 hand-made mutants including a 65-mutant warning-code sweep).**
  173 raw findings, 155 after merging duplicates. Every finding outside the
  mutation run that a reviewer rated medium or higher (52) went to an
  adversarial gate, plus three lower ones: of those 55, 44 confirmed, 11
  narrowed, none refuted. The 16 medium-or-higher mutation findings carry
  their reproduction by construction (a surviving mutant under a green suite).
  Checked a second time in the orchestrating session -- by execution: CAP-1,
  CAP-3, MSA-2, SAMP-1, SAMP-2, TQ-3 and the T-0095 file; by derivation or code
  reading: CAP-2, CHART-2, CHART-6, MSA-1, SAMP-3. Filed as T-0095..T-0115,
  grouped by error class rather than one ID per finding; the finding IDs
  (CAP-, CHART-, MSA-, SAMP-, API-, WEB-, UX-, ARCH-, TQ-) are the reviewers'
  and are quoted so the evidence can be traced (kept locally, outside git, in
  `tmp/review-2026-10-01/`). Measured at HEAD b55623a: ruff, ruff format, mypy
  --strict, tsc and eslint clean; 677 Python tests at 100 % coverage; 79
  vitest. Mutation kill rate 66 % (71 % without equivalent mutants; the
  agent's two tallies give 509 and 524 mutants for that figure) -- the suite is
  broad, and thinner than the coverage figure suggests.
  **T-0095..T-0100, T-0102, T-0105, T-0106 are done** (see Done).

- T-0118 (2026-11-04) **Finish the integration of the 2026-10-21 agent work.**
  * **Decided 2026-11-04 (maintainer): the rounding re-routing from T-0097
    is switched off** until it has a reference-validated test (Codex P1 on
    PR #56: `AGENTS.md` ships no method without one; the calibration is
    validated by simulation only). `nonnormal.RESOLUTION_CALIBRATION_ENABLED
    = False`; the machinery stays and its tests run with the switch on.
    Consequence: gauge-rounded normal data take the percentile path again
    (CAP-6 is open again). To switch it on: find or build a reference case
    for the calibrated AD/SW verdict on rounded data (e.g. grouped-data
    goodness-of-fit literature), transcribe it into `normality.yaml`, then
    flip the switch.
  * Codex review fixes on PR #56 (2026-11-04): re-upload crash after a
    subgroup size (workspace `grouping!`), RangeError in `yAxisExtent` and
    `histogram` on ~150k points.
  * Playwright on the integrated branch: 2 of 62 failed,
    `e2e/numbers.spec.ts:164` (T-0100) -- its `/ingest` mock lacked the `rows`
    field T-0102 made required, so `interiorGaps` threw. Mock fixed
    2026-11-04: 62/62. The class remains: mocked *responses* are not checked
    against `openapi.json` (T-0099 checks only request bodies); worth adding.
  * The uncommitted work of the three 2026-10-21 agent worktrees is saved as
    patches outside the repo, in
    `~/src/.worktrees/_sicherung-20261124/capstat/` (one file per worktree,
    named `<branch>_<worktree>_base-<sha>.patch`, tracked changes plus new
    files; each verified on 2026-11-24 to reproduce the worktree exactly when
    applied to its base). The worktrees and the local `impl-*` and
    `fix/review-2026-10-01` branches are removed. Follow-up per patch:
    impl-web-a -> T-0101, impl-ingest -> T-0110, impl-sampling -> T-0121.

- T-0108 **Gage R&R: what is left after 2026-12-14 -- MSA-3.** Done on
  branch `claude/laughing-rhodes-cd5cbd` (2026-12-14): MSA-1 (`verdict_tolerance`,
  `gage-rr.tolerance-*` caveats, %Tolerance card), MSA-4 as decided 2026-10-07
  (intercept SE/t/p, confidence band, `linearity.significant-intercept`; verdict
  stays on the slope), MSA-6 (bias and slope no longer green when not
  significant). Open: MSA-3 (narrowed) -- only the average-and-range method
  flatters coarse-resolution data; ANOVA reacts correctly. A fix needs a
  resolution criterion with a reference (AIAG's resolution rule, recalled, not
  checked) -- a caveat or a pointer to ANOVA, not a new threshold invented here.
- T-0113 **Required checks on `main`: decided against for now (maintainer,
  2026-12-25).** `publish` checks CI itself, and direct pushes of the steering
  files stay possible. List, command and side effects, should that change:
  `docs/deployment.md`, "Required checks on `main`".

- T-0115 **For the maintainer, report only: the steering files are mostly
  history.** (ARCH-9.) TASK.md 2462 lines, STATE.md 774 lines against the
  shared convention (STATE: goal, 2-6 status bullets, 1-3 next actions). Open
  work is split between both files. Not acted on -- these files are the
  maintainer's.
  **STATE.md part done 2026-10-21:** rewritten as an 80-line snapshot up to
  `<!-- snapshot-ende -->` (shared rule `~/src/CLAUDE.md` §3/§5, decided by
  the maintainer); old text verbatim in `docs/state_archiv_2026-10-21.md`.
  TASK.md size stays open (portfolio-wide question, not decided yet).

- **External review 2026-08-22 (Ox Alpha via OpenRouter, source read only, no
  execution).** Twelve findings; every cited site was re-read here and the four
  algorithmic/IO ones reproduced. One finding was wrong (see T-0062), the rest
  are T-0051..T-0061 below. The review had no access to `TASK.md`, `STATE.md`,
  data directories or build artefacts, so it argued from the code alone -- which
  is exactly why it found T-0051: a decision this file records as settled.
- ~~T-0051 **k-of-m run rules miss completed patterns**~~ -- **done 2026-08-23.**
  `_k_of_m_beyond` (`rules.py:172`) only emitted a violation when the *last
  point of the m-window* was itself beyond the threshold, so a pattern followed
  by quiet points produced no signal. Fixed by dropping that gate: the signal
  belongs on the last *qualifying* point, which `signal_at = max(w)` already
  derived. See `## Done`.
  **The scope is narrower than either the review or this entry first claimed,
  and the correction is the interesting part.** Measured, not argued: on 100,000
  simulated in-control points the fix changes *nothing* -- old and new agree to
  the last violation. An exhaustive differential over every sequence of length
  6 and 7 drawn from {below, inside, beyond} shows why: signals are only ever
  **added, never removed**, and the added signal always sits at point **m-2** --
  point 1 for the 2-of-3 rule, point 3 for the 4-of-5 rule.
  The reason is structural. If the last qualifying index `ik` is at least
  `m-1`, the window starting at `ik-m+1` exists, ends exactly on `ik`, and
  contains the whole pattern -- so the old gate caught it after all. The only
  unreachable case is a pattern completing *before a full window can end on
  it*, i.e. within the first `m-1` points of the series.
  So the real defect is: **a process that is already out of control when the
  chart starts does not signal.** That is a narrow window and a serious one --
  a new process on its first chart is precisely where the first alarm matters.
  It is not "these sequences never trigger", which is how the review put it and
  how this entry originally repeated it.
- ~~T-0052 **The chart panel reported "no violations" after a failed rules
  call**~~ -- **done 2026-08-23**: the rule run now carries its own outcome, and
  an empty violation list can only mean "the rules ran and found nothing". See
  `## Done`.
- ~~T-0053 **`design_single_sampling_plan` claimed no plan exists when one
  does**~~ -- **done 2026-08-23**: the doubling probe is clamped to the ceiling
  instead of being allowed to overshoot it. Also fixed a second, silent failure
  the review did not find -- plans that were valid but larger than necessary.
  See `## Done`.
- ~~T-0054 **The percentile path silently discarded `target`**~~ -- **done
  2026-08-23**: the path now says the target was not used and why. See `## Done`.
- ~~T-0055 **A corrupt study file crashed the page**~~ -- **done 2026-08-23**:
  `inputs` is read field by field against a per-page reader, and a reader is now
  a *required* prop rather than an option. See `## Done`.
- ~~T-0056 **`/ingest` buffered the whole upload before the size guard**~~ --
  **done 2026-08-23**: the body is read a chunk at a time and refused at the
  first chunk that crosses the limit. See `## Done`, and T-0063 for the larger
  hole this uncovered.
- ~~T-0057 **Result-card labels fell below WCAG AA**~~ -- **done 2026-08-23**:
  a measured `--muted` token replaces 51 uses of opacity steps that failed.
  See `## Done`.
- ~~T-0063 **The compute endpoints accept a body of any size**~~ -- **decided
  and done 2026-09-02.** The maintainer chose a byte limit in middleware (10 MB,
  413, mirroring `/ingest`) over a per-field `max_length`, so the published
  OpenAPI schema is unchanged. See `## Done`.
- ~~T-0058 Verdict thresholds duplicated between core and UI~~ -- **done
  2026-08-23**: the core states the AIAG band as a word; the UI colours by it
  and owns no boundary. Half the finding was wrong -- see `## Done`.
- ~~T-0059 The API error path copied 11 times~~ -- **done 2026-08-23**:
  `callApi` + `<ErrorAlert>`; `describeApiError` is now called from exactly one
  place. See `## Done`.
- ~~T-0060 Charts without an accessible name~~ -- **done 2026-08-23**: all
  three carry `role="img"` and a name built from what they draw. See `## Done`.
- ~~T-0061 "Decide the lot" was a silent no-op~~ -- **done 2026-08-23**: the
  decision judges the plan the report describes, which removes the null case
  rather than disabling the button. See `## Done`.
- T-0062 **Documentation, not a defect -- the one finding the review got wrong.**
  It read `_updated_score` (`sampling_scheme.py:279`) resetting the switching
  score to 0 for an accepted lot without tighter-AQL confirmation as
  non-conformant, expecting `[3, 5]` where capstat gives `[3, 0]`. The code
  matches ISO 2859-1:1999 clause 9.3.3.2 as `LotResult`'s docstring states it:
  Ac >= 2 plans add 3 or **reset**, Ac <= 1 plans add 2 per accepted lot. The
  reset is in the standard.
  What is genuinely imprecise is the generated restatement in
  `docs/validation-sources.md:139` -- "the score adding three or two per
  accepted lot" omits the reset entirely, and reads as if an accepted lot could
  never lower the score. That sentence produced the false finding.
  **Caveat, stated rather than hidden:** no licensed copy of the standard was
  consulted here; the judgement rests on code, docstring and reference YAML
  agreeing with each other. The repo already carries this as an open gap.
  Acceptance: the restatement names the reset condition, and a test pins the
  reset case so the next outside reader does not have to ask.
- ~~T-0050 Next-generated agent files~~ -- **done 2026-08-16**: gitignored,
  and the useful part rewritten into the root `AGENTS.md`. See `## Done`.
- ~~T-0049 e2e flake: the switching-rules request assertion~~ -- **done
  2026-09-02.** It fired again on PR #26, on the first attempt *and* CI's
  retry, which is what forced the issue rather than another re-run.
  The cause was the shape of the wait, not the app. Three tests pushed each
  intercepted body into a local array and then `expect.poll`-ed it. Polling was
  already the *second* attempt -- reading the array once lost about one run in
  three, because the label under test renders from component state and so
  appears before the request necessarily has -- but a poll carries a fixed 5 s
  budget, and under parallel load with a cold `next dev` compile that budget is
  what expired. Twice, in the same shape: T-0038, then this.
  Fixed at the source with `requestDuring` in `e2e/support.ts`, which arms
  `page.waitForRequest` *before* the action and resolves on the request event.
  No fixed budget, no window in which the request can be missed.
  **Applied where one action causes one request** -- the two acceptance-sampling
  tests. Deliberately *not* applied to the run-rule selection in `smoke.spec`:
  that assertion is about where several toggles come to rest, and polling the
  last captured body is the right tool for a settled end state. Using an event
  wait there would race the earlier toggles' requests.
  Verified: 140 runs of the spec (`--repeat-each 10 --workers 4`) green, which
  is the acceptance criterion this task set itself. Negative probe: making the
  panel send every lot as accepted fails the test, so it still asserts the
  payload rather than merely the arrival.
- T-0047 **changed 2026-08-16, but not yet proven.** `publish.yml` now names
  `actions/checkout@v7` and `astral-sh/setup-uv@v7`, matching `ci.yml`, with the
  setup-uv reasoning referenced rather than restated. The risk is low because
  `ci.yml` runs exactly these majors on every push and has been green all day --
  but that is an argument, not evidence for *this* workflow.
  **Stays open until a real release goes through it**, because publish.yml is
  the one workflow whose runs cannot be rehearsed: every execution either
  publishes to PyPI or fails in front of a human. Close this when the next
  release is dispatched successfully (T-0030's flow), not before.
  **Proven 2026-11-24:** publish run 45482570315 (v0.4.5) ran this workflow
  green end to end, including the T-0093 retry path (`install attempt 1
  failed ... retrying`); local `verify_pypi_release.py 0.4.5`: 19/19
  identical. Ready to move to Done.
- ~~T-0046 npm advisories have escalated well past what T-0023 left open~~ --
  **done 2026-08-16**, see `## Done`. 16 open alerts to zero.
- ~~T-0045 `publish.yml` builds `main`, not the release tag~~ -- **done
  2026-08-16**, see `## Done`.
- T-0029 Docs stack risk: mkdocs-material warns that MkDocs 2.0 removes the
  plugin system entirely, with "no migration path" and the theming rewritten --
  which would break mkdocstrings and the Material theme together.
  **Corrected 2026-07-21:** this entry claimed "we pin mkdocs 1.x". We did not.
  `pyproject.toml` said `mkdocs>=1.6`, a floor with no ceiling; what actually
  held the version was the committed `uv.lock` plus `uv sync --frozen` in CI.
  Reproducible, but a lock refresh would have crossed the major silently, and
  the break would have landed while working on something unrelated. Now
  `mkdocs>=1.6,<2` -- the intent is in the dependency, not implicit in a lock.
  mkdocs 2.0 is not released yet (PyPI latest: 1.6.1), so nothing is urgent.
  The remaining decision, when 2.0 lands: stay on 1.x deliberately, or move to
  another generator -- to be made after checking whether mkdocstrings and
  Material support 2.x, not before.
  Deliberately *not* done: ceilings on every other dependency. Blanket upper
  bounds block security fixes and pile up upgrade debt; this one is justified by
  a specific, announced removal, not by a general fear of major versions.
- ~~T-0015b Public demo deployment~~ -- dropped. T-0026 decided against public
  hosting (local only). The Docker artifacts stay for self-hosting; there is
  just nothing to deploy.
- ~~T-0030 Decide whether capstat-core goes to PyPI~~ -- **decided and done
  2026-08-16: published as `capstat-core` 0.2.0.** The decision history below is
  kept because it records why, and what I got wrong on the way; the outcome and
  the one trap that nearly fired are in `## Done`.
  Original entry: releases stay GitHub-only until then, and the docs say so
  rather than implying a `pip install` that would fail.
  **2026-07-21, partially set up.** The maintainer created the PyPI account
  (`xindaan`) and added a **pending trusted publisher** by hand: project
  `capstat-core`, owner `Xindaan`, repo `capstat`, workflow `publish.yml`,
  environment `pypi`. Reported done by the maintainer; not independently
  verified from here -- Claude for Chrome could not inject into pypi.org, so
  check the list on https://pypi.org/manage/account/publishing/ before relying
  on it. The first real publish attempt would confirm it either way.
  **A correction worth keeping, because it was my error:** I had advised that
  this "reserves the name without committing". It does not. PyPI's own docs:
  *"A 'pending' publisher does not create a project or reserve a project's name
  until it is actually used to publish"* -- and if someone else registers the
  name first, the pending publisher is invalidated. There is no reserve-without-
  upload mechanism on PyPI at all; a name is yours only once a release exists.
  Both `capstat` and `capstat-core` were still free (HTTP 404) on 2026-07-21.
  What the pending publisher *does* buy: when publishing is decided, the OIDC
  trust path already exists, so no API token is ever created, stored or rotated.
  **Deliberately not done: `publish.yml` itself.** With that workflow in the
  repo and keyed to the release tag, the next release would upload to PyPI
  unasked. The pending publisher alone is inert -- that is the point. Adding
  the workflow is the same decision as publishing, and it is still open.
  Sequencing note: publishing an sdist puts the source on PyPI, which is a
  *larger* step than making the repo public. Settle the visibility question
  first. Also needs a GitHub environment named `pypi` (Settings -> Environments)
  before any publish run works; worth a manual-approval rule when it is created.
  **2026-07-23 -- the sequencing gate is cleared: the repo is public.** So the
  larger-step-first ordering is satisfied, and T-0030 is now genuinely
  decidable rather than blocked.
  **On whether publishing is presumptuous (the maintainer asked).** It is not.
  PyPI has no gatekeeper -- no review, no quality bar; the median package on it
  has zero tests. Publishing is renting shelf space, not claiming importance.
  Measured against what is actually there, capstat-core sits well above the
  floor (517 tests at 100 % coverage, mypy strict, `py.typed`, and reference
  data in-tree with source + certified value + justified tolerance per method).
  The classifiers say `Development Status :: 3 - Alpha` and the README says
  "early development", so nothing over-claims. The real cost is not reputation
  but *commitment*: once someone pins `capstat-core`, a breaking change hurts,
  and the version + name are permanent. So the test is "can I stand behind it",
  not "is it good enough" -- and the answer is yes, because the statistical
  judgements are the maintainer's own field.
  **Recommendation recorded: publish when there is a reason, not for
  completeness.** The most likely reason is writing about capstat publicly
  (LinkedIn), where `pip install capstat-core` for a reader beats "clone and
  install from the checkout". Absent that pull, waiting costs nothing: both
  names were still free (HTTP 404, re-checked 2026-07-23) and the collision risk
  on so specific a term is low. What is NOT a good reason to hold back: that it
  *feels* presumptuous -- that is the same reflex that leaves the quality world
  with only expensive proprietary tools.
  **Mechanics verified 2026-07-23:** `uv build --package capstat-core` produces
  a clean `capstat_core-0.1.0` wheel + sdist; version is release-please-managed
  (0.1.0). Publishing would mean adding `publish.yml` (trusted-publisher OIDC,
  environment `pypi`, no token), then either a manual `workflow_dispatch` run to
  push the existing 0.1.0, or letting the next release-please release trigger
  it. Adding that workflow is still the point of no return, and still the
  maintainer's explicit call.
  **2026-07-23 -- staged, deliberately not fired (maintainer's choice).**
  `publish.yml` now exists but has NO push/release/tag trigger: it is
  `workflow_dispatch` only, so merging it publishes nothing. It uploads over
  trusted publishing (no token) and stops at the `pypi` environment, which was
  created with **Xindaan as a required reviewer** -- so even a manual run halts
  for a human approval before the upload. Two gates (dispatch, then approve)
  stand between here and a permanent 0.1.0 on PyPI. The workflow also verifies
  the built version against `capstat_core.__version__` before uploading, because
  a wrong version is the one mistake trusted publishing cannot catch and PyPI
  uploads cannot be undone. **To actually publish:** Actions tab -> "publish" ->
  Run workflow, then approve the `pypi` deployment. Do it when there is a reason
  (writing about capstat publicly), not for completeness. The pending trusted
  publisher on PyPI is still unverified from here; the first real run confirms
  it (and fails harmlessly, uploading nothing, if it is misconfigured).
- ~~T-0018 Roadmap (explicitly NOT v0.1)~~ -- split 2026-07-21 into T-0035..
  T-0041. It bundled four unrelated themes behind one ID, which made it
  un-schedulable: one of them is a statistical method this library exists to
  provide, two of them would reverse T-0026, and one is a packaging chore.
  Superseded; the individual entries carry the work and the decisions.

- T-0036 Acceptance sampling, part 2: the standard plans (AQL lookup).
  Depends on T-0035. This is deliberately a *separate* task, because it breaks
  the project's core rule and needs the break stated rather than hidden: the
  sample-size code letters and the master table (n, Ac, Re) of ISO 2859-1 are
  committee conventions, not values derivable from a closed definition. They
  must be transcribed. The honest handling is therefore inverted from every
  other reference in this repo -- transcribe with full provenance, then
  *verify each entry against computed OC properties from T-0035* (each
  normal-inspection entry should give Pa at the AQL in the neighbourhood the
  standard designs for), and report entries that do not fit rather than
  quietly accepting them.
  **Licensing: answered 2026-07-21** (research pass during T-0035, sources
  read first-hand where reachable). ISO standards carry the standard ISO
  copyright notice -- no part may be reproduced without written permission --
  so ISO 2859-1's tables cannot go into an MIT repository. MIL-STD-105E is a
  work of the US Government, which 17 U.S.C. section 105(a) excludes from
  copyright, and its Notice 3 (06 Feb 2008) carries DISTRIBUTION STATEMENT A,
  "approved for public release, distribution unlimited". NIST states the
  lineage plainly: Mil. Std. 105D was adopted as ANSI Z1.4 in 1971 and, with
  minor changes, as ISO 2859 in 1974.
  **Worth doing: decided yes, 2026-07-21.** The maintainer confirmed AQL
  sampling is used in their own work, which is the only thing that justified it
  -- the value here is reproducing exactly what a customer or auditor
  *specifies*, not computing a better plan. T-0035 remains the better product
  for anyone free to choose their own risks; this is for the case where you are
  not free.
  **Standard: ISO 2859-1, decided 2026-07-21.** Which changes what can be
  built, and rules out what an earlier draft of this entry recommended. That
  draft said "ship MIL-STD-105E tables and cite ISO in prose"; with ISO as the
  target that is the *worst* of the options, not a workaround. NIST's own
  wording is that Mil. Std. 105D was adopted into ISO 2859 "with minor
  changes" -- so a 105E cell may differ from the ISO cell a specification
  names, while looking conformant. For an auditor that is worse than shipping
  nothing. And ISO's own tables may not be reproduced here at all.
  **So the buildable shape has no master table in it.** Three increments, in
  order, none of which requires copying a table:
  1. *ISO vocabulary and the workflow that needs no table.* **Done
     2026-07-21** (commit b37e987): limiting quality (LQ) is computed at
     Pa = 0.10 from the plan's own OC curve and reported next to the LTPD the
     caller asked for, so a plan that does not protect where you believed it
     did says so. Core, API and page.
  2. *The switching rules.* **Done 2026-07-22, core only.** The full ISO
     scheme: normal <-> tightened, discontinuation, the switching score, and
     reduced inspection. Validated by simulation *and* by reproducing the
     standard's own Annex A worked series completely -- every severity, every
     score, and the switch to reduced at the lot where the score reaches 30.
     **2b done the same day:** a `/compute/acceptance-sampling/switching-rules`
     route and a second panel on the page -- a lot series in, the severity each
     lot was inspected under and the switch it caused out, with the switching
     score shown as absent (not zero) wherever the standard does not keep it.
  3. *Code-letter lookup* -- only if 1 and 2 leave a real gap, and only from a
     source we may reproduce. Currently that means: not from ISO.
  Caveat that has not changed: the licensing reading above came from a research
  pass whose primary sources I did not open myself (the subagents quoted them).
  Before any of this ships publicly, read 17 U.S.C. 105(a) and the ISO
  copyright notice yourself, or have someone who does this for a living do it.
  It is a reading of primary sources, not legal advice.
  **Findings from the switching-rule research passes, worth keeping:**
  *(a) The copies of ISO 2859-1 and ANSI/ASQ Z1.4 reachable online are of
  uncertain provenance* -- the one the agents read carries IHS "Provided by IHS
  under license with ISO / Not for Resale" watermarks on a third-party site.
  The verifying agent flagged it itself. Consequence, and it is now the
  standing rule for this task: **no wording from either standard goes into this
  repository, and neither URL goes on the sources page.** Thresholds are facts
  and are cited by clause, restated in capstat's own words. If the switching
  rules are ever relied on for conformity, check them against a licensed copy.
  *(b) The half that died at the monthly spend limit was re-run on 2026-07-22*
  and settled both open questions. Reduced inspection and the switching score
  are now implemented. The 5-vs-10 disagreement over the discontinuation
  threshold turned out to be an **edition artefact, not a conflict**:
  ANSI/ASQ Z1.4-2003 changed the rule from ten consecutive lots on tightened to
  five lots *not accepted*, so older material states the old figure. ISO 9.4 and
  Z1.4 8.4 agree on the current rule.
  *(c) That research also caught a real bug in capstat.* The first
  implementation counted lots *inspected* under tightened where clause 9.4
  counts lots *not accepted*, cumulatively. Anyone setting the threshold to 5
  believing they had implemented 9.4 would have got a materially different rule.
  Fixed, and pinned by a test that runs forty lots through tightened inspection
  with only four non-accepted among them.

  Split into sub-tasks, in order. Each is a gate for the next:

  - **T-0036a Provenance gate.** Read the two primary sources *first-hand*
    before any table is extracted: MIL-STD-105E Notice 3 (the cancellation
    notice carrying DISTRIBUTION STATEMENT A) and 17 U.S.C. 105(a). The
    licensing note above rests on subagent reports with quotes, which is
    second-hand and explicitly not good enough for the step that puts a
    standard's tables into an MIT repository. Record what was read, and where,
    in the reference YAML.
  - **T-0036b Obtain and extract.** Get the authoritative MIL-STD-105E text and
    extract Table I (sample size code letters: lot size x inspection level) and
    Tables II-A / II-B / II-C (normal / tightened / reduced: code letter x AQL
    -> n, Ac, Re) *mechanically*, by parsing the document -- not by hand. Hand
    typing ~16 code letters x ~26 AQL columns x 3 tables is where transcription
    errors come from; deterministic extraction plus the verification below is
    strictly safer. Arrow cells ("use the first plan below/above the arrow")
    must be represented as arrows, not silently resolved, because resolving one
    changes the sample size.
  - **T-0036c Verify every entry against T-0035.** For each normal-inspection
    cell compute Pa at its AQL from the core's own OC function and record it.
    Do not assert a fixed threshold: the standard does not hold Pa at the AQL
    constant, and pretending otherwise would manufacture failures. Assert the
    properties that are actually true -- Pa at the AQL rises with the sample
    size code letter for a fixed AQL, every cell's Ac is below its n, Re = Ac+1
    -- and *publish the computed Pa per cell* so the spread is visible rather
    than assumed. Any cell that cannot be reconciled gets named in the YAML,
    the way the four NIST table errors were.
  - **T-0036d The switching rules.** ISO 2859-1 and 105E are *schemes*, not
    plans: the protection comes from switching between normal, tightened and
    reduced inspection, and from discontinuation. A lookup that stops at the
    normal table gives users less than the standard promises while looking like
    compliance. This is the part with real substance -- and it is state over a
    sequence of lots, so it needs a deliberate answer to "where does that state
    live" given T-0026 and T-0040 (probably: the caller passes the history in,
    the library holds nothing).
  - **T-0036e Surface it.** Code letter + AQL lookup over the API and on the
    existing `/acceptance-sampling` page, next to the computed plan rather than
    instead of it, so the two can be compared -- which is the most useful thing
    this feature can do: show what the standard's plan actually costs you in
    risk against the plan your own numbers would have chosen.

  Standing constraint: ISO 2859-1's tables must not be copied. Cite it in prose
  for terminology and correspondence, ship 105E, and do not claim the two are
  identical -- "with minor changes" is the published wording.

- T-0038 [DEFERRED 2026-07-21, by decision] Server-side PDF endpoint. Neutral
  on principle -- it conflicts with no decision -- but it is the weakest of the
  four T-0018 themes: the print route already produces a vector PDF from the
  browser (T-0014), so this buys automation, not capability, in exchange for a
  heavy dependency (WeasyPrint or a headless browser) in an API that is
  currently small and pure. If it is ever wanted, the shape to build is a local
  CLI export rather than a service endpoint, given T-0026. Left open rather
  than closed, because the reason to defer is cost, not principle.

- ~~T-0041~~ **done 2026-07-22.** Save and reload a study as a JSON file:
  the format (`apps/web/lib/study-file.ts`, versioned, page-keyed, inputs only),
  the Save/Load controls, and all three hand-entered pages wired --
  `/acceptance-sampling`, `/gage-rr` and `/msa`.
  **`/` is deliberately not wired**, and that is the answer rather than an
  omission: its input is an uploaded CSV, so re-uploading the file is simpler
  than restoring it from JSON, and a study file holding thousands of
  measurements would be a copy of data the user already has.
  The open design question is **answered, by looking**: there is no shared
  document shape to find. The panels have nothing in common but strings (LSL/USL
  here, a 3-D grid there, number lists elsewhere), so the document carries a
  version, a page name, and a payload keyed per page. A single flat schema would
  have been invented rather than derived.
  `/` is the one page that may never need it: its input is an uploaded CSV, and
  re-uploading the file is easier than restoring it from JSON.
  Original scope note below, kept because the reasoning still holds.

- T-0041 (original) Save and reload a study as a JSON file. The carve-out kept when
  T-0040 was declined, and deliberately *not* persistence: a file the user
  owns, on their own disk, written and read by the browser -- no server, no
  database, no schema migration, nothing held between requests. Reverses
  nothing in T-0026.
  Scope when it is picked up: one versioned document per analysis page holding
  the inputs (the data, the spec limits, the chosen options), never the
  computed results -- results are recomputed from the validated core on load,
  so a stale file can never present numbers this version did not produce.
  A `schema_version` field from the first commit, and a load path that refuses
  an unknown version with a readable message rather than guessing.
  Open question for whoever takes it: whether the Gage R&R grid and the three
  MSA studies share one document shape or get their own. Answer it by looking
  at what the pages actually hold, not by designing upfront.
- T-0026 [DECIDED 2026-07-20: no public hosting; local only.] The maintainer
  would sooner run capstat locally than send measurement data to a third party,
  which is the right instinct for a tool people feed real production data into.
  So there is no public demo and no hosted API. `docker compose up` is the
  supported way to run it, and it needs no account, no cloud, and no data ever
  leaving the machine. Left in the docs for anyone who *does* want to host it:
  the measurement (~152 MB deps, ~1 s cold import) and why that points at a
  container host over serverless. But we are not doing it.
  A quieter consequence, worth stating: the web app is fully static (all three
  routes prerender), so if a public demo is ever wanted it needs only a static
  host (GitHub Pages, free) for the app plus a compute host for the API -- the
  `output: "standalone"` Docker setup is for self-hosting, not that.

## Done

Older Done entries (before 2026-10-01): `docs/task_done_bis_2026-Q3.md`.

- T-0132 (2027-01-01) **Nelson 1-4 use direct comparisons.**
  `rules.py:176-249,301-310,362-371` checks overlapping runs with Boolean masks.
  At a limit of 0.007 the next higher float used to round back to three sigma.
  Rule 1 now uses the same comparison as the chart for both rule sets.
  Rule 4 recognises fourteen strictly alternating readings at +/-1e-200.
  The limits alone are quiet but the default verdict is unstable.
  Evidence in `test_rules.py:89-137`, `test_stability.py:36-39` and
  `apps/api/tests/test_compute.py:375-386`. With the old rules, 10 of 12 new
  core cases failed. With the fix, the two core test files passed 79/79.
  Follow-up on the [dependency floor run](https://github.com/Xindaan/capstat/actions/runs/53097294897/job/164422062010)
  at `e77a3c4`. Under NumPy 1.26.0 the relative tolerance in
  `np.isclose` underflowed at the smallest positive float with
  `np.errstate(all="raise")`. The same exception reproduced in the
  isolated function on NumPy 1.24.3. In `rules.py:146-160` only the
  symmetry check allows underflow. The tolerance still rounds to zero
  and unequal subnormal widths are rejected. The two rule sets now have
  explicit symmetry and error-policy checks in `test_rules.py:116-126`.
  Repeating the commands below passed 1,429 tests with 100 % core and
  API coverage plus the separate tag test. Ruff and strict mypy passed.
- T-0133 (2027-01-01) **Lag-1 warnings survive changes of units.**
  `_autocorrelation.py:26-121` gets the scale from the two extrema, multiplies
  by a power of two (`ldexp` at extreme exponents) and removes the residual
  mean. Near warning thresholds, a grid check on the original readings
  proves when both sums were exact and reuses the deviations buffer. The
  remaining close cases use integer products. Both callers compare the
  rounded coefficient. The margin selects the arithmetic only and grows
  with sample size to allow for accumulation in long dot products.
  `test_lag1_precision.py:42-184` covers the RMS resolution boundary,
  extreme scales, offsets, 64 seeded series and 34 chart / 36 normality
  cases near the warning boundaries. Against the old calculation, 13 of
  the initial 15 tests failed. Twelve more check the scaling switch, offsets
  and repeated blocks. The reference formula and certified cases remain in
  `tests/references/nist_strd_univariate.yaml`, with the band in
  `tests/references/control_charts.yaml`. Other descriptive moments and the
  sigma zones for Nelson 5-8 are outside this change.

  **Checks for T-0132 and T-0133.** From this worktree root on Python 3.12.15
  with numpy 2.5.1 and the unchanged local checkout at `c6d12d4` in `$BASE`.
  These commands record the original layout. To repeat the benchmark after
  integration, point `BASE` to a separate checkout at that exact commit
  and use the same Python environment for both runs.
  Both test runs together passed 1,428 tests. The first passed 1,427 with
  100 % core and API statement and branch coverage and one SciPy Shapiro
  warning at n=100,000 in `test_limits.py`. The separate tag test passed
  using its own temporary Git repository with all Git transports denied
  (`scripts/tests/test_release_gates.py:333-356`). Ruff passed, 72 files
  already formatted. Strict mypy passed on 71 files. No frontend or release run.

  ```sh
  export BASE="$PWD/../../capstat"
  export PATH="$BASE/.venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1
  export PYTHONPATH="$PWD/packages/capstat-core/src:$PWD/apps/api/src"
  export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1
  ruff check --no-cache .
  ruff format --check --no-cache .
  MYPYPATH="$PYTHONPATH" python -B -m mypy --strict
  mkdir -p .pytest_cache
  export TMPDIR="$PWD/.pytest_cache"
  python -B -m pytest -q \
    --deselect=scripts/tests/test_release_gates.py::test_only_a_tag_is_a_release \
    --cov --cov-report=term-missing --cov-fail-under=95 --tb=short
  GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_ALLOW_PROTOCOL= \
    GIT_TERMINAL_PROMPT=0 python -B -m pytest -q \
    scripts/tests/test_release_gates.py::test_only_a_tag_is_a_release --tb=short
  PYTHONPATH="$BASE/packages/capstat-core/src" python -B scripts/benchmark_rules.py
  PYTHONPATH="$PWD/packages/capstat-core/src" python -B scripts/benchmark_rules.py
  ```

  Local medians from those last two commands, seven timed samples each.
  The rules include every returned window. Lag-1 uses five calls per sample.
  These measure synthetic core workloads without HTTP or plotting.

  | Workload | c6d12d4 (ms) | Worktree (ms) |
  | --- | ---: | ---: |
  | Nelson 1-4, 8,000 normal readings, 116 hits | 80.233 | 0.346 |
  | Nelson 1-4, 8,000 alternating, 7,987 hits | 100.514 | 10.295 |
  | Lag-1, 8,192 normal readings | 0.0181 | 0.0225 |
  | Lag-1, 8,192 at exactly 1/5, whole numbers | 0.0197 | 0.0355 |

  **T-0133 scaling check (separate run).** Use the same environment as above.

  ```sh
  PYTHONPATH="$BASE/packages/capstat-core/src" python -B scripts/benchmark_rules.py --lag1-scaling
  PYTHONPATH="$PWD/packages/capstat-core/src" python -B scripts/benchmark_rules.py --lag1-scaling
  ```

  | Readings | c6d12d4 ms | Worktree ms | c6d12d4 peak bytes | Worktree peak bytes |
  | --- | ---: | ---: | ---: | ---: |
  | 8,192 normal | 0.0173 | 0.0216 | 131,464 | 66,780 |
  | 8,192 at 1/5, whole | 0.0171 | 0.0336 | 131,464 | 66,780 |
  | 8,192 at 1/5, half | 0.0171 | 0.0323 | 131,464 | 66,780 |
  | 8,192 at 1/5, fine | 0.0172 | 6.3257 | 131,464 | 66,780 |
  | 65,536 normal | 0.0919 | 0.1084 | 1,048,968 | 525,532 |
  | 65,536 at 1/5, whole | 0.0926 | 0.1836 | 1,048,968 | 525,532 |
  | 65,536 at 1/5, half | 0.0923 | 0.1813 | 1,048,968 | 525,532 |
  | 65,536 at 1/5, fine | 0.0889 | 50.4505 | 1,048,968 | 525,532 |

  Each time is the median of seven untraced batches of five calls, per call.
  Treat these as local observations. The boundary series repeat the same
  zero-mean block ending in zero, multiplied by 1, 0.5 or `1 + 2**-40`.
  Each exact ratio is 1/5. For the fine series, `c6d12d4` returned
  0.20000000000000004 and 0.20000000000004511. Both would cross the
  normality threshold. The worktree returns 0.2 for all six cases. Fine
  readings still need the slower exact recomputation.

  A separate in-memory comparison alternated the first corrected version
  and this version seven times. At 65,536 values the medians went from
  0.26081 to 0.11103 ms for normal data (three calls per batch) and from
  36.43696 to 0.20042 ms for the whole-number boundary (one per batch).
  This was a local development check. The commands above compare the
  reproducible baselines, the original checkout and the final worktree.

  Peak bytes are the median of three separate single-call `tracemalloc`
  peaks with the float64 input already allocated. The 524,288-byte NumPy
  control buffer registered 524,384 bytes in each checkout. Between the two
  sizes the peak grew by 16 bytes per extra reading on `c6d12d4` and 8 in
  the worktree, including the fine case. The trace excludes untracked
  native memory and does not measure total process memory.

- T-0078 (2026-12-27) **Messages count points from 1, fields from 0.** The two
  control-chart warnings were the only messages that quoted an index; they now
  say "at point 10" or "at points 30, 31", the numbers on the chart axis and in
  the CLI. `violations`, `RuleViolation.point` and the JSON stay 0-based, and the
  README says so. Other messages with positions (lots, CSV rows, columns) already
  counted from 1. Negative check: with the old numbering the core test and the
  CLI test both fail.
- T-0130, eslint half (2026-12-27) **eslint 10 is in.** The crash on
  `context.getFilename` is gone since `eslint-config-next` 16.5.3 (PR #65), which
  wraps the plugins (`dist/rule-context.js`); no plugin release was needed. CI on
  PR #68 failed at 07:33 on 2026-12-25 and passed after its rebase at 08:16. The
  peer ranges of three plugins still end at eslint 9, so `npm ci` prints
  ERESOLVE warnings and installs. Checked that rules still fire: a missing `key`
  is reported. PR #68 closed itself after the merge.
- T-0113 (ARCH-17, ARCH-12) with T-0082 (2026-12-25) **A release is built only from
  a commit that passed CI, and its lockfiles are stamped by release-please.**
  Decided by the maintainer: before 0.6.0 goes out.
  * What the tag sits on: the merge commit on `main`, where the push runs CI. All
    jobs of the time ran and passed there for v0.4.5 and v0.5.0. But `publish`
    for 0.5.0 was started a minute after the merge, with CI still running.
  * `scripts/check_ci_passed.py` asks for every job of `ci.yml`; missing, running,
    skipped, cancelled or neutral stop the release. Run against both real tags:
    only "declared dependency floor" is missing, a job younger than they are.
  * CI on `main` is no longer cancelled by the next push. That happened twice
    (`7697bd4`, `187b8c5`) and would have blocked a release commit. CI can be
    started by hand for a tag without a run.
  * `publish.yml` has three jobs: build (no right to publish), publish (only
    `id-token`, only two actions, environment `pypi` as before), verify.
  * Found on the way: the lock check came after a `uv run` that repairs the lock,
    so it could never fail (measured on a stale lock). It now comes first, and it
    covers `package-lock.json`. CI installs with `uv sync --locked`.
  * Stamps: tried with release-please 17.13.1 itself on this tree, 0.5.0 to 0.6.0,
    without network. Two lines change in `uv.lock`, two in `package-lock.json`;
    `uv lock` would write the same bytes, `uv sync --locked` and `npm ci` pass.
  * `always-update`: without it release-please leaves an open release pull request
    alone while its text stays the same, so #63 would have kept its old locks.
  * CI on the release pull request: GitHub creates the run and holds it until
    "Approve workflows to run" is pressed (documented; seen on #63 as
    `action_required`, never pressed here so far). `workflow_dispatch` is no way
    around it, those checks do not count for a pull request.
  * Negative probes: 32 of 32 caught. Not tried: the three jobs on GitHub, which
    only the next release runs.
  * Run for real with 0.6.0 (2026-12-25): both lockfiles stamped in #63, its CI
    started by approval, all three `publish` jobs green, PyPI 20/20 files
    byte-identical with the tag. Asked within seconds of the upload,
    `verify_pypi_release.py` once reported a missing sdist; the repeat was green.

- T-0114 / ARCH-15 (2026-12-25) **The out-of-scope rule no longer forbids what was
  built.** Decided by the maintainer: `AGENTS.md` and `CONTRIBUTING.md` say "Do
  not build anything PLAN.md marks out of scope", without "for v0.1", and the
  list in `PLAN.md` no longer names acceptance sampling.

- T-0113 / ARCH-8 (2026-12-25) **CI starts the containers it builds.** The
  `images` job loads both images, runs `docker compose up --no-build --wait`,
  posts five readings to `/compute/capability` (Cp and Pp checked against values
  worked out by hand) and fetches the web page; logs on failure, always shut down.
  * Tried here without Docker: the two check steps, taken from the workflow file,
    against the real API and the standalone web server. They fail on a wrong
    number, a refused request and a server that is down.
  * Not tried: the container part. The first CI run on GitHub shows it.

- T-0129 (2026-12-25) **k-of-m run rules signal with the reading that completes
  them.** Decided by the maintainer: at once, not after a full window.
  * Nelson 5 and 6, Western Electric 2 and 3 count back from each reading, over
    what exists: `[2.5, 2.5]` flags the second point. Below `k` nothing fires.
  * What changes: series shorter than `m` can now signal, and in longer ones an
    early point is flagged beside the later one (`[2.5, 2.5, 2.5]`: points 2 and
    3, before only 3). From the `m`-th reading on nothing changes, and no series
    of `m` or more readings changes between "signal" and "no signal" (old and
    new code compared on 40,000 random cases, new code also against a count
    straight from the wording). The default, Nelson 1-4, is not affected.
  * The other rules have no such gap, their `k` is their `m`. A test extends
    charts reading by reading and holds that for all twelve rules.
  * False-alarm figures simulated again, now with 20,000 series: 119 / 91 / 73
    points to the first false alarm. Old and new code agree within the error;
    the former 115 / 90 / 74 were 4,000 series' noise.
  * Negative probes: 10 of 10 caught, the old code among them.
  * Not marked as breaking: release-please would then propose 1.0.0.

- T-0111 (2026-12-25) **Test-suite strength: the surviving mutants of the third
  review.** 143 mutants, the review's named ones plus neighbours, run against the
  suite as it was: 30 caught, 112 survived, one did not apply.
  * New: chart limits against the published factor table (R, s, MR, both means
    charts); Gage R&R with every component positive and three different
    dimensions; Anderson-Darling end to end against statsmodels 0.15.0; the
    boundary of each caveat; one raising and one silent call for each of 65
    warning codes; every optional request field against the core; the CLI's
    printed numbers; body limits across chunks; CORS.
  * Found on the way and fixed: `capstat capability --target` promised Cpm and
    never printed it. It does now, in the text report and as `cpm` in `--json`.
  * Negative probes against the new tests: 184 mutants (the 143 above and 41 for
    the CLI, CORS, codes and the release scripts), 183 caught. The survivor
    removes one of two resets of the same counter in `sampling_scheme.py`, which
    changes nothing; with both removed the new test fails.

- T-0113 (2026-12-25) **Release and CI hardening, the part inside the repository.**
  * ARCH-14: wheel and sdist carry `LICENSE` (seen in a local build of both).
  * ARCH-16: a numpy RuntimeWarning fails the test that caused it (probe: a 0/0
    put into `describe()` passes without the filter and fails with it).
  * ARCH-10: tests for both release scripts, without network. The lock check sent
    people to `uv lock` when only the tag was wrong; fixed.
  * ARCH-5: CI job on the oldest numpy and scipy the package declares. Tried
    locally on numpy 1.26.0, scipy 1.11.1, Python 3.11.
  * ARCH-4: Dependabot also covers npm and the Docker base images. It opens pull
    requests once this is on `main`.
  * ARCH-2 was already settled: `package-lock.json` says 0.5.0.
  * What changes how a release is made stays in the backlog.

- T-0114 (2026-12-25) **Documentation drift.** ARCH-6 (version in the README
  status, docs preview port, routes, workflow names, CI gates, Node version),
  ARCH-7 (an upload over 1 MB passes through a temporary file; measured: rolled
  over at 1.2 MB, closed after the request), ARCH-13 (API reference complete,
  with a test), CHART-8 (run rules quoted as run lengths: 370 / 115 / 90 / 74
  points, `scripts/simulate_caveats.py`), CHART-13 and CHART-17 (wording).

- T-0112 (2026-12-25) **Caveats the data would justify but nobody raised.** All four
  confirmed in the code first. Every threshold has a source; the figures quoted
  beside them come from `scripts/simulate_caveats.py` (seed 20261225).
  * CHART-5: `control-chart.autocorrelated` (I-MR, hence stability) and
    `time-weighted.autocorrelated` (EWMA, CUSUM) when the lag-1 autocorrelation
    leaves NIST's 95 % band `1.96 / sqrt(n)` (e-Handbook 1.3.3.1). The sentence
    says where Phase I limits really sit, `3 * sqrt(1 - r1)`; measured on
    simulated series, 0.72 % false alarms at rho = 0.2 against 0.73 % from the
    definition. X-bar charts are not checked: subgroup means are a different
    question and the finding did not cover them.
  * CAP-5: `capability.short-series` fires below 25, the number its own text
    cites. The control charts stay at 20, the lower end of the 20-25 they cite.
  * CAP-8: `normality.shapiro-wilk-extrapolated` beyond n = 5000. Measured, not
    assumed: the p-value there is too *large* -- at a nominal 5 % the test
    rejects 2.3 % of normal samples at n = 20,000 and 0.3 % at n = 100,000.
  * MSA-7: `gage-rr.small-study` below 10 parts or 3 operators (NIST 2.4.2:
    more than two operators; Minitab's white paper: 10 and 3 as the typical
    requirement; AIAG's own text not checked, no copy at hand).
  * 34 new tests, 17 of 17 negative probes caught.

- T-0128 (2026-12-25) **semver 6.3.1 / 7.8.5 -> 6.3.2 / 7.8.6 in the web lockfile
  (Dependabot alert 113, GHSA-rfgr-cjwv-66j6, medium).** Only the four semver
  entries change. Made with npm 11.6.2 in a scratch copy; npm 10.9.9 leaves the
  result unchanged, `npm ci` reports 0 vulnerabilities.

- T-0127 (2026-12-25) **Vite 8.3.5 -> 8.3.7 in the web lockfile (Dependabot alert
  111, GHSA-p4f5-76q4-ffq7 / CVE-2026-140097, CRITICAL).** Dev-only: Vite comes in
  through vitest, the app itself is built with Next.js. `package.json` unchanged.
  * Smallest fixed release; rolldown 1.2.15 -> 1.2.19, `source-map-js` 1.2.2 ->
    1.3.0 and Vite's own postcss follow from its ranges. A plain `npm update vite`
    would have jumped to 8.4.6, so the lock was made with npm 11.6.2 and a
    temporary override in a scratch copy, then normalised with npm 10.9.9.
  * `npm ci`, vitest 165/165, tsc, eslint and `next build` green; Playwright runs
    in CI.

- T-0081 (2026-12-24) **release-please drops a commit whose body has a line starting
  with `word(` -- diagnosed 2026-11-04, fixed upstream, closed by the
  maintainer without a check of our own (update of 2026-12-24 at the end).** The old
  suspect (multi-part scope with `!`) is cleared.
  * Diagnosed offline with release-please 17.11.2's own
    `parseConventionalCommits` (scratch install, no release, no GitHub): the
    0.3.0 commit `e3abe9f` fails at body line 29, `` `Caveat(` would prove
    ...``. The same message with a single scope, or without `!`, is dropped
    too; its header alone parses with the multi-part scope and `!`. Minimal
    cases: a body line beginning `foo(bar`, `` `foo(` ``, `one-two(bar` or
    `P(Hyp(N-1, ...) <= Ac) < 1/N` drops the *whole* commit; `see foo(bar`,
    `foo (bar` and `foo(bar) would` parse. The parser (`@conventional-commits/
    parser` ^0.4.1) reads such a line as the start of a footer token. The
    0.2.1 -> 0.3.0 bump needs no breaking footer to explain it: on 0.x a
    `feat` bumps the minor anyway.
  * Swept every visible commit since v0.3.0: one more is dropped, `1ca99bf`
    (T-0106, line 20 `P(Hyp(...`). Pushed, so not rewritten; PR #56 carries a
    `BEGIN_COMMIT_OVERRIDE` block with all eleven visible headers (checked:
    the parser reads 11 of 11). After the merge, check that T-0106 is in the
    release PR's changelog -- the override path is not yet proven on a merge
    commit.
  * Prevention as planned on 2026-11-04: a CI step on pull requests that runs
    the same parser over each visible commit and fails on a drop; and an
    `AGENTS.md` line for the maintainer to decide ("no body line may begin with
    an identifier directly followed by `(`; indent or reword it").
  * **Update 2026-12-24: neither is needed any more, so neither was added.**
    release-please now catches the parser error and retries with such lines
    indented by one space (`sanitizeBodyScopes` in its `commit.js`). The parser
    is unchanged at 0.4.1; a check built on it would refuse commits that
    release-please reads correctly.
    - Executed, `parseConventionalCommits` of both versions in a scratch
      install: 17.11.2 drops the four minimal cases above and 4 of the 167
      commits on `main` (`873cb54`, `e3abe9f`, `9b512e0`, `a44e184`); 17.13.1
      drops none of the minimal cases and only `a44e184`, whose header is no
      Conventional Commit.
    - `release-please.yml` uses the floating `@v5`, which is v5.0.4 today and
      bundles 17.13.1. By grep over the bundled `dist/index.js`: the fix is in
      v5.0.3 (2026-12-14) and v5.0.4, not in v5.0.0 to v5.0.2. Pinning the
      action to one of those would bring the defect back.
    - Searched for what is left: all 137,560 lines of one to four tokens from a
      19-token alphabet (brackets, backtick, colon, `!`, CR, ...). 17.13.1
      drops 828, every one with a bare carriage return inside the line.
    - The override path is proven: PR #56 landed as the squash commit `873cb54`,
      which 17.11.2 drops, and `CHANGELOG.md` lists T-0106 under that hash.
    - Not exercised: a release run on GitHub with such a commit since v5.0.3.
    - Decision of the maintainer, 2026-12-24: closed as fixed upstream. The
      alternative was a guard that runs release-please's own
      `parseConventionalCommits` over a pull request, at a 160-package install
      per run; today it would find only headers that are no Conventional Commit.

- T-0116, T-0120, T-0125 (2026-12-14) **Dependency backlog cleared.** On main
  `a0cf24b` (uv.lock: pandas 3.0.6, httpx2 2.13.1, mypy 2.4.0, ruff 0.16.10,
  fastapi 0.142.2 -- adds opentelemetry-api, API only -- filelock 4.3.0) and
  `caef504` (next 16.4.5, minimatch override `^11.0.8`, cross-spawn 7.1.2,
  zod 4.6.7), rebuilt on current main. npm audit 0. Gates: pytest 1066/1066,
  coverage 100 %, vitest 165/165, `next build`, Playwright 78/78; CI green on
  `dc728e3`. PRs #47, #48, #50, #51, #52, #57, #61 closed as superseded.

- T-0103 (2026-12-14) **Cpm on the overall sigma (CAP-2, CAP-3).** On
  branch `claude/laughing-rhodes-cd5cbd` (`7debac1`, `fix(capability)!`), as
  decided 2026-10-07: tau uses sigma_overall, an off-midpoint target uses
  min(USL-T, T-LSL)/(3 tau), a target outside [LSL, USL] is refused
  (`check_specification`, shared with the non-normal path; 422 on the API).
  Cpm shown in the capability panel. Negative probes: sigma_within (4 red),
  symmetric formula (2 red), range check removed (2 red). Breaking, released
  with T-0107 and T-0104.
- T-0104 (2026-12-14) **The run rules count in every verdict (CHART-6,
  CHART-7, CHART-9, WEB-14, MSA-5).** On branch `claude/laughing-rhodes-cd5cbd`
  (`f05338a`, `fix(stability)!`). Default Nelson 1-4 (`DEFAULT_NELSON_RULES`,
  as on the web, decided 2026-12-14): `stability(rules=...)` with `rules` and
  `rule_violations` in the report, `"rules"` on `/compute/stability`, CLI
  `--rules` (list or `none`) with `in_control`, `limits_in_control`, `rules`,
  `rule_violations` in `--json`. The web badge is green only with clean limits
  and rules, and says "Within limits" while the rules run or after they fail.
  Warning per chart, rule 1 not counted twice, wording "look for the cause on
  the chart named". False-alarm rate simulated (4,000 stable I-MR studies per
  N, seed 20261214): limits only 20/37/63 %, with Nelson 1-4 26/49/77 % at
  N = 25/50/100, in `docs/methods/control-charts.md`. Negative probes: core
  verdict ignoring rules, rule 1 counted twice, CLI verdict, API ignoring
  `rules`, web badge on limits only -- each red.
- T-0123 (2026-12-14) **Print tests red under `next dev`.** (`f4c11f1`) The app
  nav carries `aria-label="Main"`; both print tests locate it by that name and
  assert it visible before print media, so the hidden check cannot pass on an
  empty match. Negative probe: dropping `nav` from the print rule turns both
  red. Firefox/Safari print clipping split off as T-0126.
- T-0124 (2026-12-14) **A slow first upload replaced a later one.**
  (`b8480b3`) Reproduced in Playwright (a second file delivered while the
  first was in flight; the input is disabled then, so a user reaches it only
  through paths that bypass that). The panel numbers its uploads like
  `startRun` -- only the newest writes, reset discards in-flight answers --
  rather than moving onto `useComputation`, because the success also
  preselects a column. Negative probe: guard removed, test red. The `next dev`
  security notice is filed as T-0125.

- T-0101 (2026-12-14) **Results follow their inputs (WEB-4, UX-1, UX-4,
  WEB-27).** On branch `claude/laughing-rhodes-cd5cbd` (`28a3353`), ported by
  hand from the 2026-10-21 patch: `lib/use-computation.ts` files each result
  under the key of its inputs and lets only the newest run write; a result for
  changed inputs is hidden with a `StaleNote` (as the patch did), on all seven
  panels (the control chart already cancels in its effect). vitest 165/165,
  Playwright 73 passed + the two T-0123 failures; negative probe (key ignored):
  6/6 unit and 8/8 e2e tests red. The saved patch is no longer needed.

- T-0122 (2026-12-14) **U+202F as a thousands separator in ingest.** On branch
  `claude/laughing-rhodes-cd5cbd` (`7d074b4`): match and repair share one
  separator class (`_THOUSANDS_SEPARATORS`); negative probe: the U+202F case
  fails without it, and also when only the repair loses it.
- T-0107 (2026-12-14) **Switching-score fallback made conservative (SAMP-3,
  SAMP-14, SAMP-5).** On branch `claude/laughing-rhodes-cd5cbd` (`8220307`,
  `fix(sampling)!`): `apply_switching_rules(acceptance_number=...)`, also on
  the API and as an optional field in the web panel. Ac 0/1 scores +2 and
  refuses a tighter-AQL answer; a lot neither rule can score resets the score
  (lower bound), counted in `scheme.conservative-switching-score`; the
  reduced-not-authorised caveat names the cause only when the score reached the
  threshold. Property test over 600 random series: the fallback never relaxes
  before the standard. Breaking for callers relying on +2 for bare outcomes.
- T-0109 (2026-12-14) **Web app no longer hides or mangles core results.** On
  branch `claude/laughing-rhodes-cd5cbd` (`643aa1b`, `4c13562`): WEB-15
  normality caveats rendered, badge green only without them; WEB-16 mean,
  sigmas, Cpl/Cpu, Ppl/Ppu shown (Cpm waits for T-0103); WEB-6
  `formatSignificant` for measured quantities; WEB-13 print sizes textareas and
  inputs to their content (`field-sizing`, Chromium only); UX-14 status text on
  -700 steps, guarded in `lib/contrast.test.ts`, risk legend in words.

- T-0121 (2026-12-04) **Whole-number parameters in acceptance sampling
  and switching rules (SAMP-12).** Merged to main by the maintainer as PR #58
  (`187b8c5`, squash of `gate/t0121-sampling` `2ed901e`, tree identical).
  Re-checked 2026-12-08 on main: pytest 1032/1032, ruff, ruff format,
  mypy --strict green. Original entry:
  > **Status 2026-12-03:** done on branch `gate/t0121-sampling` (`2ed901e`,
  > SwitchingRules included, 990 tests, coverage 100 %), not merged.
  > (SAMP-12).** Left open by T-0105: `SamplingPlan(5.5, 1)` evaluates to NaN
  > risks, `Ac = 1.5` is judged as `Ac = 1`, and NaN passes every `<` guard in
  > `SamplingPlan`, `design_single_sampling_plan` and `SwitchingRules`.
  > Unfinished agent work exists (2026-10-21, never committed):
  > `~/src/.worktrees/_sicherung-20261124/capstat/impl-sampling_agent-ade2915e78c774d2a_base-1ca99bf.patch`
  > (+144 -8): a `check_count` helper in `_validation.py` (via
  > `operator.index`, bool refused, numpy ints stored as `int`), wired into
  > `SamplingPlan`, `accepts` and `design_single_sampling_plan`, plus tests --
  > including a `SwitchingRules` test whose production change is not in the
  > patch. `git apply --check` against main 3d889be: clean. Acceptance: all
  > count parameters refuse non-integers with a ValueError; gates green.

- T-0110 (2026-12-04) **Ingest robustness beyond T-0095.** Merged to main
  by the maintainer as PR #59 (`2b1bf6a`, squash of `gate/t0110-ingest`
  `4302487` + `d1ab5a6`, tree identical). Re-checked 2026-12-08 on main:
  pytest 1032/1032, ruff, ruff format, mypy --strict green. Follow-up:
  T-0122. Original entry:
  > **Status 2026-12-03:** done on branch `gate/t0110-ingest` (`4302487` +
  > `d1ab5a6`: occupied sheet extent measured, a forged `<dimension>` no
  > longer reaches pandas -- 16 KB file 749 MB -> 156 MB; README
  > troubleshooting), 1001 tests, coverage 100 %, not merged. Cost: every xlsx
  > is read once more (1.35 s of 5.04 s at 100,000 x 5).
  > CSV-only and all-or-nothing. API-7: xlsx date and boolean columns arrive as
  > measurement columns. API-5: `inf` cells come back as JSON null inside a
  > `list[float]`. API-4 (narrowed): a small xlsx with one stray far-right cell
  > needs gigabytes of RAM.
  > Unfinished agent work for this exists (2026-10-21, never committed):
  > `~/src/.worktrees/_sicherung-20261124/capstat/impl-ingest_agent-acf0da0dcc7da2790_base-708b52d.patch`
  > (`tabular.py` + `test_ingest.py`, +528 -20): placeholders such as "n.a." and
  > "-" as missing cells, decimal commas with space separators and exponents and
  > in xlsx too, a caveat for US-thousands lookalikes ("1,234"), a 1,000-column /
  > 5M-cell cap checked before the sheet is materialised, date/flag column
  > detection. `git apply --check` against main 3d889be: clean. Not yet run
  > through the gates; review before use.

- T-0119 (2026-11-05) **The ten open Dependabot alerts are closed; lock and
  version change only.** Each package raised to its smallest patched release:
  next 16.3.8 -> 16.4.1 (alerts 53-58: GHSA-673q-mjm6-r5xr and
  GHSA-2464-fhr4-w9xw CRITICAL, GHSA-p3m5-59mp-jv5r HIGH); virtualenv 21.14.9
  -> 21.14.13 (alerts 49-50); filelock 3.29.7 -> 4.2.1 (alerts 51-52; major
  step approved by the maintainer, no 3.x fix exists, dev-only via pre-commit
  -> virtualenv). Negative probe: npm audit critical 1 -> 0, pip-audit on the
  exported lock 10 -> 0. Tests: pytest 959/959, vitest 154/154; tsc, eslint,
  next build, pre-commit (fresh hook envs on filelock 4.2.1) green. Follow-up:
  T-0120.

- T-0095, T-0096, T-0097, T-0098, T-0099, T-0100, T-0102, T-0105, T-0106
  (implemented 2026-10-21 by parallel agents, integrated into
  `fix/review-2026-10-01` on 2026-11-04) **The silent-wrong-number items of
  the third review are fixed.** Each commit message carries the measurement
  before -> after, the red tests and the negative probe; this entry only
  indexes them.
  * T-0095 (`d90a896`): one-column German CSV, trailing delimiters and
    header-less files read correctly; the indistinguishable header-less
    `9,71` shape is refused with a named reason (API-1, API-6, TQ-14, TQ-17).
  * T-0096 (`6b1b135`): "zero spread" decided against the data's scale
    (`_validation.is_zero_spread`, threshold 2**-43 of max|x|).
    **Follow-up 2026-11-04 (`fix(core)`, compare a root spread without
    squaring it):** five callers squared a root before the helper took the
    root again; a Python float above ~1e154 raises `OverflowError`, which a
    Box-Cox fit with a large lambda reaches from ordinary readings --
    `capstat capability` on 30 rounded diameters crashed after the T-0095
    merge exposed the path. New `is_zero_deviation`; one regression case per
    caller, each caller reverted alone turns exactly its case red.
  * T-0097 (`08341aa`): percentile fit on the standardised sample (unit
    invariant: 0 of 320 rescalings move Ppk), fully specified
    Anderson-Darling score, gauge-rounded normal data recognised by a
    parametric bootstrap (switched off 2026-11-04, see T-0118), fewer than
    three distinct readings refused, a
    degenerate Box-Cox lambda refused with its true reason. Checked in the
    integrating session: the loc/scale back-mapping and the AD formula
    (NIST 1.3.5.14); the bootstrap calibration was not re-derived there.
  * T-0098 (`0a7dbbf`): the axis always contains UCL/LCL; limit values
    printed. T-0099 (`c782be7`): "Decide the lot" sends a valid plan, every
    mocked e2e request body is validated against `openapi.json`.
    T-0100 (`da16ede`): hand-entered numbers read the same in every locale.
  * T-0102 (`708b52d`): subgroups are cut by file row, so a blank cell
    shifts nothing (API and CLI).
  * T-0105 (`6734545`): non-finite and out-of-range parameters refused by
    `check_scalar`; API 422 instead of a 500. Left open: NaN in `rules.py`
    via the library, Box-Cox's caller-supplied lambda, SAMP-12.
  * T-0106 (`1ca99bf`): exact Type A AOQ
    `(D/N)((N-n)/N) P(Hyp(N-1, D-1, n) <= Ac)` and an exhaustive Type A AOQL
    with the exact stopping bound F(D) < 1/N. Re-derived in the integrating
    session: the identity `(D-x) h(x;N,D,n) = D (N-n)/N h(x;N-1,D-1,n)`, the
    hand case (10, 5, 0, D 1) = 0.05 and the bound.
  * Gates on the integrated branch (2026-11-04): 957 Python tests, coverage
    100 %, ruff, ruff format, mypy --strict, `export_openapi --check`; web:
    tsc, eslint, 152 vitest, Playwright 62/62 (after the T-0118 mock fix).

- T-0117 (2026-10-22) **Security update of locked dependencies (patch check
  2026-10-22); no code change.** Raised each flagged package to the smallest
  fixed release in its line.
  * `apps/web`: next 16.3.5 -> 16.3.8 and eslint-config-next 16.3.5 -> 16.3.8
    (GHSA-vcvr-r3jv-pc5j CRITICAL RCE in next/og, GHSA-cjq9-62q9-8jv4 HIGH SSRF,
    plus 5 MODERATE/LOW); vitest/@vitest/mocker 4.1.11 -> 4.1.12; vite 8.3.0 ->
    8.3.5 (fix 8.3.3, npm resolves the range to the latest patch;
    GHSA-587h-7wmj-h5pm); sharp 0.35.4 -> 0.35.5 (GHSA-wq5f-xc86-pv6w);
    source-map-js 1.2.1 -> 1.2.2 (GHSA-68fv-2mgg-jv7q); brace-expansion
    1.1.18/2.1.4/5.0.9 -> 1.1.21/2.1.7/5.0.12 (GHSA-6j4f-fj2g-mc7p,
    GHSA-qhr7-859c-m2p7, GHSA-q2hr-2g5m-vwhr).
  * `uv.lock`: certifi 2026.6.17 -> 2026.10.19 (GHSA-6q48-6c7w-9gw2 CRITICAL),
    urllib3 2.7.0 -> 2.8.0 (GHSA-8988-9cw3-xx77, GHSA-vxq7-64xx-v4gw),
    virtualenv 21.6.1 -> 21.14.9 (8 HIGH advisories, e.g. GHSA-c978-59m8-c77v);
    pulled in by virtualenv: packaging 26.2 -> 26.3, python-discovery 1.4.4 ->
    1.6.4.
  * Measured with an OSV batch query per lockfile: package-lock.json 27 hits
    (1 CRITICAL, 11 HIGH) -> 1; uv.lock 23 hits (1 CRITICAL, 10 HIGH) -> 0. Left
    open: braces 3.0.3 HIGH (GHSA-vfj7-8cjw-p6xm), no fixed release exists.
  * Tests on the old and the new lock: pytest 677 passed -> 677 passed; vitest
    79 -> 79; `next build`, `tsc --noEmit`, eslint green on both; ruff, ruff
    format, mypy and `uv pip check` green after. Playwright not run.
  * Note: `npm install vitest@^4.1.12` crashes in npm 10.9.9 (arborist
    `#loadPeerSet`: "Cannot read properties of null (reading 'edgesOut')");
    the vitest bump was done with npm 11.6.2, then re-normalized with npm
    10.9.9 (`npm install` restored the `@emnapi/*` entries npm 11 had dropped;
    `npm ci` clean).
