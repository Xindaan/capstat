"""Linearity: does the bias stay the same across the operating range?

Bias answers "is the gage right *here*?" for a single reference. Linearity asks
whether it is right *everywhere*: measure several masters spanning the range,
find the bias at each, and see whether that bias drifts as the value grows.

The bias of every individual reading is regressed on the reference value::

    bias_ij = a * reference_i + b + error

A non-zero slope ``a`` means the bias changes with the measured value -- the gage
stretches or compresses the scale. AIAG summarises this as::

    %linearity = |a| * 100

and, given a process variation, an absolute ``linearity = |a| * process_variation``.
The slope's significance is a t-test with ``N - 2`` degrees of freedom. The
verdict rests on the slope. The intercept gets the same test, and the fitted
line gets a confidence band at each reference: a constant offset shows up there
and nowhere in the slope, so it is reported as a caveat, not as non-linearity.

The regression is fit from the individual readings, not the per-part averages,
so the residual scatter (repeatability) sizes the standard errors correctly. On
a balanced study the slope and intercept are identical either way; the
degrees of freedom are not.

References
----------
AIAG. *Measurement Systems Analysis (MSA)*, 4th ed., 2010, ch. III sec. B
    (Linearity).
NIST/SEMATECH e-Handbook of Statistical Methods, section 4.5 (linear regression
    and the t-test on the slope).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt
from scipy import stats

from capstat_core._validation import (
    as_sample,
    check_scalar,
    is_zero_deviation,
    is_zero_spread,
)
from capstat_core.caveats import Caveat

__all__ = [
    "LinearityReport",
    "linearity",
]


@dataclass(frozen=True, slots=True)
class LinearityReport:
    """A linearity study: the bias-vs-reference line and what it means.

    A significant non-zero ``slope`` is the finding of interest -- it says the
    bias is not constant across the range. ``percent_linearity`` is AIAG's
    headline figure; ``linearity`` is its absolute form, present only when a
    ``process_variation`` was supplied.
    """

    n: int
    n_parts: int
    slope: float
    intercept: float
    r_squared: float
    slope_std_error: float
    slope_t_statistic: float
    slope_p_value: float
    intercept_std_error: float
    intercept_t_statistic: float
    intercept_p_value: float
    alpha: float
    percent_linearity: float
    process_variation: float | None
    linearity: float | None
    references: tuple[float, ...]
    part_mean_biases: tuple[float, ...]
    #: The (1 - alpha) confidence band of the fitted mean bias, one bound per
    #: entry of ``references``. A band that excludes zero at some reference is
    #: a bias there, whatever the slope says.
    band_lower: tuple[float, ...]
    band_upper: tuple[float, ...]
    warnings: tuple[Caveat, ...]

    @property
    def linearity_significant(self) -> bool:
        """True when the slope differs significantly from zero."""
        return self.slope_p_value < self.alpha


def linearity(
    references: Sequence[float],
    measurements: Sequence[npt.ArrayLike],
    *,
    process_variation: float | None = None,
    alpha: float = 0.05,
) -> LinearityReport:
    """Gage linearity study.

    Parameters
    ----------
    references
        The known value of each master part; at least two, and not all equal.
    measurements
        Repeated readings of each master, aligned with ``references``.
    process_variation
        The study's process variation (e.g. ``6 * sigma`` from a capability or
        Gage R&R study). Only the absolute ``linearity`` needs it; the
        percentage does not.
    alpha
        Significance level for the slope's t-test.

    Raises
    ------
    ValueError
        If fewer than two parts are given, the two sequences differ in length,
        the references are all equal, there are fewer than three readings in
        total, any data is non-finite, ``alpha`` is not in ``(0, 1)``, or
        ``process_variation`` is given and is not a finite positive number.
    """
    check_scalar("alpha", alpha, above=0.0, below=1.0)
    if process_variation is not None:
        # Unchecked before: -6 gave a negative absolute linearity (MSA-8).
        check_scalar("process_variation", process_variation, above=0.0)
    if len(references) != len(measurements):
        raise ValueError(
            f"references ({len(references)}) and measurements "
            f"({len(measurements)}) must have the same length"
        )
    if len(references) < 2:
        raise ValueError(f"need at least 2 reference parts, got {len(references)}")

    refs = np.asarray(references, dtype=np.float64)
    if not np.all(np.isfinite(refs)):
        raise ValueError("references contain NaN or infinite values")
    if np.ptp(refs) == 0.0:
        raise ValueError("references are all equal; a slope is undefined")

    xs: list[float] = []
    ys: list[float] = []
    readings: list[npt.NDArray[np.float64]] = [refs]
    part_mean_biases: list[float] = []
    for reference, raw in zip(refs, measurements, strict=True):
        sample = as_sample(raw, minimum=1)
        readings.append(sample)
        biases = sample - reference
        xs.extend([float(reference)] * sample.size)
        ys.extend(float(b) for b in biases)
        part_mean_biases.append(float(biases.mean()))

    n = len(xs)
    if n < 3:
        raise ValueError(f"need at least 3 readings in total for a fit, got {n}")

    x = np.asarray(xs)
    y = np.asarray(ys)
    x_mean = float(x.mean())
    y_mean = float(y.mean())
    s_xx = float(((x - x_mean) ** 2).sum())
    s_xy = float(((x - x_mean) * (y - y_mean)).sum())
    slope = s_xy / s_xx

    # Zero is decided against the scale of the readings and references, not by
    # float equality (T-0096). A bias is a difference of two such numbers, so it
    # carries their rounding: a gage reading 2.1, 4.1, ... 10.1 for masters
    # 2, 4, ... 10 has biases that differ in their last bits, and the residue
    # alone produced a slope of -4e-17 with p = 0.003. Each sum of squares runs
    # over the n readings, so SS / n is a per-reading mean square.
    scale = np.concatenate(readings)
    if is_zero_deviation(slope * math.sqrt(s_xx / n), scale):
        slope = 0.0
    intercept = y_mean - slope * x_mean
    # The same rounding residue as the slope's (T-0096), measured against the
    # same scale: an intercept of 1e-16 on readings of order 10 is zero.
    if is_zero_deviation(intercept, scale):
        intercept = 0.0

    residuals = y - (slope * x + intercept)
    ss_res = float((residuals**2).sum())
    ss_tot = float(((y - y_mean) ** 2).sum())
    if is_zero_spread(ss_res / n, scale):
        ss_res = 0.0
    if is_zero_spread(ss_tot / n, scale):
        ss_tot = 0.0
    df = n - 2

    warnings: list[Caveat] = []

    # r^2 is the fraction of bias variation the line explains; undefined when the
    # bias never varies (a perfectly flat, zero-scatter study).
    r_squared = 1.0 - ss_res / ss_tot if ss_tot > 0.0 else math.nan

    # df >= 1 always: n >= 3 is enforced above.
    residual_std_error = math.sqrt(ss_res / df)
    slope_std_error = residual_std_error / math.sqrt(s_xx)
    if slope_std_error > 0.0:
        slope_t = slope / slope_std_error
        slope_p = float(2.0 * stats.t.sf(abs(slope_t), df))
    else:
        # A perfect fit (no residual scatter): the slope is exact.
        slope_t = math.copysign(math.inf, slope) if slope != 0.0 else math.nan
        slope_p = 0.0 if slope != 0.0 else math.nan
        warnings.append(
            Caveat(
                "linearity.exact-fit",
                "the readings fall exactly on a line (no residual scatter); the "
                "slope test is degenerate",
            )
        )

    # The intercept's test and the band use the textbook OLS variances
    # (NIST/SEMATECH 4.5): Var(b) = s^2 (1/n + xbar^2 / Sxx), and for the fitted
    # mean at x0, s^2 (1/n + (x0 - xbar)^2 / Sxx).
    intercept_std_error = residual_std_error * math.sqrt(1.0 / n + x_mean**2 / s_xx)
    if intercept_std_error > 0.0:
        intercept_t = intercept / intercept_std_error
        intercept_p = float(2.0 * stats.t.sf(abs(intercept_t), df))
    else:
        intercept_t = (
            math.copysign(math.inf, intercept) if intercept != 0.0 else math.nan
        )
        intercept_p = 0.0 if intercept != 0.0 else math.nan
    t_crit = float(stats.t.ppf(1.0 - alpha / 2.0, df))
    band_lower: list[float] = []
    band_upper: list[float] = []
    for reference in refs:
        fitted = slope * float(reference) + intercept
        half = (
            t_crit
            * residual_std_error
            * math.sqrt(1.0 / n + (float(reference) - x_mean) ** 2 / s_xx)
        )
        band_lower.append(fitted - half)
        band_upper.append(fitted + half)

    percent_linearity = abs(slope) * 100.0
    absolute_linearity = (
        abs(slope) * process_variation if process_variation is not None else None
    )

    if slope_p < alpha:
        warnings.append(
            Caveat(
                "linearity.significant-slope",
                f"bias changes across the range (slope {slope:.4g}, "
                f"p = {slope_p:.3g}); the measurement system is not linear",
            )
        )
    if intercept_p < alpha:
        # The verdict stays on the slope (decided 2026-10-07): an offset is a
        # bias, not non-linearity -- but it must not pass unsaid.
        outside = [
            float(r)
            for r, lo, hi in zip(refs, band_lower, band_upper, strict=True)
            if not lo <= 0.0 <= hi
        ]
        where = (
            f"; zero bias lies outside the {1 - alpha:.0%} band at reference(s) "
            + ", ".join(f"{r:g}" for r in outside)
            if outside
            else ""
        )
        warnings.append(
            Caveat(
                "linearity.significant-intercept",
                f"the fitted bias line is offset from zero (intercept "
                f"{intercept:.4g}, p = {intercept_p:.3g}){where}. The linearity "
                "verdict judges the slope only; treat the offset as a bias and "
                "check it with a bias study at the references concerned.",
            )
        )

    return LinearityReport(
        n=n,
        n_parts=len(references),
        slope=slope,
        intercept=intercept,
        r_squared=r_squared,
        slope_std_error=slope_std_error,
        slope_t_statistic=slope_t,
        slope_p_value=slope_p,
        intercept_std_error=intercept_std_error,
        intercept_t_statistic=intercept_t,
        intercept_p_value=intercept_p,
        alpha=alpha,
        percent_linearity=percent_linearity,
        process_variation=process_variation,
        linearity=absolute_linearity,
        references=tuple(float(r) for r in refs),
        part_mean_biases=tuple(part_mean_biases),
        band_lower=tuple(band_lower),
        band_upper=tuple(band_upper),
        warnings=tuple(warnings),
    )
