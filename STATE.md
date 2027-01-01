# STATE.md — capstat

Date: 2027-01-01

## Goal

Reference-validated SPC / capability / MSA library (Python) + FastAPI +
Next.js frontend as a professional MIT open-source project. Released: v0.6.0.
`capstat-core` 0.4.1, 0.4.2, 0.4.3, 0.4.5, 0.5.0 and 0.6.0 are on PyPI, each
verified byte-identical to its tag (`scripts/verify_pypi_release.py`). v0.4.0 and v0.4.4
stay tagged and unpublished (docs-only); `publish` is manual.

Success criterion -- Proposal, not yet confirmed by the maintainer: every number and
verdict the app prints is either right or carries a warning, shown by
reference-data tests (100 % coverage, mutants killed) and a published
byte-verified release.

## Status

- **T-0132 and T-0133** fix control chart limits, alternating runs and
  lag-1 decisions on top of `c6d12d4`. No package release in this change.
  T-0132 also covers the NumPy 1.26 underflow found in CI run 53097294897.
  TASK.md records the commands, 1,430 passing Python tests in two runs,
  100 % core and API coverage, and the timing comparison.
- **Released baseline 0.6.0** (2026-12-25, `72bce58`). The manual publish
  safeguards are T-0113 and T-0082. Local deployment remains the decision
  in T-0026. This change does not reverify published artifacts.
- **Third review 2026-10-01** (T-0095..T-0115): open are T-0108 (MSA-3) and
  T-0115.
- **T-0118:** rounding re-routing of T-0097 switched off until a reference
  case exists (decided 2026-11-04).
- Steering-file commits are `chore` (T-0094); an open release PR is normal.

## Live risks / pitfalls

- **T-0133** exact arithmetic costs extra on a fine grid near a decision
  boundary. At 65,536 readings, 0.1084 ms for normal data, 0.1836 ms for
  the whole-number 1/5 case and 50.4505 ms on the fine grid. All peaked
  at 525,532 additional traced bytes in the separate scaling check
  (`scripts/benchmark_rules.py --lag1-scaling`, details in TASK.md).
- **0.5.0 is breaking:** T-0107 (switching score), T-0103 (Cpm on
  sigma_overall, target inside the spec), T-0104 (Nelson 1-4 in `stability()`
  and the CLI exit code).
- **Keep `release-please-action` at v5.0.3 or later:** older ones drop a commit
  whose body has a line starting with `word(` (T-0081).
- **T-0131:** the control chart prints unrounded axis ends; the README figure is
  from before that and before T-0078.

## With the maintainer

- Confirm or edit the proposed success criterion above (Outcome is yours).
- T-0130: keep PR #69 (TypeScript 7) open, or ignore that major in dependabot.

## Next actions

1. **T-0131** axis labels of the control chart, then re-shoot the figures.
2. **T-0108** MSA-3 -- needs a sourced resolution criterion first.

## Dates

none

## Last done

- 2027-01-01 **T-0132 and T-0133** tested locally, including the stability
  response at +/-1e-200 (`apps/api/tests/test_compute.py:375`).
- 2026-12-27: **T-0078** messages count points from 1; **T-0130** eslint 10. On
  `main` (`a8f507c`), CI green. pytest 1388/1388, coverage
  100 %, vitest 165/165, Playwright 78/78.
- 2026-12-25: **Release 0.6.0**, with T-0113 (ARCH-17, ARCH-12) and T-0082.
- 2026-12-25: **T-0129, T-0113 (ARCH-8), T-0114 (ARCH-15)** via pull request.
- 2026-12-25: **T-0111..T-0114, T-0128** merged.
<!-- snapshot-ende -->

## Working method (keeps paying off — do not abandon it under time pressure)

1. **Compute from the definition; never transcribe a constant.** This caught a
   real error *in the published tables* (E2 = 2.660 is wrong; it is 2.6587).
2. **Validate against a source that did not produce the value.**
3. **Prefer identities to quoted numbers.** They hold for every dataset, and
   they disproved a false claim of mine in T-0006.
4. **Explain a discrepancy exactly rather than widening a tolerance.** A loose
   tolerance is where a real bug hides. **Values may carry a tolerance;
   decisions must not** (T-0008: NIST's first CUSUM signal is group 14, and ours
   is asserted to be group 14 exactly).
5. **Suspect your own test, and your own docstring, before the library.** Three
   tests in T-0008 were wrong, not the code. In T-0009 a *docstring claim* was
   wrong — I asserted the full Nelson set is "four times as jumpy"; simulation
   said eight times. Simulate the claim rather than repeating it.
6. **Find the sequence where two sources disagree.** WE rule 4 needs 8 points,
   Nelson rule 2 needs 9. A run of exactly 8 discriminates them — and that is
   what catches an off-by-one, which nothing downstream would reveal.
7. **Say what the numbers cannot say.** Every report carries warnings.

Older status, next actions, open decisions and the full "Last done" list:
`docs/state_archiv_2026-10-21.md` (verbatim) and `TASK.md` `## Done`.
