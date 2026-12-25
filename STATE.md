# STATE.md — capstat

Date: 2026-12-25

## Goal

Reference-validated SPC / capability / MSA library (Python) + FastAPI +
Next.js frontend as a professional MIT open-source project. Released: v0.5.0.
`capstat-core` 0.4.1, 0.4.2, 0.4.3, 0.4.5 and 0.5.0 are on PyPI, each verified
byte-identical to its tag (`scripts/verify_pypi_release.py`). v0.4.0 and v0.4.4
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
- **T-0111..T-0114 and T-0128 (semver) on `main`** since 2026-12-25 (`ef5e168`).
- **On `main` since 2026-12-25 (PR #71):** T-0129 (run
  rules signal at once), ARCH-8 (CI starts the containers), ARCH-15 (scope
  rule). Gates there: pytest 1343/1343, coverage 100 %, mypy --strict, ruff,
  tsc, eslint, prettier, vitest 165/165, `next build`, Playwright 78/78,
  mkdocs --strict. The container job runs on GitHub only.
- **Branch `ci/publish-safeguards`, not merged:** T-0113 with T-0082, to go in
  before 0.6.0 (pull request #63). `publish` asks for green CI on the tag, only
  the upload job may publish, release-please stamps both lockfiles. Gates: pytest
  1387/1387, coverage 100 %, the rest as above; Playwright not run (web
  unchanged, green on GitHub at `1eba8a7`).
- **Third review 2026-10-01** (T-0095..T-0115): open are T-0108 (MSA-3), T-0115
  and the maintainer's part of T-0113.
- **T-0118:** rounding re-routing of T-0097 switched off until a reference
  case exists (decided 2026-11-04).
- Steering-file commits are `chore` (T-0094); an open release PR is normal.

## Live risks / pitfalls

- **0.5.0 is breaking:** T-0107 (switching score), T-0103 (Cpm on
  sigma_overall, target inside the spec), T-0104 (Nelson 1-4 in `stability()`
  and the CLI exit code).
- **Keep `release-please-action` at v5.0.3 or later:** older ones drop a commit
  whose body has a line starting with `word(` (T-0081).
- **T-0078:** core warnings quote 0-based indices, app and CLI count from 1.

## With the maintainer

- Confirm or edit the proposed success criterion above (Outcome is yours).
- **T-0113:** required checks on `main` (setting; command in `docs/deployment.md`).

## Next actions

1. **Release 0.6.0** as described in `docs/deployment.md`: merge the branch
   above, see both lockfiles in #63, approve its CI, merge, wait for CI on
   `main`, run `publish` with `v0.6.0`.
2. **T-0108** MSA-3 -- needs a sourced resolution criterion first.

## Dates

none

## Last done

- 2026-12-25: **T-0113 (ARCH-17, ARCH-12), T-0082** on the branch above.
- 2026-12-25: **T-0129, T-0113 (ARCH-8), T-0114 (ARCH-15)** via pull request.
- 2026-12-25: **T-0111..T-0114, T-0128** merged.
- 2026-12-25: **T-0127** Vite 8.3.7 (critical advisory, dev-only).
- 2026-12-24: **T-0081** closed: the defect is fixed in release-please, no
  check added.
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
