"""Gage linearity study.

Sources and tolerances: ``references/linearity.yaml``.

Linearity is a t-test on the slope of bias-vs-reference. It is pinned to scipy's
``linregress`` (an independent regression) and to the AIAG worked example, whose
slope and intercept are fixed by the published per-part biases.
"""

from __future__ import annotations

import math

import numpy as np
import pytest
import yaml
from capstat_core import LinearityReport, linearity
from conftest import REFERENCES
from scipy import stats

DOCUMENT = yaml.safe_load((REFERENCES / "linearity.yaml").read_text())
CASES = {case["id"]: case for case in DOCUMENT["cases"]}

# A fixed zero-mean scatter, so each part's mean bias is exactly its target.
_SCATTER = np.array([-0.2, -0.1, -0.05, 0.05, 0.0, 0.0, -0.05, 0.05, 0.1, 0.2])


def _reconstruct(references: list[float], part_biases: list[float]) -> list[np.ndarray]:
    scatter = _SCATTER - _SCATTER.mean()
    return [
        ref + bias + scatter for ref, bias in zip(references, part_biases, strict=True)
    ]


# ---------------------------------------------------------------------------
# AIAG worked example, and scipy
# ---------------------------------------------------------------------------


def test_aiag_slope_intercept_and_percent_linearity() -> None:
    case = CASES["linearity-aiag"]
    inp, exp, tol = case["input"], case["expected"], case["tolerance"]["abs"]
    report = linearity(
        inp["references"],
        _reconstruct(inp["references"], inp["part_biases"]),
        process_variation=inp["process_variation"],
    )
    assert report.slope == pytest.approx(exp["slope"], abs=tol)
    assert report.intercept == pytest.approx(exp["intercept"], abs=tol)
    assert report.percent_linearity == pytest.approx(exp["percent_linearity"], abs=tol)
    assert report.linearity == pytest.approx(exp["linearity"], abs=tol)
    assert report.part_mean_biases == pytest.approx(exp["part_mean_biases"], abs=tol)
    assert report.linearity_significant is exp["linearity_significant"]
    assert report.n == 50
    assert report.n_parts == 5


def test_regression_matches_scipy_linregress() -> None:
    rng = np.random.default_rng(11)
    references = [2.0, 4.0, 6.0, 8.0]
    measurements = [rng.normal(r * 1.02, 0.3, 8) for r in references]
    report = linearity(references, measurements)

    x = np.repeat(references, 8)
    y = np.concatenate([m - r for r, m in zip(references, measurements, strict=True)])
    lr = stats.linregress(x, y)
    assert report.slope == pytest.approx(lr.slope, rel=1e-12)
    assert report.intercept == pytest.approx(lr.intercept, rel=1e-12)
    assert report.r_squared == pytest.approx(lr.rvalue**2, rel=1e-12)
    assert report.slope_std_error == pytest.approx(lr.stderr, rel=1e-9)
    assert report.slope_p_value == pytest.approx(lr.pvalue, rel=1e-9)


def test_intercept_test_and_band_match_independent_least_squares() -> None:
    """MSA-4 (decided 2026-10-07): the intercept's SE, t and p, and the band of
    the fitted mean bias, against scipy's linregress and against the
    covariance matrix s^2 (X'X)^-1 computed here by linear algebra -- two
    implementations that share nothing with the module's closed forms."""
    rng = np.random.default_rng(23)
    references = [2.0, 4.0, 6.0, 8.0, 10.0]
    measurements = [rng.normal(r + 0.15, 0.2, 6) for r in references]
    report = linearity(references, measurements, alpha=0.05)

    x = np.repeat(references, 6)
    y = np.concatenate([m - r for r, m in zip(references, measurements, strict=True)])
    lr = stats.linregress(x, y)
    df = x.size - 2
    assert report.intercept_std_error == pytest.approx(lr.intercept_stderr, rel=1e-9)
    t = lr.intercept / lr.intercept_stderr
    assert report.intercept_t_statistic == pytest.approx(t, rel=1e-9)
    assert report.intercept_p_value == pytest.approx(
        2.0 * stats.t.sf(abs(t), df), rel=1e-9
    )

    design = np.column_stack([x, np.ones_like(x)])
    coef, ss_res, *_ = np.linalg.lstsq(design, y, rcond=None)
    s2 = float(ss_res[0]) / df
    cov = s2 * np.linalg.inv(design.T @ design)
    t_crit = stats.t.ppf(0.975, df)
    for i, ref in enumerate(references):
        x0 = np.array([ref, 1.0])
        fitted = float(x0 @ coef)
        half = t_crit * math.sqrt(float(x0 @ cov @ x0))
        assert report.band_lower[i] == pytest.approx(fitted - half, rel=1e-9)
        assert report.band_upper[i] == pytest.approx(fitted + half, rel=1e-9)


def test_a_constant_offset_is_named_but_does_not_fail_linearity() -> None:
    """A gage reading 0.5 high everywhere is linear and biased. The verdict
    stays on the slope; the offset is a caveat that names where the band
    excludes zero."""
    refs = [2.0, 4.0, 6.0, 8.0]
    report = linearity(refs, _reconstruct(refs, [0.5, 0.5, 0.5, 0.5]))
    assert report.linearity_significant is False
    assert report.intercept == pytest.approx(0.5)
    assert report.intercept_p_value < 0.05
    [note] = [w for w in report.warnings if w.code == "linearity.significant-intercept"]
    assert "reference(s) 2, 4, 6, 8" in note
    assert all(lo > 0.0 for lo in report.band_lower)


def test_no_offset_no_intercept_caveat() -> None:
    refs = [2.0, 4.0, 6.0, 8.0]
    report = linearity(refs, _reconstruct(refs, [0.0, 0.0, 0.0, 0.0]))
    assert report.intercept == 0.0
    assert not any(w.code == "linearity.significant-intercept" for w in report.warnings)
    assert all(
        lo <= 0.0 <= hi
        for lo, hi in zip(report.band_lower, report.band_upper, strict=True)
    )


def test_percent_linearity_is_abs_slope_times_100() -> None:
    report = linearity([1.0, 2.0, 3.0], _reconstruct([1.0, 2.0, 3.0], [0.0, 0.1, 0.2]))
    assert report.percent_linearity == pytest.approx(abs(report.slope) * 100.0)


# ---------------------------------------------------------------------------
# Flat bias, degenerate fit, absolute linearity
# ---------------------------------------------------------------------------


def test_constant_bias_is_linear() -> None:
    # The same offset at every reference -> a flat line -> no linearity problem.
    refs = [2.0, 4.0, 6.0, 8.0]
    report = linearity(refs, _reconstruct(refs, [0.5, 0.5, 0.5, 0.5])[: len(refs)])
    assert abs(report.slope) < 1e-9
    assert report.linearity_significant is False


def test_absolute_linearity_requires_process_variation() -> None:
    report = linearity([1.0, 2.0, 3.0], _reconstruct([1.0, 2.0, 3.0], [0.0, 0.1, 0.2]))
    assert report.linearity is None
    assert report.percent_linearity is not None  # the percentage never needs it


def test_perfect_line_is_a_degenerate_slope_test() -> None:
    # Bias exactly equals the reference (readings 0, 2, 4 at references 0, 1, 2):
    # the points lie exactly on a line, so the residuals are exactly zero and the
    # slope test degenerates, but the slope itself is reported.
    report = linearity([0.0, 1.0, 2.0], [[0.0], [2.0], [4.0]])
    assert report.slope == pytest.approx(1.0, abs=1e-12)
    assert report.slope_std_error == 0.0
    assert any("no residual scatter" in w for w in report.warnings)


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------


def test_perfectly_on_target_leaves_r_squared_undefined() -> None:
    # Every reading equals its reference -> no bias anywhere -> the bias never
    # varies, so r^2 (variation explained) is undefined and the slope is zero.
    report = linearity([0.0, 1.0, 2.0], [[0.0], [1.0], [2.0]])
    assert report.slope == pytest.approx(0.0, abs=1e-12)
    assert np.isnan(report.r_squared)
    assert report.linearity_significant is False


def test_a_flat_offset_read_by_a_coarse_gage_is_linear() -> None:
    """T-0096: a gage that reads every master 0.1 high, the same every time.

    The biases 2.1 - 2.0, 4.1 - 4.0, ... differ in the last bits of their
    doubles, so the slope was -4e-17 with a standard error of 1e-17 and the
    study was declared "not linear" (p = 0.003). Judged against the scale of
    the readings it is a flat, zero-scatter line.
    """
    refs = [2.0, 4.0, 6.0, 8.0, 10.0]
    report = linearity(refs, [[r + 0.1] * 3 for r in refs])
    assert report.slope == 0.0
    assert report.slope_std_error == 0.0
    assert report.linearity_significant is False
    assert "linearity.exact-fit" in [w.code for w in report.warnings]
    # The bias never varies, so the share of its variation the line explains
    # is 0/0, as for a gage that reads every master exactly.
    assert np.isnan(report.r_squared)


def test_one_part_is_rejected() -> None:
    with pytest.raises(ValueError, match="at least 2 reference parts"):
        linearity([5.0], [[5.0, 5.1]])


def test_length_mismatch_is_rejected() -> None:
    with pytest.raises(ValueError, match="same length"):
        linearity([1.0, 2.0], [[1.0, 1.1]])


def test_all_equal_references_are_rejected() -> None:
    with pytest.raises(ValueError, match="all equal"):
        linearity([5.0, 5.0], [[5.0, 5.1], [5.2, 4.9]])


def test_too_few_total_readings_is_rejected() -> None:
    with pytest.raises(ValueError, match="at least 3 readings"):
        linearity([1.0, 2.0], [[1.0], [2.0]])


def test_non_finite_measurement_is_rejected() -> None:
    with pytest.raises(ValueError, match="NaN or infinite"):
        linearity([1.0, 2.0], [[1.0, 1.1], [2.0, float("inf")]])


def test_non_finite_reference_is_rejected() -> None:
    with pytest.raises(ValueError, match="references contain NaN"):
        linearity([1.0, float("nan")], [[1.0, 1.1], [2.0, 2.1]])


@pytest.mark.parametrize(
    ("bad", "message"),
    [
        (0.0, "strictly positive"),
        (-6.0, "strictly positive"),
        (float("nan"), "a finite number"),
        (float("inf"), "a finite number"),
    ],
)
def test_process_variation_must_be_positive_and_finite(
    bad: float, message: str
) -> None:
    """T-0105 / MSA-8: nothing was checked; -6 gave a negative absolute
    linearity (-0.16) and NaN a NaN one."""
    refs = [2.0, 4.0, 6.0]
    with pytest.raises(ValueError, match=f"process_variation must be {message}"):
        linearity(refs, _reconstruct(refs, [0.0, 0.1, 0.2]), process_variation=bad)


def test_bad_alpha_is_rejected() -> None:
    with pytest.raises(ValueError, match="alpha must be in"):
        linearity([1.0, 2.0], [[1.0, 1.1], [2.0, 2.1]], alpha=0.0)


def test_report_is_immutable() -> None:
    report = linearity([1.0, 2.0, 3.0], _reconstruct([1.0, 2.0, 3.0], [0.0, 0.1, 0.2]))
    with pytest.raises(AttributeError):
        report.slope = 0.0  # type: ignore[misc]
    assert isinstance(report, LinearityReport)
