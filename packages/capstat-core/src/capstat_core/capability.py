"""Process capability and performance indices.

The single most common way capability software misleads people is by blurring
two different standard deviations:

* **sigma_within** (short-term) is estimated from variation *inside* subgroups.
  It answers: how good could this process be if it held its current settings?
  It drives **Cp, Cpk** -- the *potential*.
* **sigma_overall** (long-term) is the ordinary standard deviation of every
  observation. It absorbs drift, tool wear, shift changes -- everything that
  moves the process between subgroups. It drives **Pp, Ppk, Cpm** -- the
  *actual* performance the customer receives. Cpm measures how far the output
  the customer gets lies from the target, so it takes the overall sigma, as
  the NIST estimator does (decided 2026-10-07, T-0103).

For a perfectly stable process the two coincide. For a real one, ``Cpk > Ppk``,
and the gap *is* the instability. A tool that reports only Cpk on a drifting
process is quoting a number the customer will never experience. capstat always
reports both, and warns when they diverge.

Cp/Cpk therefore require subgroup structure. Handed a flat list of numbers with
no subgroups, capstat estimates the short-term sigma from the moving range
(the I-MR convention) and says so, rather than quietly substituting the overall
sigma and still calling the result Cpk.

Formulas (NIST/SEMATECH e-Handbook 6.1.6)::

    Cp  = (USL - LSL) / (6 * sigma)
    Cpu = (USL - mu)  / (3 * sigma)
    Cpl = (mu - LSL)  / (3 * sigma)
    Cpk = min(Cpu, Cpl)
    Cpm = min(USL - T, T - LSL) / (3 * tau),  tau = sqrt(sigma^2 + (mu - T)^2)

Pp, Ppu, Ppl, Ppk are the same expressions evaluated with sigma_overall, and
Cpm is always evaluated with sigma_overall. For a target at the midpoint of the
specification the Cpm expression is NIST's (USL - LSL) / (6 * tau); for any
other target it judges the process against the nearer limit (the asymmetric
form usually attributed to Chan, Cheng & Spiring as Cpm*; the attribution is
recalled, the formula is the one decided in T-0103). A target outside
[LSL, USL] is refused: no index can describe it.

References
----------
NIST/SEMATECH e-Handbook of Statistical Methods, section 6.1.6.
Montgomery, D. C. *Introduction to Statistical Quality Control*, ch. 8.
Chan, L. K., Cheng, S. W., & Spiring, F. A. (1988). A new measure of process
    capability: Cpm. *Journal of Quality Technology*, 20(3), 162-175.
AIAG. *Statistical Process Control (SPC)*, 2nd ed.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

import numpy as np
import numpy.typing as npt

from capstat_core._validation import check_scalar, is_zero_deviation
from capstat_core.caveats import Caveat
from capstat_core.constants import MAX_SUBGROUP_SIZE, c4, d2
from capstat_core.descriptive import std_dev
from capstat_core.normality import (
    AD_MIN_SAMPLE_SIZE,
    NormalityAssessment,
    assess_normality,
)

__all__ = [
    "STABILITY_RATIO",
    "CapabilityReport",
    "WithinMethod",
    "capability",
]

#: sigma_overall / sigma_within above which the process is called unstable and
#: the potential indices (Cp, Cpk) are flagged as not describing what the
#: customer actually receives.
STABILITY_RATIO = 1.25

#: Below this many subgroups (or individual readings) the report says the study
#: is short. It is the number the caveat itself cites: AIAG asks for at least 25
#: subgroups. It was 20 until T-0112, so 20 to 24 subgroups passed in silence
#: under a recommendation they did not meet.
SHORT_SERIES_BELOW = 25

WithinMethod = Literal["pooled", "rbar_d2", "sbar_c4", "moving_range"]


@dataclass(frozen=True, slots=True)
class CapabilityReport:
    """Capability (potential, short-term) and performance (actual, long-term).

    Indices are ``None`` when they are not defined for the specification given:
    ``cp``/``pp``/``cpm`` need *both* limits, ``cpm`` additionally needs a
    target, and the one-sided indices need their own limit.

    Read ``cpk`` and ``ppk`` together. ``cpk`` alone is the number a supplier
    would like to quote; ``ppk`` is the one the customer lives with.
    """

    n: int
    subgroup_size: int
    subgroups: int
    mean: float
    sigma_within: float
    sigma_overall: float
    within_method: WithinMethod
    lsl: float | None
    usl: float | None
    target: float | None

    # Potential (short-term, sigma_within)
    cp: float | None
    cpl: float | None
    cpu: float | None
    cpk: float | None
    cpm: float | None

    # Actual (long-term, sigma_overall)
    pp: float | None
    ppl: float | None
    ppu: float | None
    ppk: float | None

    normality: NormalityAssessment | None
    warnings: tuple[Caveat, ...]

    @property
    def stability_ratio(self) -> float:
        """``sigma_overall / sigma_within``. 1.0 for a perfectly stable process."""
        return self.sigma_overall / self.sigma_within


def _as_subgroups(x: npt.ArrayLike) -> npt.NDArray[np.float64]:
    """Coerce input to a 2-D (subgroups x size) array; 1-D becomes k x 1."""
    arr = np.asarray(x, dtype=np.float64)
    if arr.ndim == 1:
        arr = arr.reshape(-1, 1)
    if arr.ndim != 2:
        raise ValueError(
            f"expected 1-D (individuals) or 2-D (subgroups x size) data, "
            f"got {arr.ndim} dimensions"
        )
    if not np.all(np.isfinite(arr)):
        raise ValueError("data contains NaN or infinite values")
    if arr.shape[0] < 2:
        raise ValueError(f"need at least 2 subgroups, got {arr.shape[0]}")
    return arr


def _sigma_within(groups: npt.NDArray[np.float64], method: WithinMethod) -> float:
    """Estimate the within-subgroup standard deviation."""
    k, n = groups.shape

    if method == "moving_range":
        # Individuals data: the "subgroup" is a consecutive pair.
        flat = groups.ravel()
        moving_ranges = np.abs(np.diff(flat))
        return float(moving_ranges.mean()) / d2(2)

    if n < 2:
        raise ValueError(
            f"within method {method!r} needs subgroups of size >= 2; got size 1. "
            f"For individual measurements use within_method='moving_range'."
        )

    if method == "rbar_d2":
        ranges = groups.max(axis=1) - groups.min(axis=1)
        return float(ranges.mean()) / d2(n)

    if method == "sbar_c4":
        sds = groups.std(axis=1, ddof=1)
        return float(sds.mean()) / c4(n)

    if method == "pooled":
        # Pooled variance is unbiased for sigma^2, but its square root is
        # biased low for sigma. c4 at the pooled degrees of freedom removes
        # that bias -- the same convention Minitab uses.
        degrees = k * (n - 1)
        pooled_variance = float(np.sum((n - 1) * groups.var(axis=1, ddof=1)) / degrees)
        try:
            correction = c4(degrees + 1)
        except ValueError as exc:
            # c4 is applied at the *pooled degrees of freedom*, not at a
            # subgroup size, so its own ceiling message named the wrong
            # quantity and a number the caller never supplied (T-0068).
            raise ValueError(
                f"the pooled estimate has {degrees} degrees of freedom, beyond "
                f"the range the c4 bias correction is computed over. Use "
                f"within_method='sbar_c4' or 'rbar_d2', which apply their "
                f"correction at the subgroup size instead"
            ) from exc
        return math.sqrt(pooled_variance) / correction

    raise ValueError(f"unknown within_method {method!r}")


def _indices(
    mean: float,
    sigma: float,
    lsl: float | None,
    usl: float | None,
) -> tuple[float | None, float | None, float | None, float | None]:
    """Return ``(two_sided, lower, upper, k)`` for one sigma. Shared by both
    the within (Cp...) and overall (Pp...) families -- they differ only in the
    sigma passed in, so they must not differ in code."""
    two_sided = (
        (usl - lsl) / (6.0 * sigma) if lsl is not None and usl is not None else None
    )
    lower = (mean - lsl) / (3.0 * sigma) if lsl is not None else None
    upper = (usl - mean) / (3.0 * sigma) if usl is not None else None

    candidates = [v for v in (lower, upper) if v is not None]
    k_index = min(candidates) if candidates else None

    return two_sided, lower, upper, k_index


def check_specification(
    lsl: float | None, usl: float | None, target: float | None = None
) -> None:
    """The specification checks every capability path makes, in one place.

    Finite first: ``lsl >= usl`` is False for NaN, and an infinite limit is not
    a one-sided specification (omit the limit for that). The non-normal paths
    import this rather than keep a copy, so a rule added here (the target
    range, T-0103) cannot miss one of them.
    """
    if lsl is None and usl is None:
        raise ValueError("at least one specification limit (lsl or usl) is required")
    # Finite first: ``lsl >= usl`` is False for NaN, and an infinite limit is
    # not a one-sided specification (omit the limit for that).
    for name, value in (("lsl", lsl), ("usl", usl), ("target", target)):
        if value is not None:
            check_scalar(name, value)
    if lsl is not None and usl is not None and lsl >= usl:
        raise ValueError(f"lsl ({lsl}) must be strictly below usl ({usl})")
    if target is not None and (
        (lsl is not None and target < lsl) or (usl is not None and target > usl)
    ):
        # Accepted silently before (CAP-3): the symmetric formula then reported
        # a confident Cpm for a target no conforming part can hit.
        raise ValueError(
            f"target ({target}) lies outside the specification "
            f"[{lsl}, {usl}]; a target must be a value the specification allows"
        )


def capability(
    data: npt.ArrayLike,
    *,
    lsl: float | None = None,
    usl: float | None = None,
    target: float | None = None,
    within_method: WithinMethod | None = None,
    alpha: float = 0.05,
) -> CapabilityReport:
    """Compute capability (Cp, Cpk) and performance (Pp, Ppk, Cpm) indices.

    Parameters
    ----------
    data:
        Either a 2-D array of subgroups (``k`` rows of size ``n``), or a 1-D
        sequence of individual measurements. Subgroups are strongly preferred:
        they are what make a short-term sigma meaningful.
    lsl, usl:
        Specification limits. At least one is required. With only one limit the
        two-sided indices (Cp, Pp, Cpm) are ``None`` rather than invented.
    target:
        The target value for Cpm. If omitted, ``cpm`` is ``None``: capstat does
        not silently assume the target is the midpoint of the specification,
        because for an asymmetric tolerance that assumption is wrong and the
        resulting Cpm is meaningless. It must lie within the given limits.
    within_method:
        How to estimate the short-term sigma. Defaults to ``"pooled"`` for
        subgroups and ``"moving_range"`` for individuals.
    alpha:
        Significance level for the normality assessment attached to the report.

    Raises
    ------
    ValueError
        If neither limit is given, if a limit or the target is not a finite
        number, if ``lsl >= usl``, if the target lies outside the limits, if
        the data have fewer than two subgroups, or if the estimated sigma is
        zero.

    Notes
    -----
    Every index here assumes the data are normally distributed -- the indices
    extrapolate into the tails, which is exactly where a wrong distribution
    hurts most. The report therefore carries a
    :class:`~capstat_core.normality.NormalityAssessment` and warns when the
    normal model is rejected. Take that warning seriously; a Cpk computed on
    visibly non-normal data is not a conservative estimate, it is a wrong one.
    """
    check_specification(lsl, usl, target)

    groups = _as_subgroups(data)
    k, n = groups.shape
    flat = groups.ravel()

    if within_method is None:
        within_method = "moving_range" if n == 1 else "pooled"

    if n > MAX_SUBGROUP_SIZE and within_method == "rbar_d2":
        raise ValueError(
            f"subgroup size {n} exceeds {MAX_SUBGROUP_SIZE}; the range is a poor "
            f"scale estimator that large. Use within_method='pooled' or 'sbar_c4'."
        )

    # std_dev returns an exact 0.0 for a sample with zero spread at the data's
    # resolution; sigma_within comes from numpy row statistics and carries the
    # float residue of identical readings, so it is judged by the same rule.
    sigma_overall = std_dev(flat)
    if sigma_overall == 0.0:
        raise ValueError("data have zero variance; capability is undefined")

    sigma_within = _sigma_within(groups, within_method)
    if is_zero_deviation(sigma_within, flat):
        raise ValueError(
            "the estimated within-subgroup sigma is zero (every subgroup is "
            "constant); capability is undefined"
        )

    mean = float(flat.mean())

    cp, cpl, cpu, cpk = _indices(mean, sigma_within, lsl, usl)
    pp, ppl, ppu, ppk = _indices(mean, sigma_overall, lsl, usl)

    cpm: float | None = None
    if lsl is not None and usl is not None and target is not None:
        tau = math.sqrt(sigma_overall**2 + (mean - target) ** 2)
        cpm = min(usl - target, target - lsl) / (3.0 * tau)

    normality: NormalityAssessment | None = None
    if flat.size >= AD_MIN_SAMPLE_SIZE:
        normality = assess_normality(flat, alpha=alpha)

    warnings = _warnings(
        n=n,
        subgroups=k,
        within_method=within_method,
        sigma_within=sigma_within,
        sigma_overall=sigma_overall,
        lsl=lsl,
        usl=usl,
        target=target,
        normality=normality,
    )

    return CapabilityReport(
        n=int(flat.size),
        subgroup_size=n,
        subgroups=k,
        mean=mean,
        sigma_within=sigma_within,
        sigma_overall=sigma_overall,
        within_method=within_method,
        lsl=lsl,
        usl=usl,
        target=target,
        cp=cp,
        cpl=cpl,
        cpu=cpu,
        cpk=cpk,
        cpm=cpm,
        pp=pp,
        ppl=ppl,
        ppu=ppu,
        ppk=ppk,
        normality=normality,
        warnings=warnings,
    )


def _warnings(
    *,
    n: int,
    subgroups: int,
    within_method: WithinMethod,
    sigma_within: float,
    sigma_overall: float,
    lsl: float | None,
    usl: float | None,
    target: float | None,
    normality: NormalityAssessment | None,
) -> tuple[Caveat, ...]:
    messages: list[Caveat] = []

    if normality is not None and not normality.normal:
        messages.append(
            Caveat(
                "capability.non-normal",
                "the normal model was rejected, and every index in this report "
                "assumes normality. These numbers are not conservative, they are "
                "wrong. Use the non-normal path (Box-Cox or the ISO 22514 "
                "percentile method) instead.",
            )
        )

    ratio = sigma_overall / sigma_within
    if ratio > STABILITY_RATIO:
        messages.append(
            Caveat(
                "capability.unstable-process",
                f"sigma_overall is {ratio:.2f}x sigma_within, so the process is not "
                f"stable: it drifts between subgroups. Cp/Cpk describe a potential "
                f"the process is not currently delivering -- quote Pp/Ppk to the "
                f"customer, and put the process in control before trusting Cpk.",
            )
        )

    if n == 1:
        messages.append(
            Caveat(
                "capability.no-subgroups",
                "no subgroups were supplied, so the short-term sigma comes from the "
                "moving range of consecutive observations. This assumes the data are "
                "in time order; if they are not, sigma_within is meaningless.",
            )
        )

    if within_method == "moving_range" and n > 1:
        messages.append(
            Caveat(
                "capability.moving-range-on-subgroups",
                "within_method='moving_range' was applied to subgrouped data, which "
                "ignores the subgroup structure.",
            )
        )

    if lsl is None or usl is None:
        messages.append(
            Caveat(
                "capability.one-sided-specification",
                "only one specification limit was given, so Cp, Pp and Cpm are "
                "undefined (they measure spread against a two-sided tolerance). "
                "Cpk/Ppk are reported against the single limit.",
            )
        )
    elif target is None:
        messages.append(
            Caveat(
                "capability.no-target",
                "no target was given, so Cpm was not computed. capstat does not "
                "assume the target is the midpoint of the specification.",
            )
        )

    if subgroups < SHORT_SERIES_BELOW:
        # Individuals were excluded from this warning, which is backwards: with
        # no subgroup structure the estimates are the *least* well determined
        # (T-0070). The control charts go quiet at 20 already: they quote
        # Montgomery's 20-25 for trial limits, which is a different question.
        measured = f"{subgroups} subgroups" if n > 1 else f"{subgroups} measurements"
        messages.append(
            Caveat(
                "capability.short-series",
                f"only {measured}: the sigma estimates, and hence every index, "
                f"carry wide confidence intervals. AIAG recommends at least "
                f"{SHORT_SERIES_BELOW} subgroups for a capability study, and an "
                f"individuals study wants as many points.",
            )
        )

    if normality is None:
        # Silence here read as "nothing to report", when what happened is that
        # nothing was checked: below the Anderson-Darling floor the assessment
        # is skipped entirely, while every index in the report goes on assuming
        # a normal process (T-0070).
        messages.append(
            Caveat(
                "capability.normality-untested",
                f"n={n * subgroups} is below the {AD_MIN_SAMPLE_SIZE} observations "
                f"the normality assessment needs, so none was made. Every index "
                f"here still assumes a normal process -- that assumption is "
                f"untested, not confirmed.",
            )
        )

    return tuple(messages)
