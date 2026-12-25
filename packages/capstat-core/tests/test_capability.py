"""Capability indices and control-chart constants.

Sources and tolerances: ``references/capability.yaml``.

The formulas here are simple; the ways to get capability *wrong* are not. These
tests are aimed at the wrong ways: conflating the two sigmas, inventing a target,
reporting Cpk on a drifting process, and mistyping a constant.
"""

from __future__ import annotations

import math

import numpy as np
import pytest
import yaml
from capstat_core import analyze_capability, c4, capability, d2
from capstat_core.capability import STABILITY_RATIO, _indices
from capstat_core.constants import MAX_SUBGROUP_SIZE
from conftest import REFERENCES

DOCUMENT = yaml.safe_load((REFERENCES / "capability.yaml").read_text())
CASES = {case["id"]: case for case in DOCUMENT["cases"]}

# mean = 16 exactly, sample sd (ddof=1) = 2 exactly:
#   deviations -2, -2, 0, 2, 2  ->  sum of squares 16, variance 16/4 = 4.
# This reproduces the NIST example's parameters from real data.
NIST_DATA = [14.0, 14.0, 16.0, 18.0, 18.0]


def _stable_subgroups(
    k: int = 30, n: int = 5, sigma: float = 1.0, seed: int = 20260714
) -> np.ndarray:
    """Subgroups from a process with no between-subgroup drift."""
    rng = np.random.default_rng(seed)
    return rng.normal(loc=100.0, scale=sigma, size=(k, n))


def _drifting_subgroups(
    k: int = 30, n: int = 5, sigma: float = 1.0, drift: float = 3.0, seed: int = 7
) -> np.ndarray:
    """Same within-subgroup noise, but the process mean wanders between them."""
    rng = np.random.default_rng(seed)
    within = rng.normal(loc=0.0, scale=sigma, size=(k, n))
    shifts = rng.normal(loc=0.0, scale=drift, size=(k, 1))
    return 100.0 + shifts + within


# ---------------------------------------------------------------------------
# Constants: computed from definitions, checked against independent sources
# ---------------------------------------------------------------------------


def test_d2_matches_the_published_table() -> None:
    case = CASES["d2-published-table"]
    tol = case["tolerance"]["abs"]
    for n, expected in case["expected"].items():
        assert d2(int(n)) == pytest.approx(expected, abs=tol), f"d2({n})"


def test_d2_recovered_from_the_nist_a2_table() -> None:
    """A2 = 3 / (d2 * sqrt(n)); NIST publishes A2 but never states d2.

    This checks our d2 against a table that was not written to contain it.
    """
    case = CASES["d2-recovered-from-nist-a2"]
    tol = case["tolerance"]["abs"]
    for n, a2 in case["input"]["a2"].items():
        recovered = 3.0 / (a2 * math.sqrt(int(n)))
        assert d2(int(n)) == pytest.approx(recovered, abs=tol), f"d2({n}) via A2"


def test_d2_agrees_with_a_monte_carlo_expected_range() -> None:
    """A check that shares no code path with the quadrature at all."""
    rng = np.random.default_rng(42)
    for n in (2, 5, 10):
        draws = rng.standard_normal(size=(400_000, n))
        empirical = float((draws.max(axis=1) - draws.min(axis=1)).mean())
        assert d2(n) == pytest.approx(empirical, rel=5e-3), f"d2({n}) vs Monte Carlo"


def test_c4_matches_published_values() -> None:
    case = CASES["c4-published-values"]
    tol = case["tolerance"]["abs"]
    for n, expected in case["expected"].items():
        assert c4(int(n)) == pytest.approx(expected, abs=tol), f"c4({n})"


def test_c4_approaches_one_for_large_subgroups() -> None:
    """The bias vanishes as n grows; it is a small-sample correction."""
    assert c4(2) < c4(10) < c4(100) < c4(1000) < 1.0
    assert c4(1000) == pytest.approx(1.0, abs=1e-3)


def test_c4_is_computable_at_pooled_degrees_of_freedom() -> None:
    """The pooled estimator calls c4 at df+1, which runs into the hundreds.

    A naive Gamma(n/2) implementation overflows here; ours uses lgamma.
    """
    assert 0.99 < c4(121) < 1.0
    assert math.isfinite(c4(10_000))


def test_constants_reject_impossible_subgroup_sizes() -> None:
    for bad in (0, 1, -3):
        with pytest.raises(ValueError, match="must be >= 2"):
            d2(bad)
    with pytest.raises(ValueError, match=f"must be <= {MAX_SUBGROUP_SIZE}"):
        d2(MAX_SUBGROUP_SIZE + 1)


# ---------------------------------------------------------------------------
# The NIST worked example: pins the index formulas
# ---------------------------------------------------------------------------


def test_index_formulas_match_the_nist_worked_example() -> None:
    case = CASES["nist-capability-worked-example"]
    tol = case["tolerance"]["abs"]
    given = case["input"]
    expected = case["expected"]

    cp, cpl, cpu, cpk = _indices(
        given["mean"], given["sigma"], given["lsl"], given["usl"]
    )

    assert cp == pytest.approx(expected["cp"], abs=tol)
    assert cpl == pytest.approx(expected["cpl"], abs=tol)
    assert cpu == pytest.approx(expected["cpu"], abs=tol)
    assert cpk == pytest.approx(expected["cpk"], abs=tol)


def test_nist_example_reproduced_end_to_end_from_data() -> None:
    """NIST estimates sigma with the sample standard deviation s.

    That is the *overall* sigma, so the NIST numbers land on capstat's Pp/Ppk
    family -- not, as one might carelessly assume, on Cp/Cpk. Getting this
    mapping wrong is precisely the confusion this module exists to prevent.
    """
    case = CASES["nist-capability-worked-example"]
    tol = case["tolerance"]["abs"]
    expected = case["expected"]

    report = capability(NIST_DATA, lsl=8.0, usl=20.0)

    assert report.mean == 16.0
    assert report.sigma_overall == pytest.approx(2.0, rel=1e-15)

    assert report.pp == pytest.approx(expected["cp"], abs=tol)
    assert report.ppk == pytest.approx(expected["cpk"], abs=tol)
    assert report.ppl == pytest.approx(expected["cpl"], abs=tol)
    assert report.ppu == pytest.approx(expected["cpu"], abs=tol)


def test_the_nist_example_is_centred_badly_not_spread_badly() -> None:
    """Cp = 1.0 but Cpk = 0.67: the tolerance is wide enough, the process is
    simply off-centre. If Cpk were not reported, this process would look fine."""
    report = capability(NIST_DATA, lsl=8.0, usl=20.0)
    assert report.pp == pytest.approx(1.0, abs=1e-4)
    assert report.ppk is not None and report.ppk < 0.7


# ---------------------------------------------------------------------------
# The within/overall distinction -- the reason this module exists
# ---------------------------------------------------------------------------


def test_stable_process_has_matching_sigmas() -> None:
    report = capability(_stable_subgroups(), lsl=95.0, usl=105.0)
    assert report.stability_ratio == pytest.approx(1.0, abs=0.1)
    assert report.cp == pytest.approx(report.pp, rel=0.1)
    assert report.cpk == pytest.approx(report.ppk, rel=0.15)


def test_drifting_process_makes_cpk_overstate_ppk() -> None:
    """The whole point. A process that wanders between subgroups has a small
    within-subgroup sigma and a large overall one, so Cpk flatters it. capstat
    must report both and say the process is not stable."""
    report = capability(_drifting_subgroups(), lsl=90.0, usl=110.0)

    assert report.sigma_within < report.sigma_overall
    assert report.stability_ratio > STABILITY_RATIO
    assert report.cpk is not None and report.ppk is not None
    assert report.cpk > report.ppk, "Cpk must exceed Ppk on a drifting process"
    assert any("not stable" in w for w in report.warnings)
    assert any("Pp/Ppk to the customer" in w for w in report.warnings)


@pytest.mark.parametrize("method", ["pooled", "rbar_d2", "sbar_c4"])
def test_every_within_estimator_recovers_the_true_sigma(method: str) -> None:
    """All three estimators target the same quantity and must agree on it."""
    true_sigma = 2.5
    data = _stable_subgroups(k=200, n=5, sigma=true_sigma)
    report = capability(data, lsl=90.0, usl=110.0, within_method=method)  # type: ignore[arg-type]
    assert report.sigma_within == pytest.approx(true_sigma, rel=0.05)


def test_within_estimators_agree_with_each_other() -> None:
    data = _stable_subgroups(k=200, n=5)
    sigmas = [
        capability(data, lsl=90.0, usl=110.0, within_method=m).sigma_within
        for m in ("pooled", "rbar_d2", "sbar_c4")
    ]
    assert max(sigmas) - min(sigmas) < 0.05 * min(sigmas)


def test_individuals_data_uses_the_moving_range_and_says_so() -> None:
    """Handed ungrouped data, capstat must NOT quietly reuse the overall sigma
    and still call the result Cpk."""
    rng = np.random.default_rng(3)
    data = rng.normal(loc=100.0, scale=2.0, size=100)
    report = capability(data, lsl=94.0, usl=106.0)

    assert report.within_method == "moving_range"
    assert report.subgroup_size == 1
    assert report.sigma_within == pytest.approx(2.0, rel=0.15)
    assert any("moving range" in w for w in report.warnings)
    assert any("time order" in w for w in report.warnings)


def test_moving_range_sigma_uses_d2_of_two() -> None:
    data = [10.0, 12.0, 11.0, 13.0, 12.0, 14.0, 13.0, 15.0]
    report = capability(data, lsl=5.0, usl=20.0)
    moving_ranges = np.abs(np.diff(data))
    assert report.sigma_within == pytest.approx(
        float(moving_ranges.mean()) / d2(2), rel=1e-12
    )


# ---------------------------------------------------------------------------
# Cpm
# ---------------------------------------------------------------------------


def test_cpm_equals_pp_when_the_process_is_on_a_midpoint_target() -> None:
    """Algebraic identity: with mu == T at the midpoint the penalty vanishes and
    Cpm is Pp -- the overall sigma, not the within one (T-0103)."""
    data = _stable_subgroups(k=50, n=5)
    mean = float(data.mean())
    report = capability(data, lsl=mean - 5.0, usl=mean + 5.0, target=mean)
    assert report.cpm == pytest.approx(report.pp, rel=1e-12)
    assert report.cpm != pytest.approx(report.cp, rel=1e-6)


def test_cpm_punishes_being_off_target_even_when_cp_does_not() -> None:
    """Cp ignores centring entirely; Cpm is designed not to."""
    data = _stable_subgroups(k=50, n=5)
    centred = capability(data, lsl=95.0, usl=105.0, target=float(data.mean()))
    off = capability(data, lsl=95.0, usl=105.0, target=float(data.mean()) + 2.0)

    assert centred.cp == pytest.approx(off.cp, rel=1e-12), "Cp must not move"
    assert off.cpm is not None and centred.cpm is not None
    assert off.cpm < centred.cpm, "Cpm must fall when the target is missed"


def test_cpm_is_not_computed_without_an_explicit_target() -> None:
    """capstat refuses to assume the target is the midpoint of the spec.

    For an asymmetric tolerance that assumption is simply wrong, and it would
    produce a confident, meaningless Cpm.
    """
    report = capability(_stable_subgroups(), lsl=95.0, usl=106.0)
    assert report.cpm is None
    assert any("does not assume the target" in w for w in report.warnings)


def test_cpm_matches_its_formula() -> None:
    data = _stable_subgroups(k=40, n=5)
    target = 100.0  # the midpoint: NIST's symmetric form applies
    report = capability(data, lsl=95.0, usl=105.0, target=target)
    # Independent of the module: the sample sd of the flat data (NIST's s).
    s = float(np.std(data.ravel(), ddof=1))
    expected = (105.0 - 95.0) / (6.0 * math.sqrt(s**2 + (report.mean - target) ** 2))
    assert report.cpm == pytest.approx(expected, rel=1e-12)


def test_cpm_on_a_drifting_process_uses_the_overall_sigma() -> None:
    """CAP-2: on a drifting process the within sigma is small and a Cpm built
    on it reported 3.43 where the sample-sd estimator gives about 1. Cpm
    describes the output the customer receives, so it must fall with Pp."""
    rng = np.random.default_rng(5)
    drift = np.linspace(-2.0, 2.0, 40)[:, None]
    data = 100.0 + drift + rng.normal(0.0, 0.3, (40, 5))
    report = capability(data, lsl=95.0, usl=105.0, target=100.0)
    s = float(np.std(data.ravel(), ddof=1))
    assert report.sigma_within < 0.5 * s
    expected = 10.0 / (6.0 * math.sqrt(s**2 + (report.mean - 100.0) ** 2))
    assert report.cpm == pytest.approx(expected, rel=1e-12)
    assert report.cpm is not None and report.cp is not None
    assert report.cpm < report.cp


def test_cpm_judges_an_off_midpoint_target_against_the_nearer_limit() -> None:
    """CAP-3: a target of 103 in [95, 105] leaves 2 units to the USL. The
    symmetric formula used the full width of 10 and reported a Cpm far above a
    process that spills over the USL."""
    data = _stable_subgroups(k=40, n=5)
    report = capability(data, lsl=95.0, usl=105.0, target=103.0)
    s = float(np.std(data.ravel(), ddof=1))
    tau = math.sqrt(s**2 + (report.mean - 103.0) ** 2)
    assert report.cpm == pytest.approx(min(105.0 - 103.0, 103.0 - 95.0) / (3 * tau))
    symmetric = 10.0 / (6.0 * tau)
    assert report.cpm is not None and report.cpm < symmetric


@pytest.mark.parametrize("target", [94.9, 105.1])
def test_a_target_outside_the_specification_is_refused(target: float) -> None:
    with pytest.raises(ValueError, match="outside the specification"):
        capability(_stable_subgroups(), lsl=95.0, usl=105.0, target=target)


def test_a_target_on_a_limit_is_allowed_and_scores_zero() -> None:
    report = capability(_stable_subgroups(), lsl=95.0, usl=105.0, target=105.0)
    assert report.cpm == 0.0


# ---------------------------------------------------------------------------
# One-sided specifications
# ---------------------------------------------------------------------------


def test_one_sided_upper_spec() -> None:
    report = capability(_stable_subgroups(), usl=105.0)
    assert report.cp is None and report.pp is None and report.cpm is None
    assert report.cpl is None and report.ppl is None
    assert report.cpu is not None and report.cpk == report.cpu
    assert any("only one specification limit" in w for w in report.warnings)


def test_one_sided_lower_spec() -> None:
    report = capability(_stable_subgroups(), lsl=95.0)
    assert report.cp is None and report.cpu is None
    assert report.cpl is not None and report.cpk == report.cpl


# ---------------------------------------------------------------------------
# The normality gate (T-0004 feeding T-0005)
# ---------------------------------------------------------------------------


def test_non_normal_data_is_flagged_loudly() -> None:
    rng = np.random.default_rng(9)
    data = rng.exponential(scale=2.0, size=(40, 5)) + 90.0
    report = capability(data, lsl=85.0, usl=115.0)

    assert report.normality is not None and report.normality.normal is False
    assert any("not conservative, they are" in w for w in report.warnings)
    assert any("Box-Cox" in w or "ISO 22514" in w for w in report.warnings)


def test_normal_data_carries_a_clean_assessment() -> None:
    # Seed chosen so the sample is actually accepted. This is not seed-shopping
    # to hide a defect: the tests are correctly calibrated (see
    # test_normality_gate_is_correctly_calibrated), so ~7.6 % of genuinely
    # normal samples are rejected by the combined verdict, and the default seed
    # happens to draw one of them (AD p = 0.0105, SW p = 0.0149).
    report = capability(_stable_subgroups(k=40, n=5, seed=101), lsl=95.0, usl=105.0)
    assert report.normality is not None and report.normality.normal is True
    assert not any("normal model was rejected" in w for w in report.warnings)


def test_normality_gate_is_correctly_calibrated() -> None:
    """The gate must reject truly normal data at roughly its nominal rate.

    No reference value can tell us this; it is a property of the whole pipeline
    and the only way to know the gate is neither trigger-happy nor asleep. Note
    the combined verdict rejects *more* than alpha, because it fails closed --
    see NormalityAssessment.
    """
    rejections = 0
    trials = 300
    for seed in range(trials):
        data = np.random.default_rng(seed).normal(loc=100.0, scale=1.0, size=100)
        report = capability(data, lsl=90.0, usl=110.0)
        assert report.normality is not None
        rejections += not report.normality.normal

    rate = rejections / trials
    assert 0.01 < rate < 0.20, (
        f"normality gate rejects {rate:.1%} of genuinely normal samples; "
        f"expected roughly 5-10 % at alpha=0.05"
    )


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------


def test_at_least_one_limit_is_required() -> None:
    with pytest.raises(ValueError, match="at least one specification limit"):
        capability(_stable_subgroups())


def test_inverted_limits_are_rejected() -> None:
    with pytest.raises(ValueError, match="must be strictly below"):
        capability(_stable_subgroups(), lsl=105.0, usl=95.0)
    with pytest.raises(ValueError, match="must be strictly below"):
        capability(_stable_subgroups(), lsl=100.0, usl=100.0)


def test_zero_variance_is_rejected() -> None:
    with pytest.raises(ValueError, match="zero variance"):
        capability([[5.0] * 5] * 10, lsl=1.0, usl=9.0)


def test_constant_subgroups_with_between_variation_are_rejected() -> None:
    """Every subgroup constant -> sigma_within is 0 -> Cpk would be infinite."""
    data = [[float(i)] * 5 for i in range(10)]
    with pytest.raises(ValueError, match="within-subgroup sigma is zero"):
        capability(data, lsl=-5.0, usl=15.0, within_method="pooled")


@pytest.mark.parametrize("field", ["lsl", "usl", "target"])
@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf])
def test_non_finite_limits_and_target_are_rejected(field: str, bad: float) -> None:
    """T-0105 / CAP-4: every comparison with NaN is False, so ``lsl >= usl``
    let a NaN limit through. usl=nan returned Cp nan next to a Cpk computed
    against the lower limit alone, usl=inf returned Cp inf, target=nan Cpm nan.
    """
    limits = {"lsl": 95.0, "usl": 105.0, "target": 100.0, field: bad}
    with pytest.raises(ValueError, match=f"{field} must be a finite number"):
        capability(
            _stable_subgroups(),
            lsl=limits["lsl"],
            usl=limits["usl"],
            target=limits["target"],
        )


def test_zero_spread_is_rejected_whatever_the_value() -> None:
    """T-0096 / API-27: the two tests above use 5.0 and integers, whose means are
    exact. With 3.3 the residue of the float mean used to pass for a sigma of
    5e-16 and came back as Cp ~1e15; analyze_capability crashed with a
    ZeroDivisionError for some sample sizes and returned Pp ~3e14 for others.
    """
    with pytest.raises(ValueError, match="zero variance"):
        capability([[3.3] * 3] * 8, lsl=1.0, usl=5.0)
    every_subgroup_constant = [[3.3 + 0.1 * i] * 3 for i in range(8)]
    with pytest.raises(ValueError, match="within-subgroup sigma is zero"):
        capability(every_subgroup_constant, lsl=1.0, usl=5.0)
    for n in range(8, 61):
        with pytest.raises(ValueError, match="zero variance"):
            analyze_capability([3.3] * n, lsl=1.0, usl=5.0)


def test_too_few_subgroups_is_rejected() -> None:
    with pytest.raises(ValueError, match="at least 2 subgroups"):
        capability([[1.0, 2.0, 3.0]], lsl=0.0, usl=5.0)


def test_non_finite_data_is_rejected() -> None:
    with pytest.raises(ValueError, match="NaN or infinite"):
        capability([1.0, 2.0, float("nan"), 4.0], lsl=0.0, usl=5.0)


def test_oversized_subgroups_reject_the_range_estimator() -> None:
    data = np.random.default_rng(1).normal(100.0, 1.0, size=(5, MAX_SUBGROUP_SIZE + 1))
    with pytest.raises(ValueError, match="poor scale estimator"):
        capability(data, lsl=95.0, usl=105.0, within_method="rbar_d2")
    # ...but the sd-based estimators are fine at that size.
    assert capability(data, lsl=95.0, usl=105.0, within_method="pooled").cpk is not None


def test_few_subgroups_warns_about_confidence() -> None:
    report = capability(_stable_subgroups(k=5, n=5), lsl=95.0, usl=105.0)
    assert any("25 subgroups" in w for w in report.warnings)


def test_report_is_immutable() -> None:
    report = capability(_stable_subgroups(), lsl=95.0, usl=105.0)
    with pytest.raises(AttributeError):
        report.cpk = 99.0  # type: ignore[misc]


def test_three_dimensional_data_is_rejected() -> None:
    with pytest.raises(ValueError, match=r"1-D \(individuals\) or 2-D"):
        capability(np.zeros((2, 3, 4)), lsl=0.0, usl=1.0)


def test_subgroup_estimators_reject_subgroups_of_size_one() -> None:
    """A subgroup of one has no within-subgroup variation to measure."""
    data = np.random.default_rng(1).normal(100.0, 1.0, size=30)
    with pytest.raises(ValueError, match="needs subgroups of size >= 2"):
        capability(data, lsl=95.0, usl=105.0, within_method="pooled")


def test_unknown_within_method_is_rejected() -> None:
    with pytest.raises(ValueError, match="unknown within_method"):
        capability(
            _stable_subgroups(),
            lsl=95.0,
            usl=105.0,
            within_method="rbar",  # type: ignore[arg-type]
        )


def test_moving_range_on_subgrouped_data_warns_that_structure_is_ignored() -> None:
    report = capability(
        _stable_subgroups(), lsl=95.0, usl=105.0, within_method="moving_range"
    )
    assert any("ignores the subgroup structure" in w for w in report.warnings)


def test_constants_reject_a_non_integer_subgroup_size() -> None:
    # The `type: ignore` here is load-bearing: it proves mypy still sees d2's
    # real signature. Decorating d2 with @cache directly would erase it (the
    # wrapper's __call__ takes *args: Hashable), and this ignore would then be
    # flagged as unused -- which is exactly how that regression was caught.
    with pytest.raises(TypeError, match="must be an int"):
        d2(5.0)  # type: ignore[arg-type]

    # bool IS a subclass of int, so no type error here even so. That is why the
    # runtime guard checks isinstance(n, bool) explicitly: mypy cannot catch it.
    with pytest.raises(TypeError, match="must be an int"):
        c4(True)


# The sbar_c4 cross-check below runs capability() over 150 000 points, and
# scipy warns that its Shapiro-Wilk p-value is inaccurate above N = 5000. That
# is true and capstat says the same thing in its own words (assess_normality
# warns above n = 1000); it is not what this test is about.
@pytest.mark.filterwarnings("ignore:scipy.stats.shapiro:UserWarning")
def test_pooled_sigma_names_the_quantity_that_hit_the_ceiling() -> None:
    """The c4 ceiling is on degrees of freedom, and said "subgroup size".

    `_sigma_within` applies the bias correction at the *pooled* degrees of
    freedom, which for a large study runs past what c4 is computed over. The
    error that surfaced came from c4's own guard, so it named a subgroup size
    and a number the caller never passed -- 100003 for a study of subgroups of
    3 (T-0068).
    """
    rng = np.random.default_rng(3)
    # 50 000 subgroups of 3 -> 100 000 pooled degrees of freedom, one past the
    # ceiling. The estimate raises before normality is ever assessed.
    many = rng.normal(10.0, 1.0, size=(50_000, 3))

    with pytest.raises(ValueError) as excinfo:
        capability(many, lsl=7.0, usl=13.0, within_method="pooled")

    message = str(excinfo.value)
    assert "degrees of freedom" in message
    assert "100000" in message
    # The old message was c4's own guard talking about the wrong quantity:
    # "subgroup size must be <= 100000, got 100003" for subgroups of three.
    assert "subgroup size must be" not in message
    assert "100003" not in message
    # It also says what to do instead, and that advice has to work.
    assert "sbar_c4" in message
    assert capability(many, lsl=7.0, usl=13.0, within_method="sbar_c4").cpk is not None


def test_individuals_are_warned_about_a_short_series_too() -> None:
    """Individuals are not exempt from the shortage warning.

    The shortage warning was gated on `n > 1`, so it never fired for
    individuals -- exactly the case with no subgroup structure, where the
    estimates are least well determined. `i_mr_chart` warned about the same
    fifteen points all along (T-0070).
    """
    rng = np.random.default_rng(5)
    short = rng.normal(10.0, 1.0, size=15)

    report = capability(short, lsl=7.0, usl=13.0)
    assert any("only 15 measurements" in w for w in report.warnings)

    # The subgroup wording is unchanged for subgrouped data.
    grouped = capability(rng.normal(10.0, 1.0, size=(15, 4)), lsl=7.0, usl=13.0)
    assert any("only 15 subgroups" in w for w in grouped.warnings)

    # And a long enough series is not nagged.
    long = capability(rng.normal(10.0, 1.0, size=40), lsl=7.0, usl=13.0)
    assert not any("carry wide confidence intervals" in w for w in long.warnings)


@pytest.mark.parametrize("size", [1, 4], ids=["individuals", "subgroups"])
def test_the_short_series_caveat_ends_at_the_number_it_cites(size: int) -> None:
    """T-0112 / CAP-5: it quoted AIAG's 25 and went quiet at 20."""
    rng = np.random.default_rng(8)

    def codes(k: int) -> set[str]:
        data = rng.normal(10.0, 1.0, size=(k, size))
        return {w.code for w in capability(data, lsl=7.0, usl=13.0).warnings}

    assert "capability.short-series" in codes(24)
    assert "capability.short-series" not in codes(25)


def test_a_sample_too_small_to_test_for_normality_says_so() -> None:
    """Silence read as "nothing to report"; nothing had been checked.

    Below the Anderson-Darling floor the assessment is skipped and `normality`
    is None, while every index in the report goes on assuming a normal process.
    Untested is not confirmed, and the report now says which it is (T-0070).
    """
    report = capability([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.5], lsl=0.0, usl=10.0)
    assert report.normality is None
    assert any("normality assessment needs" in w for w in report.warnings)
    assert any("untested, not confirmed" in w for w in report.warnings)

    # With enough observations the assessment happens and the notice goes away.
    rng = np.random.default_rng(6)
    enough = capability(rng.normal(5.0, 1.0, size=40), lsl=0.0, usl=10.0)
    assert enough.normality is not None
    assert not any("normality assessment needs" in w for w in enough.warnings)


# ---------------------------------------------------------------------------
# Defaults and boundaries (T-0111)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("n", [2, 5])
def test_subgroups_are_pooled_unless_told_otherwise(n: int) -> None:
    data = _drifting_subgroups(n=n)
    report = capability(data, lsl=80.0, usl=120.0)
    assert report.within_method == "pooled"
    # From its definition: root mean within variance, unbiased by c4 at the
    # k(n - 1) degrees of freedom it was pooled from.
    df = data.shape[0] * (n - 1)
    pooled = math.sqrt(data.var(axis=1, ddof=1).mean()) / c4(df + 1)
    assert report.sigma_within == pytest.approx(pooled, rel=1e-12)


def test_individuals_use_the_moving_range_unless_told_otherwise() -> None:
    report = capability(NIST_DATA * 5, lsl=8.0, usl=24.0)
    assert report.within_method == "moving_range"


def test_the_moving_range_on_pairs_is_flagged() -> None:
    report = capability(
        _drifting_subgroups(n=2), lsl=80.0, usl=120.0, within_method="moving_range"
    )
    assert "capability.moving-range-on-subgroups" in {w.code for w in report.warnings}


def test_eight_readings_are_enough_to_test_normality() -> None:
    data = _drifting_subgroups(n=1).ravel()
    assert capability(data[:8], lsl=80.0, usl=120.0).normality is not None
    assert capability(data[:7], lsl=80.0, usl=120.0).normality is None


def test_rbar_d2_works_up_to_the_largest_subgroup() -> None:
    data = _drifting_subgroups(n=MAX_SUBGROUP_SIZE)
    report = capability(data, lsl=80.0, usl=120.0, within_method="rbar_d2")
    rbar = np.ptp(data, axis=1).mean()
    assert report.sigma_within == pytest.approx(rbar / 3.931, rel=5e-4)


def test_alpha_reaches_the_normality_verdict() -> None:
    data = np.random.default_rng(3).gamma(9.0, 1.0, size=60)
    strict = capability(data, lsl=0.0, usl=40.0, alpha=1e-6)
    loose = capability(data, lsl=0.0, usl=40.0, alpha=0.999)
    assert strict.normality is not None and loose.normality is not None
    assert strict.normality.normal and not loose.normality.normal
