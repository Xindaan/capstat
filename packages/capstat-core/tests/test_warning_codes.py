"""Every warning code, raised by the situation it names (T-0111, TQ-18).

The code is the half of a caveat a program may branch on (T-0074), so renaming
one is a breaking change. ``test_caveats.py`` checks that codes are well formed;
until this file 59 of 65 could be renamed without a test noticing. Here each
code is written out once, next to the smallest call that must raise it and one
that must not -- so a rename, a lost caveat and a caveat that fires always all
fail, and the list doubles as the reference of what exists.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import numpy as np
import pytest
from capstat_core import (
    LotResult,
    SamplingPlan,
    analyze_capability,
    apply_switching_rules,
    assess_normality,
    bias,
    box_cox_capability,
    capability,
    cusum_chart,
    evaluate_plan,
    ewma_chart,
    gage_rr,
    gage_rr_range,
    i_mr_chart,
    inspect_lot,
    linearity,
    percentile_capability,
    stability,
    xbar_r_chart,
)

Array = np.ndarray[Any, np.dtype[np.float64]]


def _normal(size: int | tuple[int, ...], seed: int = 5) -> Array:
    return np.random.default_rng(seed).normal(10.0, 1.0, size)


def _lognormal(size: int, seed: int = 1) -> Array:
    return np.exp(np.random.default_rng(seed).normal(1.0, 0.5, size))


def _bimodal(size: int) -> Array:
    return np.concatenate([_normal(size // 2), _normal(size - size // 2) + 40.0])


def _with(data: Array, index: Any, value: Any) -> Array:
    out = data.copy()
    out[index] = value
    return out


def _gage(noise: float, operators: tuple[float, ...] = (0.0, 0.1, -0.1)) -> Array:
    """10 parts one unit apart, three trials, the given operator offsets."""
    rng = np.random.default_rng(3)
    parts = np.arange(10.0)[:, None, None]
    offsets = np.array(operators)[None, :, None]
    readings: Array = parts + offsets + noise * rng.normal(size=(10, len(operators), 3))
    return readings


def _interaction() -> Array:
    """Readings that depend on part and operator together, and on nothing else."""
    signs = np.where(np.arange(10) % 2 == 0, 1.0, -1.0)[:, None, None]
    data: Array = _gage(0.01, (0.0, 0.0, 0.0))
    data[:, 1:2, :] += signs[:, :, 0:1]
    return data


STABLE = _normal(100)
SUBGROUPS = _normal((30, 5))
SPREAD_OUT = _with(SUBGROUPS, 4, [0.0, 5.0, 10.0, 15.0, 20.0])
SHIFTED = _with(SUBGROUPS, 4, SUBGROUPS[4] + 6.0)
LIMITS: dict[str, Any] = {"lsl": 5.0, "usl": 15.0}
WIDE: dict[str, Any] = {"lsl": 0.05, "usl": 90.0}
PLAN = SamplingPlan(sample_size=50, acceptance_number=2)
LOT_PLAN = SamplingPlan(sample_size=50, acceptance_number=2, lot_size=1000)
# Anderson-Darling p = 0.118, Shapiro-Wilk p = 0.034: either side of 5 %.
DISAGREEING = [7.7, 13.5, 9.9, 6.2, 6.0, 8.5, 6.9, 5.6, 10.6, 7.4]
DISAGREEING += [5.1, 5.6, 16.6, 5.1, 9.0, 8.0, 9.2, 10.7, 10.0, 7.0]
REFS = [2.0, 4.0, 6.0, 8.0, 10.0]
FLAT = [[r - 0.1, r + 0.1, r] for r in REFS]

# code -> (a call that must raise it, a call that must not)
Call = Callable[[], Any]
SCENARIOS: dict[str, tuple[Call, Call]] = {
    "bias.degenerate-t-test": (
        lambda: bias([5.0] * 5, 4.0),
        lambda: bias([5.0, 5.1, 4.9], 5.0),
    ),
    "bias.significant": (
        lambda: bias([5.0, 5.1, 4.9], 4.0),
        lambda: bias([5.0, 5.1, 4.9], 5.0),
    ),
    "capability.moving-range-on-subgroups": (
        lambda: capability(SUBGROUPS, **LIMITS, within_method="moving_range"),
        lambda: capability(SUBGROUPS, **LIMITS),
    ),
    "capability.no-subgroups": (
        lambda: capability(STABLE, **LIMITS),
        lambda: capability(SUBGROUPS, **LIMITS),
    ),
    "capability.no-target": (
        lambda: capability(SUBGROUPS, **LIMITS),
        lambda: capability(SUBGROUPS, **LIMITS, target=10.0),
    ),
    "capability.non-normal": (
        lambda: capability(_lognormal(200), **WIDE),
        lambda: capability(STABLE, **LIMITS),
    ),
    "capability.normality-untested": (
        lambda: capability(STABLE[:7], **LIMITS),
        lambda: capability(STABLE[:8], **LIMITS),
    ),
    "capability.one-sided-specification": (
        lambda: capability(STABLE, usl=15.0),
        lambda: capability(STABLE, **LIMITS),
    ),
    "capability.short-series": (
        lambda: capability(STABLE[:24], **LIMITS),
        lambda: capability(STABLE[:25], **LIMITS),
    ),
    "capability.unstable-process": (
        lambda: capability(SUBGROUPS + np.arange(30.0)[:, None], **LIMITS),
        lambda: capability(SUBGROUPS, **LIMITS),
    ),
    "control-chart.autocorrelated": (
        lambda: i_mr_chart(np.arange(30.0)),
        lambda: i_mr_chart(STABLE),
    ),
    "control-chart.dispersion-out-of-control": (
        lambda: xbar_r_chart(SPREAD_OUT),
        lambda: xbar_r_chart(SHIFTED),
    ),
    "control-chart.few-subgroups": (
        lambda: xbar_r_chart(SUBGROUPS[:19]),
        lambda: xbar_r_chart(SUBGROUPS[:20]),
    ),
    "control-chart.floored-lower-limit": (
        lambda: xbar_r_chart(_normal((30, 6))),
        lambda: xbar_r_chart(_normal((30, 7))),
    ),
    "control-chart.location-out-of-control": (
        lambda: xbar_r_chart(SHIFTED),
        lambda: xbar_r_chart(SUBGROUPS),
    ),
    "control-chart.phase-two": (
        lambda: xbar_r_chart(SUBGROUPS, center=10.0, sigma=1.0),
        lambda: xbar_r_chart(SUBGROUPS),
    ),
    "control-chart.range-inefficient": (
        lambda: xbar_r_chart(_normal((30, 11))),
        lambda: xbar_r_chart(_normal((30, 10))),
    ),
    "control-chart.time-order-assumed": (
        lambda: i_mr_chart(STABLE),
        lambda: xbar_r_chart(SUBGROUPS),
    ),
    "gage-rr.appraiser-variation-clamped": (
        lambda: gage_rr_range(_gage(1.0, (0.0, 0.0, 0.0))),
        lambda: gage_rr_range(_gage(0.1, (0.0, 2.0, -2.0))),
    ),
    "gage-rr.interaction-pooled": (
        lambda: gage_rr(_gage(0.2)),
        lambda: gage_rr(_interaction()),
    ),
    "gage-rr.marginal": (
        lambda: gage_rr(_gage(0.5)),
        lambda: gage_rr(_gage(0.05)),
    ),
    "gage-rr.ndc-inadequate": (
        lambda: gage_rr(_gage(3.0)),
        lambda: gage_rr(_gage(0.05)),
    ),
    "gage-rr.negative-variance": (
        lambda: gage_rr(_interaction()),
        lambda: gage_rr(_gage(0.05)),
    ),
    "gage-rr.small-study": (
        lambda: gage_rr(_gage(0.05)[:9]),
        lambda: gage_rr(_gage(0.05)),
    ),
    "gage-rr.tolerance-marginal": (
        lambda: gage_rr(_gage(0.05), tolerance=4.0),
        lambda: gage_rr(_gage(0.05), tolerance=100.0),
    ),
    "gage-rr.tolerance-unacceptable": (
        lambda: gage_rr(_gage(0.05), tolerance=1.0),
        lambda: gage_rr(_gage(0.05), tolerance=4.0),
    ),
    "gage-rr.unacceptable": (
        lambda: gage_rr(_gage(3.0)),
        lambda: gage_rr(_gage(0.5)),
    ),
    "gage-rr.zero-repeatability": (
        lambda: gage_rr(_gage(0.0)),
        lambda: gage_rr(_gage(0.05)),
    ),
    "linearity.exact-fit": (
        lambda: linearity(REFS, [[r + 0.5] * 2 for r in REFS]),
        lambda: linearity(REFS, FLAT),
    ),
    "linearity.significant-intercept": (
        lambda: linearity(REFS, [[v + 1.0 for v in row] for row in FLAT]),
        lambda: linearity(REFS, FLAT),
    ),
    "linearity.significant-slope": (
        lambda: linearity(REFS, [[v * 1.1 for v in row] for row in FLAT]),
        lambda: linearity(REFS, FLAT),
    ),
    "nonnormal.percentile-no-cpk": (
        lambda: percentile_capability(_lognormal(150), **WIDE),
        lambda: box_cox_capability(_lognormal(150), **WIDE),
    ),
    "nonnormal.small-sample-tails": (
        lambda: percentile_capability(_lognormal(99), **WIDE),
        lambda: percentile_capability(_lognormal(100), **WIDE),
    ),
    "nonnormal.target-unused": (
        lambda: analyze_capability(_bimodal(200), lsl=1.0, usl=90.0, target=30.0),
        lambda: analyze_capability(_bimodal(200), lsl=1.0, usl=90.0),
    ),
    "nonnormal.transform-failed": (
        lambda: box_cox_capability(_bimodal(200), lsl=1.0, usl=90.0),
        lambda: box_cox_capability(_lognormal(150), **WIDE),
    ),
    "nonnormal.transformed-scale": (
        lambda: box_cox_capability(_lognormal(150), **WIDE),
        lambda: percentile_capability(_lognormal(150), **WIDE),
    ),
    "normality.autocorrelation": (
        lambda: assess_normality(np.arange(30.0)),
        lambda: assess_normality(STABLE),
    ),
    "normality.large-sample": (
        lambda: assess_normality(_lognormal(1001)),
        lambda: assess_normality(_lognormal(1000)),
    ),
    "normality.low-power": (
        lambda: assess_normality(STABLE[:19]),
        lambda: assess_normality(STABLE[:20]),
    ),
    "normality.shapiro-wilk-extrapolated": (
        lambda: assess_normality(_normal(5001)),
        lambda: assess_normality(_normal(5000)),
    ),
    "normality.tests-disagree": (
        lambda: assess_normality(DISAGREEING),
        lambda: assess_normality(STABLE),
    ),
    "sampling.acceptance-is-not-evidence": (
        lambda: inspect_lot(PLAN, 2),
        lambda: inspect_lot(PLAN, 3),
    ),
    "sampling.accepts-every-sample": (
        lambda: inspect_lot(SamplingPlan(sample_size=5, acceptance_number=5), 0),
        lambda: inspect_lot(SamplingPlan(sample_size=5, acceptance_number=4), 0),
    ),
    "sampling.aoql-is-an-average": (
        lambda: evaluate_plan(LOT_PLAN, 0.01, 0.12),
        lambda: evaluate_plan(PLAN, 0.01, 0.12),
    ),
    "sampling.limiting-quality-worse-than-ltpd": (
        lambda: evaluate_plan(PLAN, 0.01, 0.05),
        lambda: evaluate_plan(PLAN, 0.01, 0.12),
    ),
    "sampling.lot-quantisation": (
        lambda: evaluate_plan(LOT_PLAN, 0.0105, 0.12, model="hypergeometric"),
        lambda: evaluate_plan(LOT_PLAN, 0.01, 0.12, model="hypergeometric"),
    ),
    "sampling.poisson-approximation": (
        lambda: inspect_lot(PLAN, 0, model="poisson"),
        lambda: inspect_lot(PLAN, 0),
    ),
    "sampling.rectifying-inspection-assumed": (
        lambda: evaluate_plan(LOT_PLAN, 0.01, 0.12),
        lambda: evaluate_plan(PLAN, 0.01, 0.12),
    ),
    "sampling.rejection-is-not-a-measurement": (
        lambda: inspect_lot(PLAN, 3),
        lambda: inspect_lot(PLAN, 2),
    ),
    "sampling.rejects-at-aql": (
        lambda: evaluate_plan(PLAN, 0.06, 0.12),
        lambda: evaluate_plan(PLAN, 0.01, 0.12),
    ),
    "sampling.sample-fraction-too-large": (
        lambda: inspect_lot(
            SamplingPlan(sample_size=11, acceptance_number=1, lot_size=100), 0
        ),
        lambda: inspect_lot(
            SamplingPlan(sample_size=10, acceptance_number=1, lot_size=100), 0
        ),
    ),
    "sampling.zero-acceptance-number": (
        lambda: inspect_lot(SamplingPlan(sample_size=5, acceptance_number=0), 0),
        lambda: inspect_lot(PLAN, 0),
    ),
    "scheme.conservative-switching-score": (
        lambda: apply_switching_rules([True]),
        lambda: apply_switching_rules([True], acceptance_number=1),
    ),
    "scheme.discontinued": (
        lambda: apply_switching_rules([False] * 5, start="tightened"),
        lambda: apply_switching_rules([False] * 4, start="tightened"),
    ),
    "scheme.ends-reduced": (
        lambda: apply_switching_rules([True], start="reduced"),
        lambda: apply_switching_rules([True, False], start="reduced"),
    ),
    "scheme.ends-tightened": (
        lambda: apply_switching_rules([True] * 4, start="tightened"),
        lambda: apply_switching_rules([True] * 5, start="tightened"),
    ),
    "scheme.no-switch": (
        lambda: apply_switching_rules([True] * 3),
        lambda: apply_switching_rules([False] * 3),
    ),
    "scheme.original-inspection-only": (
        lambda: apply_switching_rules([LotResult(accepted=True)]),
        lambda: inspect_lot(PLAN, 0),
    ),
    "scheme.per-class-of-nonconformities": (
        lambda: apply_switching_rules([True]),
        lambda: inspect_lot(PLAN, 0),
    ),
    "scheme.reduced-not-authorised": (
        lambda: apply_switching_rules([True]),
        lambda: apply_switching_rules([True], reduced_inspection_authorised=True),
    ),
    "stability.not-stable": (
        lambda: stability(_with(STABLE, 50, 30.0)),
        lambda: stability(STABLE[:30]),
    ),
    "time-weighted.autocorrelated": (
        lambda: cusum_chart(np.arange(30.0)),
        lambda: cusum_chart(STABLE),
    ),
    "time-weighted.no-sigma": (
        lambda: ewma_chart(STABLE, target=10.0),
        lambda: ewma_chart(STABLE, target=10.0, sigma=1.0),
    ),
    "time-weighted.no-target": (
        lambda: ewma_chart(STABLE, sigma=1.0),
        lambda: ewma_chart(STABLE, target=10.0, sigma=1.0),
    ),
    "time-weighted.steady-state-limits": (
        lambda: ewma_chart(STABLE, time_varying_limits=False),
        lambda: ewma_chart(STABLE),
    ),
}


@pytest.mark.filterwarnings("ignore:scipy.stats.shapiro:UserWarning")
@pytest.mark.parametrize("code", sorted(SCENARIOS))
def test_the_situation_raises_its_code_and_its_neighbour_does_not(code: str) -> None:
    raising, silent = SCENARIOS[code]
    assert code in {w.code for w in raising().warnings}
    assert code not in {w.code for w in silent().warnings}
