"""Numerics and decision points shared by lag-1 callers (T-0133).

The NIST StRD definition is in descriptive.lag1_autocorrelation. Working
from the same decision points as the callers lets us resolve close calls
without changing either comparison or adding a tolerance to a verdict.
"""

from __future__ import annotations

import math

import numpy as np
import numpy.typing as npt

from capstat_core._validation import ZERO_SPREAD_RELATIVE

# The normality assessment warns above this absolute lag-1 coefficient.
MATERIAL_AUTOCORRELATION = 0.2


def autocorrelation_band(n: int) -> float:
    """95 % white-noise half-width, NIST/SEMATECH e-Handbook 1.3.3.1."""
    return 1.959963984540054 / math.sqrt(n)


def _exact_lag1(values: npt.NDArray[np.float64]) -> float:
    """Resolve a close call using integer products of the input floats.

    All binary64 denominators are powers of two, so the largest is a common
    denominator. Centre in units of 1 / (unit * n). Both factors cancel in
    the quotient, which rounds only once at the final division. The callers
    compare that returned float strictly against their existing thresholds.
    """
    unit = max(float(x).as_integer_ratio()[1] for x in values)

    def lift(x: float) -> int:
        p, q = x.as_integer_ratio()
        return p * (unit // q)

    n = len(values)
    total = sum(lift(float(x)) for x in values)
    largest = numerator = denominator = previous = 0
    for x in values:
        raw = lift(float(x))
        largest = max(largest, abs(raw))
        centered = n * raw - total
        numerator += previous * centered
        denominator += centered * centered
        previous = centered

    # RMS <= ZERO_SPREAD_RELATIVE * max(abs(values)). The extra n**2
    # accounts for the factor n in each centered deviation.
    p, q = ZERO_SPREAD_RELATIVE.as_integer_ratio()
    if denominator * q**2 <= n**3 * (p * largest) ** 2:
        return math.nan
    return numerator / denominator


def _exact_sums(
    values: npt.NDArray[np.float64], exponent: int, scratch: npt.NDArray[np.float64]
) -> bool:
    """Prove that the scaled readings and mean lie on an exact integer grid.

    Choose b so n * 2**(2*b) <= 2**53. In grid units the raw readings
    are bounded by 2**b. If their mean is integral too, every sum in the
    calculation is exact, since for centered d and original x we have
    sum(abs(d[i]*d[i+1])) <= sum(d**2) <= sum(x**2). The common power of
    two preserves exactness. Reuse the now disposable deviations buffer.
    """
    n = len(values)
    bits = (53 - (n - 1).bit_length()) // 2
    shift = bits - exponent
    # Keep both factors normal and allow for rounding up to 2**exponent.
    if not -1022 <= shift <= 1022 or exponent >= 1024:
        return False
    with np.errstate(under="ignore"):
        np.multiply(values, math.ldexp(1.0, shift), out=scratch)
        np.rint(scratch, out=scratch)
        total = int(scratch.sum())
        scratch *= math.ldexp(1.0, -shift)
        scratch -= values
    return bool(scratch.min() == scratch.max() == 0.0 and total % n == 0)


def lag1_for_sample(values: npt.NDArray[np.float64]) -> float:
    """Evaluate r(1) for a validated, finite sample of at least two readings."""
    low, high = float(values.min()), float(values.max())
    if low == high:
        return math.nan

    n = len(values)
    maximum, exponent = math.frexp(max(-low, high))
    # Allow for accumulation over longer dot products, even when adjacent
    # products cancel. This margin only selects the arithmetic to use.
    margin = max(64, 4 * n) * math.ulp(1.0)
    with np.errstate(under="ignore"):
        # A common power of two cancels from the ratio. This keeps squares
        # in range even for a series of subnormals. In mixed-scale samples
        # tiny terms may round to zero relative to the largest observation.
        # Multiply when the factor itself is a normal binary64 number.
        # At either extreme ldexp applies the exponent directly.
        if -1023 <= exponent <= 1022:
            dev = np.multiply(values, math.ldexp(1.0, -exponent))
        else:
            dev = np.ldexp(values, -exponent)
        dev -= dev.mean()
        # At a large offset the mean may lie between floats. Remove its
        # remaining error at the much finer scale of the deviations.
        dev -= dev.mean()
        squares = float(dev @ dev)
        bound = n * (ZERO_SPREAD_RELATIVE * maximum) ** 2
        if abs(squares - bound) <= margin * bound:
            return _exact_lag1(values)
        if squares <= bound:
            return math.nan
        result = float(dev[:-1] @ dev[1:]) / squares

    for threshold in (MATERIAL_AUTOCORRELATION, autocorrelation_band(n)):
        if abs(abs(result) - threshold) <= margin:
            return result if _exact_sums(values, exponent, dev) else _exact_lag1(values)
    return result
