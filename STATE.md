# STATE.md — capstat

Date: 2026-12-14

## Goal

Reference-validated SPC / capability / MSA library (Python) + FastAPI +
Next.js frontend as a professional MIT open-source project. Released: v0.4.5
(2026-11-24, the 2026-10-01 review fixes). `capstat-core` 0.4.1, 0.4.2 and
0.4.3 and 0.4.5 are on PyPI, each verified byte-identical to its tag
(0.4.5: 19/19 files, `scripts/verify_pypi_release.py`). v0.4.0 and v0.4.4
stay tagged and unpublished (docs-only); `publish` is manual.

Success criterion -- Proposal, not yet confirmed by the maintainer: every number and
verdict the app prints is either right or carries a warning, shown by
reference-data tests (100 % coverage, mutants killed) and a published
byte-verified release.

## Status

- **M1-M6 complete, v0.1.0 released 2026-07-21; repo public** (2026-07-23).
  Local-only by decision (T-0026): `docker compose up`, no public demo.
- **Review fixes of 2026-12-14 pushed to `main`** (`d57d870`, CI green):
  T-0122, T-0107, T-0108 except MSA-3, T-0109, T-0101, T-0103, T-0104,
  T-0123, T-0124. Gates: pytest
  1066/1066, coverage 100 %, mypy --strict, ruff, tsc, eslint, prettier,
  vitest 165/165, Playwright 78/78.
- **Third review 2026-10-01** (T-0095..T-0115): open are T-0108 (MSA-3) and
  T-0111..T-0115.
- **T-0118:** rounding re-routing of T-0097 switched off until a reference
  case exists (decided 2026-11-04).
- Steering-file commits are `chore` (T-0094); an open release PR is normal.

## Live risks / pitfalls

- **Next release is breaking and pinned to 0.5.0** (maintainer, 2026-12-14,
  `Release-As: 0.5.0`; release-please would otherwise propose 1.0.0): T-0107
  (switching score), T-0103 (Cpm on sigma_overall, target inside the spec),
  T-0104 (Nelson 1-4 in `stability()` and the CLI exit code).
- **T-0125:** next 16.4.1 has seven MODERATE advisories (one applies to
  self-hosting); Dependabot PR #57 (16.4.5) fixes them. The `next dev`
  upgrade nudge was not followed.
- **T-0081:** a commit body line that starts with `word(` makes release-please
  drop the whole commit from the notes.
- **T-0078:** core warnings quote 0-based indices, app and CLI count from 1.

## With the maintainer

- **Release 0.5.0:** merge release PR #60 and publish to PyPI (see the
  PyPI version-trap steps: stamp uv.lock on the release branch first).
- **T-0125 / T-0116:** approve merging branch `deps/2026-12-14` (lock and
  override updates only, no code change).
- Confirm or edit the proposed success criterion above (Outcome is yours).

## Next actions

1. **T-0125/T-0116/T-0120** -- merge branch `deps/2026-12-14` (all
   dependency updates, gates green), then close the seven Dependabot PRs.
2. **T-0081** -- CI parser check for release-please notes.
3. **T-0108** MSA-3 -- needs a sourced resolution criterion first.

## Dates

none

## Last done

- 2026-12-14: **T-0103, T-0104** (both breaking), **T-0123, T-0124**, each
  with a negative probe.
- 2026-12-14: **T-0122, T-0107, T-0108 (MSA-1/4/6), T-0109, T-0101** fixed,
  each with a negative probe; merged to local `main`.
- 2026-12-04: **T-0121** whole-number sampling parameters (#58) and **T-0110**
  ingest robustness (#59) merged.
- 2026-11-24: **v0.4.5 on PyPI** (review fixes of 2026-10-01, verified 19/19).
- 2026-11-05: **T-0119** the ten open Dependabot alerts closed.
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
