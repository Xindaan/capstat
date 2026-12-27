"""Control-chart constants and Shewhart charts.

Sources and tolerances: ``references/control_charts.yaml``.

The constants are validated against published tables they were not copied from.
The charts are validated by the identity that every Shewhart limit is a
three-sigma limit: if a limit formula were mis-wired, ``A2 * Rbar`` would stop
equalling ``3 * sigma_within / sqrt(n)``.
"""

from __future__ import annotations

import math
import sys
import time
from collections.abc import Callable

import numpy as np
import pytest
import yaml
from capstat_core.constants import (
    A2,
    A3,
    B3,
    B4,
    D3,
    D4,
    E2,
    MAX_SUBGROUP_SIZE,
    c4,
    d2,
    d3,
)
from capstat_core.control_charts import (
    ChartPair,
    i_mr_chart,
    xbar_r_chart,
    xbar_s_chart,
)
from conftest import REFERENCES
from scipy import integrate, stats

Chart = Callable[..., ChartPair]

DOCUMENT = yaml.safe_load((REFERENCES / "control_charts.yaml").read_text())
CASES = {case["id"]: case for case in DOCUMENT["cases"]}

CONSTANT_ORDER = ("A2", "d2", "d3", "D3", "D4", "A3", "c4", "B3", "B4")
FUNCTIONS = {
    "A2": A2,
    "d2": d2,
    "d3": d3,
    "D3": D3,
    "D4": D4,
    "A3": A3,
    "c4": c4,
    "B3": B3,
    "B4": B4,
}


def _stable(
    k: int = 30, n: int = 5, sigma: float = 1.0, seed: int = 20260714
) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return rng.normal(loc=100.0, scale=sigma, size=(k, n))


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("n", range(2, 11))
def test_all_constants_match_the_published_table(n: int) -> None:
    case = CASES["control-chart-constants-table"]
    tol = case["tolerance"]["abs"]
    expected = dict(zip(CONSTANT_ORDER, case["expected"][n], strict=True))

    for name, value in expected.items():
        got = FUNCTIONS[name](n)
        assert got == pytest.approx(value, abs=tol), f"{name}({n})"


def test_d3_derivation_reproduces_d2_from_the_same_joint_density() -> None:
    """Internal consistency: d3 comes from the joint density of the sample
    minimum and maximum. Integrating that same density against (y - x) rather
    than (y - x)^2 must give back d2 -- which is computed by a completely
    different single integral. If the joint density were wrong, d3 would be
    wrong and this check would catch it.
    """

    def expected_range(n: int) -> float:
        def integrand(y: float, x: float) -> float:
            gap = float(stats.norm.cdf(y)) - float(stats.norm.cdf(x))
            return (
                (y - x)
                * n
                * (n - 1)
                * float(stats.norm.pdf(x))
                * float(stats.norm.pdf(y))
                * gap ** (n - 2)
            )

        value, _ = integrate.dblquad(
            integrand, -8.0, 8.0, lambda x: x, lambda _x: 8.0, epsabs=1e-10
        )
        return float(value)

    for n in (2, 5, 10):
        assert expected_range(n) == pytest.approx(d2(n), rel=1e-8), f"n={n}"


def test_e2_published_value_is_slightly_wrong_and_we_do_not_copy_it() -> None:
    """The tables print 2.660. They computed 3/d2 from a rounded d2 = 1.128.

    Our value is the exact one. The gap is 1.3e-3 -- larger than the table's own
    three-decimal rounding can account for, i.e. it is their error, not noise.
    """
    case = CASES["e2-published-value-is-slightly-wrong"]
    tol = case["tolerance"]["abs"]

    assert E2(2) == pytest.approx(case["expected"]["e2_exact"], abs=tol)
    assert E2(2) == pytest.approx(3.0 / d2(2), rel=1e-15)

    published = case["expected"]["e2_as_published"]
    assert abs(E2(2) - published) > 1e-3, (
        "the published E2 should differ from the exact value by more than "
        "rounding; if it no longer does, this note is stale"
    )
    # And here is where their value came from: 3 / (d2 rounded to 3 decimals).
    assert pytest.approx(published, abs=5e-4) == 3.0 / 1.128


def test_lower_dispersion_limits_are_floored_at_zero_for_small_subgroups() -> None:
    """D3 and B3 are zero for small n because the unclamped value is negative --
    and a range or standard deviation cannot be. Not a rounding convention."""
    for n in range(2, 7):
        assert D3(n) == 0.0
        assert 1.0 - 3.0 * d3(n) / d2(n) <= 0.0, f"unclamped D3({n}) should be <= 0"
    for n in range(2, 6):
        assert B3(n) == 0.0

    assert D3(7) > 0.0
    assert B3(6) > 0.0


def test_a2_and_a3_are_three_sigma_over_root_n() -> None:
    for n in range(2, 11):
        assert A2(n) == pytest.approx(3.0 / (d2(n) * math.sqrt(n)), rel=1e-15)
        assert A3(n) == pytest.approx(3.0 / (c4(n) * math.sqrt(n)), rel=1e-15)


def test_d4_and_b4_bracket_one_and_shrink_towards_it() -> None:
    """The limits tighten as subgroups grow: more data, less uncertainty."""
    assert D4(2) > D4(5) > D4(10) > 1.0
    assert B4(2) > B4(5) > B4(10) > 1.0


def test_range_constants_refuse_oversized_subgroups() -> None:
    with pytest.raises(ValueError, match="poor scale estimator"):
        d3(MAX_SUBGROUP_SIZE + 1)


def test_constants_are_fast_enough_to_build_a_chart_with() -> None:
    """A regression guard with teeth.

    d3 is a double integral. Written with `scipy.stats.norm.pdf/cdf` in the
    integrand it took **1.5 seconds per n** -- the scalar dispatch overhead, not
    the quadrature -- which meant `xbar_r_chart` blocked for 1.5 s on first call.
    The integrand now uses math.erfc/exp directly, and the same numbers come out
    to 1e-15. If someone reaches for scipy in there again for tidiness, this test
    fails.
    """
    from capstat_core.constants import _d3_cached

    _d3_cached.cache_clear()

    start = time.perf_counter()
    for n in range(2, 11):
        d3(n)
    elapsed = time.perf_counter() - start

    # Under coverage the integrand's line-by-line tracing dominates the wall
    # clock (~0.2s of real work becomes several seconds), so a sub-second bound
    # would flake there. The regression this guards against is orders of
    # magnitude -- 1.5s *per call*, i.e. ~13.5s bare and far worse instrumented --
    # so a generous ceiling under instrumentation still catches it with room to
    # spare, while the uninstrumented run keeps the tight bound.
    limit = 12.0 if _line_tracing_active() else 1.0
    assert elapsed < limit, (
        f"computing d3 for n=2..10 took {elapsed:.2f}s (limit {limit}s). It "
        "should take ~0.2s; 1.5s *per call* means the integrand is calling "
        "scipy on scalars again."
    )


def _line_tracing_active() -> bool:
    """True when a line tracer (coverage) is running, via either mechanism."""
    if sys.gettrace() is not None:
        return True
    monitoring = getattr(sys, "monitoring", None)
    if monitoring is not None:
        return monitoring.get_tool(monitoring.COVERAGE_ID) is not None
    return False


# ---------------------------------------------------------------------------
# Every Shewhart limit is a three-sigma limit
# ---------------------------------------------------------------------------


def test_xbar_r_limits_are_three_sigma_limits() -> None:
    tol = CASES["xbar-limits-are-three-sigma-limits"]["tolerance"]["rel"]
    data = _stable()
    pair = xbar_r_chart(data)
    n = pair.subgroup_size

    half_width = pair.location.limits.upper - pair.location.limits.center
    assert half_width == pytest.approx(3.0 * pair.sigma_within / math.sqrt(n), rel=tol)


def test_xbar_s_limits_are_three_sigma_limits() -> None:
    tol = CASES["xbar-limits-are-three-sigma-limits"]["tolerance"]["rel"]
    data = _stable()
    pair = xbar_s_chart(data)
    n = pair.subgroup_size

    half_width = pair.location.limits.upper - pair.location.limits.center
    assert half_width == pytest.approx(3.0 * pair.sigma_within / math.sqrt(n), rel=tol)


def test_individuals_limits_are_three_sigma_limits() -> None:
    tol = CASES["xbar-limits-are-three-sigma-limits"]["tolerance"]["rel"]
    values = np.random.default_rng(1).normal(100.0, 2.0, size=100)
    pair = i_mr_chart(values)

    half_width = pair.location.limits.upper - pair.location.limits.center
    assert half_width == pytest.approx(3.0 * pair.sigma_within, rel=tol)

    # ...which is also E2 * MRbar, the form the textbooks state.
    mrbar = pair.dispersion.limits.center
    assert half_width == pytest.approx(E2(2) * mrbar, rel=tol)


# ---------------------------------------------------------------------------
# The charts recover the process they were given
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("chart", [xbar_r_chart, xbar_s_chart])
def test_charts_recover_the_true_sigma(chart: object) -> None:
    data = _stable(k=200, n=5, sigma=2.5)
    pair = chart(data)  # type: ignore[operator]
    assert pair.sigma_within == pytest.approx(2.5, rel=0.05)


def test_xbar_r_and_xbar_s_agree_on_sigma() -> None:
    data = _stable(k=200, n=5)
    assert xbar_r_chart(data).sigma_within == pytest.approx(
        xbar_s_chart(data).sigma_within, rel=0.05
    )


def test_individuals_chart_recovers_the_true_sigma() -> None:
    values = np.random.default_rng(2).normal(50.0, 3.0, size=500)
    assert i_mr_chart(values).sigma_within == pytest.approx(3.0, rel=0.1)


def test_a_stable_process_is_in_control() -> None:
    pair = xbar_r_chart(_stable(k=25, n=5))
    assert pair.in_control is True
    assert pair.location.in_control and pair.dispersion.in_control


def test_false_alarm_rate_is_about_three_per_thousand() -> None:
    """Three-sigma limits should flag roughly 0.27 % of points on a process that
    is genuinely stable. No reference value gives us this; it is a property of
    the whole pipeline, and the only way to know the chart is neither
    trigger-happy nor blind."""
    flagged = total = 0
    for seed in range(60):
        pair = xbar_r_chart(_stable(k=25, n=5, seed=seed))
        flagged += len(pair.location.violations)
        total += pair.subgroups

    rate = flagged / total
    assert rate < 0.02, f"X-bar chart flags {rate:.2%} of a stable process"


# ---------------------------------------------------------------------------
# Signals
# ---------------------------------------------------------------------------


def test_a_shifted_subgroup_is_flagged_on_the_location_chart() -> None:
    data = _stable(k=30, n=5)
    data[17] += 10.0  # a large, sudden shift in one subgroup

    pair = xbar_r_chart(data)
    assert 17 in pair.location.violations
    assert pair.in_control is False
    assert pair.dispersion.in_control is True
    assert any("process centre has moved" in w for w in pair.warnings)


def test_a_burst_of_spread_is_flagged_on_the_dispersion_chart() -> None:
    data = _stable(k=30, n=5)
    data[9] = 100.0 + np.array([-15.0, -7.0, 0.0, 7.0, 15.0])  # same mean, huge spread

    pair = xbar_r_chart(data)
    assert 9 in pair.dispersion.violations
    assert pair.in_control is False


def test_an_unstable_spread_invalidates_the_location_chart_and_says_so() -> None:
    """The classic mistake this pair is built to prevent.

    The X-bar limits are computed from Rbar. If R itself is out of control, Rbar
    is an average of incomparable things and the X-bar limits derived from it
    mean nothing. The dispersion chart is judged first, loudly.
    """
    data = _stable(k=30, n=5)
    data[9] = 100.0 + np.array([-15.0, -7.0, 0.0, 7.0, 15.0])

    pair = xbar_r_chart(data)
    assert pair.dispersion.in_control is False
    assert any("Judge this first" in w for w in pair.warnings)
    assert any("mean nothing" in w for w in pair.warnings)


def test_in_control_is_the_and_of_both_charts() -> None:
    """A wandering spread means out of control even if every average lands
    inside limits that the wandering spread itself inflated."""
    data = _stable(k=30, n=5)
    data[9] = 100.0 + np.array([-15.0, -7.0, 0.0, 7.0, 15.0])

    pair = xbar_r_chart(data)
    assert pair.location.in_control is True
    assert pair.dispersion.in_control is False
    assert pair.in_control is False


def test_individuals_chart_flags_an_outlier() -> None:
    values = np.random.default_rng(3).normal(50.0, 1.0, size=60)
    values[40] = 70.0

    pair = i_mr_chart(values)
    assert 40 in pair.location.violations
    assert pair.in_control is False


# ---------------------------------------------------------------------------
# The honesty warnings
# ---------------------------------------------------------------------------


def test_individuals_chart_always_warns_about_time_order() -> None:
    """Shuffle the data and the limits still look perfectly reasonable. capstat
    cannot detect that, so it never stops saying so."""
    pair = i_mr_chart(np.random.default_rng(4).normal(10.0, 1.0, size=50))
    assert any("time order" in w for w in pair.warnings)
    assert any("nothing about them will look wrong" in w for w in pair.warnings)


def test_small_subgroups_warn_that_improvement_cannot_be_detected() -> None:
    pair = xbar_r_chart(_stable(k=25, n=5))
    assert pair.dispersion.limits.lower == 0.0
    assert any("cannot signal an *improvement*" in w for w in pair.warnings)


def test_larger_subgroups_regain_a_lower_limit() -> None:
    pair = xbar_r_chart(_stable(k=25, n=8))
    assert pair.dispersion.limits.lower > 0.0
    assert not any("cannot signal an *improvement*" in w for w in pair.warnings)


def test_too_few_subgroups_warns_about_phase_one_limits() -> None:
    pair = xbar_r_chart(_stable(k=6, n=5))
    assert any("Phase I trial limits" in w for w in pair.warnings)
    assert any("20-25" in w for w in pair.warnings)


def test_large_subgroups_recommend_the_s_chart() -> None:
    pair = xbar_r_chart(_stable(k=25, n=12))
    assert any("Prefer xbar_s_chart" in w for w in pair.warnings)


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------


def test_xbar_r_rejects_oversized_subgroups() -> None:
    data = _stable(k=5, n=MAX_SUBGROUP_SIZE + 1)
    with pytest.raises(ValueError, match="poor scale estimator"):
        xbar_r_chart(data)
    # ...but the s chart handles them.
    assert xbar_s_chart(data).sigma_within > 0.0


def test_subgroup_charts_reject_one_dimensional_data() -> None:
    with pytest.raises(ValueError, match="expected 2-D data"):
        xbar_r_chart([1.0, 2.0, 3.0, 4.0])


def test_subgroup_charts_reject_subgroups_of_one() -> None:
    with pytest.raises(ValueError, match="use i_mr_chart"):
        xbar_s_chart([[1.0], [2.0], [3.0]])


def test_subgroup_charts_need_at_least_two_subgroups() -> None:
    with pytest.raises(ValueError, match="at least 2 subgroups"):
        xbar_r_chart([[1.0, 2.0, 3.0]])


def test_charts_reject_non_finite_data() -> None:
    with pytest.raises(ValueError, match="NaN or infinite"):
        xbar_r_chart([[1.0, 2.0], [3.0, float("nan")]])
    with pytest.raises(ValueError, match="NaN or infinite"):
        i_mr_chart([1.0, 2.0, float("inf")])


def test_charts_are_immutable() -> None:
    pair = xbar_r_chart(_stable())
    with pytest.raises(AttributeError):
        pair.sigma_within = 1.0  # type: ignore[misc]
    with pytest.raises(AttributeError):
        pair.location.limits.center = 0.0  # type: ignore[misc]


# ---------------------------------------------------------------------------
# Phase II: limits from a known in-control period (T-0076)
# ---------------------------------------------------------------------------


def test_phase_two_limits_reduce_to_phase_one_when_given_the_same_baseline() -> None:
    """The identity that makes one code path safe for both phases.

    Hand a chart exactly the centre and sigma it would have estimated, and the
    limits must be the ones it estimates. That holds for every dataset, which
    is worth more here than any single published pair of limits -- and it is
    what says the Phase II arithmetic is the Phase I arithmetic.
    """
    rng = np.random.default_rng(17)
    groups = rng.normal(10.0, 1.0, size=(25, 5))

    estimated = xbar_r_chart(groups)
    supplied = xbar_r_chart(
        groups,
        center=estimated.location.limits.center,
        sigma=estimated.sigma_within,
    )

    assert supplied.phase == "II"
    assert estimated.phase == "I"
    for got, want in (
        (supplied.location.limits, estimated.location.limits),
        (supplied.dispersion.limits, estimated.dispersion.limits),
    ):
        assert got.center == pytest.approx(want.center, rel=1e-12)
        assert got.lower == pytest.approx(want.lower, rel=1e-12)
        assert got.upper == pytest.approx(want.upper, rel=1e-12)
    assert supplied.sigma_within == pytest.approx(estimated.sigma_within, rel=1e-12)

    # The same identity for the other two pairs.
    imr = i_mr_chart(groups.ravel())
    same = i_mr_chart(
        groups.ravel(), center=imr.location.limits.center, sigma=imr.sigma_within
    )
    assert same.location.limits.upper == pytest.approx(
        imr.location.limits.upper, rel=1e-12
    )
    xbar_s = xbar_s_chart(groups)
    same_s = xbar_s_chart(
        groups, center=xbar_s.location.limits.center, sigma=xbar_s.sigma_within
    )
    assert same_s.dispersion.limits.upper == pytest.approx(
        xbar_s.dispersion.limits.upper, rel=1e-12
    )


def test_a_phase_two_excursion_cannot_move_the_limits_meant_to_catch_it() -> None:
    """The reason Phase II exists -- and it is worse than "the shift is missed".

    Phase I limits are estimated from the data being plotted, so a sustained
    shift drags the centre line towards itself. Measured here: the centre moves
    from 9.98 to 11.18, which does not merely soften the signal on the shifted
    subgroups -- it condemns seven *stable* ones for sitting too far below a
    centre the shift invented. The chart misattributes the fault.

    Against a known baseline neither happens: exactly the five shifted
    subgroups signal, and nothing else.
    """
    rng = np.random.default_rng(19)
    stable = rng.normal(10.0, 1.0, size=(25, 5))
    baseline = xbar_r_chart(stable)

    disturbed = stable.copy()
    disturbed[20:] += 6.0  # a sustained shift over the last five subgroups
    shifted = {20, 21, 22, 23, 24}

    phase_one = xbar_r_chart(disturbed)
    phase_two = xbar_r_chart(
        disturbed,
        center=baseline.location.limits.center,
        sigma=baseline.sigma_within,
    )

    # Phase I moved its own centre line towards the shift...
    assert phase_one.location.limits.center > baseline.location.limits.center + 1.0
    # ...and then flagged stable subgroups against it.
    assert set(phase_one.location.violations) - shifted

    # Phase II held the baseline exactly, so the shift is all it reports.
    assert phase_two.location.limits.center == pytest.approx(
        baseline.location.limits.center, rel=1e-12
    )
    assert set(phase_two.location.violations) == shifted


def test_phase_two_replaces_the_trial_limit_caveat_rather_than_adding_to_it() -> None:
    """The Phase I warning is about estimating from the data under test.

    On a Phase II chart it is simply untrue, so it must not fire -- and the
    caveat that *does* apply is a different one.
    """
    rng = np.random.default_rng(23)
    short = rng.normal(10.0, 1.0, size=(6, 5))

    phase_one = xbar_r_chart(short)
    assert any(w.code == "control-chart.few-subgroups" for w in phase_one.warnings)
    assert not any(w.code == "control-chart.phase-two" for w in phase_one.warnings)

    phase_two = xbar_r_chart(short, center=10.0, sigma=1.0)
    assert not any(w.code == "control-chart.few-subgroups" for w in phase_two.warnings)
    assert any(w.code == "control-chart.phase-two" for w in phase_two.warnings)


def test_a_baseline_needs_both_halves_or_neither() -> None:
    """A known centre with an estimated sigma is neither phase.

    The limits would mix a parameter from a stable period with one taken from
    the data under test, and belong to no defensible chart at all.
    """
    rng = np.random.default_rng(29)
    groups = rng.normal(10.0, 1.0, size=(10, 4))

    for kwargs in ({"center": 10.0}, {"sigma": 1.0}):
        with pytest.raises(ValueError, match="both center and sigma"):
            xbar_r_chart(groups, **kwargs)
        with pytest.raises(ValueError, match="both center and sigma"):
            i_mr_chart(groups.ravel(), **kwargs)
        with pytest.raises(ValueError, match="both center and sigma"):
            xbar_s_chart(groups, **kwargs)


def test_a_baseline_sigma_must_be_positive() -> None:
    rng = np.random.default_rng(31)
    groups = rng.normal(10.0, 1.0, size=(10, 4))
    for bad in (0.0, -1.0):
        with pytest.raises(ValueError, match="strictly positive"):
            xbar_r_chart(groups, center=10.0, sigma=bad)


# One ulp above 3.3: readings that differ only in the last bit of a double.
_ONE_ULP_ABOVE_3_3 = float(np.nextafter(3.3, 4.0))


@pytest.mark.parametrize(
    ("chart", "data"),
    [
        (i_mr_chart, [3.3] * 20),
        (i_mr_chart, [5.0] * 8),
        (i_mr_chart, [3.3, _ONE_ULP_ABOVE_3_3] * 10),
        (xbar_r_chart, [[10.0, 10.0], [10.1, 10.1], [10.0, 10.0], [9.9, 9.9]]),
        (xbar_s_chart, [[10.0, 10.0], [10.1, 10.1], [10.0, 10.0], [9.9, 9.9]]),
        (xbar_s_chart, [[3.3] * 3] * 8),
    ],
    ids=[
        "imr-constant-3.3",
        "imr-constant-5.0",
        "imr-one-ulp-apart",
        "xbar-r-constant-within",
        "xbar-s-constant-within",
        "xbar-s-constant-3.3",
    ],
)
def test_phase_one_refuses_zero_spread(chart: object, data: object) -> None:
    """T-0096 / CHART-4: no within spread means no limits, not zero-width ones.

    Phase II, EWMA, CUSUM and capability already refuse a zero sigma. A Phase I
    Shewhart chart used to draw every limit on the centre line instead: constant
    5.0 came out "in control", constant 3.3 (whose float mean is one ulp off)
    flagged all 20 points, and identical readings inside each subgroup flagged
    every subgroup whose mean differs from the grand mean.
    """
    with pytest.raises(ValueError, match="zero spread"):
        chart(data)  # type: ignore[operator]


@pytest.mark.parametrize("chart", [i_mr_chart, xbar_r_chart, xbar_s_chart])
@pytest.mark.parametrize(
    ("field", "bad"),
    [
        ("center", math.nan),
        ("center", math.inf),
        ("sigma", math.nan),
        ("sigma", math.inf),
    ],
)
def test_a_non_finite_baseline_is_rejected(
    chart: object, field: str, bad: float
) -> None:
    """T-0105 / CHART-3: a NaN sigma passed ``sigma <= 0`` and produced NaN
    limits that no point can cross -- a green "in control" for the shaft
    example's outlier. An infinite sigma did the same with infinite limits.
    """
    groups = np.random.default_rng(5).normal(10.0, 1.0, size=(10, 4))
    data = groups.ravel() if chart is i_mr_chart else groups
    baseline = {"center": 10.0, "sigma": 1.0, field: bad}
    with pytest.raises(ValueError, match=f"{field} must be a finite number"):
        chart(data, **baseline)  # type: ignore[operator]


def test_a_baseline_sigma_still_judges_constant_data() -> None:
    """The refusal is about the *estimate*; a supplied sigma is a known fact."""
    pair = i_mr_chart([5.0] * 8, center=5.0, sigma=0.1)
    assert pair.in_control


# ---------------------------------------------------------------------------
# The limits themselves, against the published factor table (T-0111)
#
# The identity tests above check that A2 * Rbar is a three-sigma limit. They
# never read the limits off a *chart*, so an R chart drawn with 1.4 times its
# upper limit -- or with the s chart's factor -- passed the whole suite.
# ---------------------------------------------------------------------------


def _published(n: int) -> dict[str, float]:
    row = CASES["control-chart-constants-table"]["expected"][n]
    return dict(zip(CONSTANT_ORDER, row, strict=True))


@pytest.mark.parametrize("n", [3, 5, 8, 10])
def test_xbar_r_draws_the_published_limits(n: int) -> None:
    data = _stable(n=n)
    f = _published(n)
    mean = data.mean()
    rbar = np.ptp(data, axis=1).mean()
    pair = xbar_r_chart(data)

    # The table is printed to three decimals, so a limit can be off by half a
    # unit in the third place times the mean range.
    tol = 1e-3 * rbar
    assert pair.dispersion.limits.center == pytest.approx(rbar)
    assert pair.dispersion.limits.lower == pytest.approx(f["D3"] * rbar, abs=tol)
    assert pair.dispersion.limits.upper == pytest.approx(f["D4"] * rbar, abs=tol)
    assert pair.location.limits.center == pytest.approx(mean)
    assert pair.location.limits.lower == pytest.approx(mean - f["A2"] * rbar, abs=tol)
    assert pair.location.limits.upper == pytest.approx(mean + f["A2"] * rbar, abs=tol)


@pytest.mark.parametrize("n", [3, 5, 8, 10])
def test_xbar_s_draws_the_published_limits(n: int) -> None:
    data = _stable(n=n)
    f = _published(n)
    mean = data.mean()
    sbar = data.std(axis=1, ddof=1).mean()
    pair = xbar_s_chart(data)

    tol = 1e-3 * sbar
    assert pair.dispersion.limits.center == pytest.approx(sbar)
    assert pair.dispersion.limits.lower == pytest.approx(f["B3"] * sbar, abs=tol)
    assert pair.dispersion.limits.upper == pytest.approx(f["B4"] * sbar, abs=tol)
    assert pair.location.limits.center == pytest.approx(mean)
    assert pair.location.limits.lower == pytest.approx(mean - f["A3"] * sbar, abs=tol)
    assert pair.location.limits.upper == pytest.approx(mean + f["A3"] * sbar, abs=tol)


def test_individuals_chart_draws_limits_worked_by_hand() -> None:
    """Moving ranges 1, 2, 3, 2 have mean 2. For pairs d2 is exactly 2/sqrt(pi),
    so three sigma is 3 * 2 / d2 = 3 * sqrt(pi); D4(2) = 3.267 is tabulated."""
    pair = i_mr_chart([10.0, 11.0, 13.0, 10.0, 12.0])
    assert pair.dispersion.points == (1.0, 2.0, 3.0, 2.0)
    assert pair.dispersion.limits.center == 2.0
    assert pair.dispersion.limits.lower == 0.0
    assert pair.dispersion.limits.upper == pytest.approx(3.267 * 2.0, abs=2e-3)
    assert pair.location.limits.center == pytest.approx(11.2)
    assert pair.location.limits.lower == pytest.approx(11.2 - 3 * math.sqrt(math.pi))
    assert pair.location.limits.upper == pytest.approx(11.2 + 3 * math.sqrt(math.pi))


def test_a_point_exactly_on_a_limit_is_in_control() -> None:
    """Beyond the limit means beyond it: +/-3 sigma exactly does not signal.

    centre 0, sigma 1 and subgroups of 4 put the X-bar limits at exactly 1.5.
    """
    flat = [0.0] * 4
    on = xbar_r_chart([[1.5] * 4, [-1.5] * 4, flat], center=0.0, sigma=1.0)
    assert (on.location.limits.lower, on.location.limits.upper) == (-1.5, 1.5)
    assert on.location.violations == ()
    just = float(np.nextafter(1.5, 2.0))
    over = xbar_r_chart([[just] * 4, [-just] * 4, flat], center=0.0, sigma=1.0)
    assert over.location.violations == (0, 1)


# ---------------------------------------------------------------------------
# Where each caveat starts and stops (T-0111)
# ---------------------------------------------------------------------------


def _codes(pair: ChartPair) -> set[str]:
    return {w.code for w in pair.warnings}


@pytest.mark.parametrize("chart", [xbar_r_chart, xbar_s_chart])
def test_the_floored_limit_caveat_follows_the_factor_table(chart: Chart) -> None:
    """D3 is zero up to n = 6 and B3 up to n = 5; the caveat must agree, in
    Phase II as well, where the limits are floored just the same."""
    factor = "D3" if chart is xbar_r_chart else "B3"
    for n in range(2, 11):
        floored = _published(n)[factor] == 0.0
        for baseline in ({}, {"center": 100.0, "sigma": 1.0}):
            codes = _codes(chart(_stable(n=n), **baseline))
            assert ("control-chart.floored-lower-limit" in codes) is floored, n


def test_the_moving_range_chart_is_always_floored() -> None:
    for baseline in ({}, {"center": 100.0, "sigma": 1.0}):
        codes = _codes(i_mr_chart(_stable(n=1).ravel(), **baseline))
        assert "control-chart.floored-lower-limit" in codes


@pytest.mark.parametrize(("k", "expected"), [(19, True), (20, False)])
def test_few_subgroups_means_fewer_than_twenty(k: int, expected: bool) -> None:
    codes = _codes(xbar_r_chart(_stable(k=k)))
    assert ("control-chart.few-subgroups" in codes) is expected


@pytest.mark.parametrize(("n", "expected"), [(10, False), (11, True)])
def test_the_range_is_called_inefficient_from_eleven(n: int, expected: bool) -> None:
    codes = _codes(xbar_r_chart(_stable(n=n)))
    assert ("control-chart.range-inefficient" in codes) is expected


def test_the_largest_supported_subgroup_is_accepted() -> None:
    assert MAX_SUBGROUP_SIZE == 25
    # d2(25) = 3.931 in the published tables (Montgomery, Appendix VI).
    assert d2(25) == pytest.approx(3.931, abs=1e-3)
    assert xbar_r_chart(_stable(n=25)).subgroup_size == 25


def test_two_readings_are_enough_for_an_individuals_chart() -> None:
    assert i_mr_chart([1.0, 2.0]).dispersion.points == (1.0,)


def test_a_location_signal_is_not_offered_when_the_spread_is_out() -> None:
    """The location limits come from the spread. When that is out of control the
    report says so and withholds the location verdict instead of stacking both."""
    data = _stable()
    data[4] = 130.0
    only_location = _codes(xbar_r_chart(data))
    assert "control-chart.location-out-of-control" in only_location
    data[9] = [80.0, 90.0, 100.0, 110.0, 120.0]
    pair = xbar_r_chart(data)
    assert pair.location.violations and pair.dispersion.violations
    assert "control-chart.dispersion-out-of-control" in _codes(pair)
    assert "control-chart.location-out-of-control" not in _codes(pair)


def test_messages_count_points_from_one_and_fields_from_zero() -> None:
    """The chart axis, the CLI and the message name a point by the same number;
    only the field is an index (T-0078)."""
    subgroups = np.tile([99.0, 100.0, 101.0], (20, 1))
    subgroups[4] += 10.0  # the average moves, the range stays
    pair = xbar_r_chart(subgroups)
    assert pair.location.violations == (4,)
    assert "X-bar chart is out of control at point 5, while" in pair.warnings[0]

    readings = [10.0, 10.1] * 10
    readings[4] = 15.0
    pair = i_mr_chart(readings)
    assert pair.dispersion.violations == (3, 4)
    assert "moving range chart is out of control at points 4, 5. " in pair.warnings[0]
