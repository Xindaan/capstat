"""Numerical checks on the existing NIST StRD statistic (T-0133).

See references/nist_strd_univariate.yaml for the definition and certified
data, and references/control_charts.yaml for the randomness band. Here the
inputs are synthetic. Compute expectations directly from the input floats
using rational arithmetic, independently of scaling and dot products.
"""

from __future__ import annotations

import math
import random
import sys
from collections.abc import Iterator
from fractions import Fraction
from itertools import pairwise

import numpy as np
import pytest
from capstat_core import (
    assess_normality,
    cusum_chart,
    ewma_chart,
    i_mr_chart,
    lag1_autocorrelation,
)


def _reference(values: list[float]) -> Fraction | None:
    sample = [Fraction.from_float(x) for x in values]
    mean = sum(sample, Fraction()) / len(sample)
    dev = [x - mean for x in sample]
    squares = sum((x * x for x in dev), Fraction())
    if squares / len(sample) <= (max(map(abs, sample)) / 2**43) ** 2:
        return None
    return sum((a * b for a, b in pairwise(dev)), Fraction()) / squares


@pytest.mark.parametrize(
    "scale", [math.ulp(0.0), 1e-200, 1e-164, 1.0, 1e160, sys.float_info.max]
)
def test_whole_binary64_range(scale: float) -> None:
    with np.errstate(all="raise"):
        assert lag1_autocorrelation([-scale, scale] * 7) == pytest.approx(
            -13 / 14, abs=1e-15
        )
        assert math.isnan(lag1_autocorrelation([scale] * 14))


@pytest.mark.parametrize("scale", [1e-200, 1e-164, 1.0])
def test_chart_warning_survives_changes_of_units(scale: float) -> None:
    values = [-scale, scale] * 7
    for chart in (i_mr_chart(values), ewma_chart(values), cusum_chart(values)):
        assert any(w.code.endswith(".autocorrelated") for w in chart.warnings)


@pytest.mark.parametrize("power", [-900, 0, 900])
def test_resolution_is_inclusive(power: int) -> None:
    # The RMS deviation of two equally frequent readings is half their gap.
    top = math.ldexp(1.0, power)
    low = math.ldexp(1.0 - 2**-42, power)
    assert math.isnan(lag1_autocorrelation([top, math.nextafter(low, top)] * 7))
    assert math.isnan(lag1_autocorrelation([top, low] * 7))
    assert lag1_autocorrelation([top, math.nextafter(low, 0.0)] * 7) == pytest.approx(
        -13 / 14, abs=1e-15
    )


def test_offset_and_mixed_scales_against_rational_arithmetic() -> None:
    cases = [
        [1e9 + i * 0.001 for i in [3, 0, 1, 0, 1, 0, 0, 2, 1]],
        [sys.float_info.max, -sys.float_info.max, 1.0, 1e-310, 0.0, -5.0, 1.0, 2.0],
        [1.0, math.nextafter(1.0, 2.0)] * 7,
    ]
    rng = random.Random(991451)
    for i in range(64):
        size = rng.choice([7, 13, 16, 27, 51, 87])
        power = rng.choice([-1010, -850, -18, 0, 9, 680, 1018])
        if i % 2:
            data = [1.0 + math.ldexp(rng.uniform(-1, 1), -40) for _ in range(size)]
        else:
            data = [
                math.ldexp(rng.uniform(-1, 1), -rng.randrange(40)) for _ in range(size)
            ]
        cases.append([math.ldexp(x, power) for x in data])
    for values in cases:
        expected = _reference(values)
        with np.errstate(all="raise"):
            result = lag1_autocorrelation(values)
        if expected is None:
            assert math.isnan(result)
        else:
            assert result == pytest.approx(float(expected), abs=1e-14)


def _near(cutoff: float) -> Iterator[list[float]]:
    # Two zero-mean blocks separated by zero. Their quotient is
    # (3 - 5*t**2) / (6 + 6*t**2). Walk in single ulps around each root.
    for target in (-cutoff, cutoff):
        root = math.sqrt((3 - 6 * target) / (5 + 6 * target))
        for steps in range(-8, 9):
            t = root
            for _ in range(abs(steps)):
                t = math.nextafter(t, 0.0 if steps < 0 else math.inf)
            yield [
                1.0,
                1.0,
                1.0,
                -1.0,
                -1.0,
                -1.0,
                0.0,
                0.0,
                t,
                -t,
                t,
                -t,
                t,
                -t,
                0.0,
                0.0,
            ]


def test_chart_decisions_use_the_once_rounded_coefficient() -> None:
    band = 1.959963984540054 / 4  # 16 observations
    rounded_to_band = 0
    for values in _near(band):
        exact = _reference(values)
        assert exact is not None
        if abs(exact) > band and abs(float(exact)) == band:
            rounded_to_band += 1
        assert lag1_autocorrelation(values) == float(exact)
        for chart in (i_mr_chart(values), ewma_chart(values), cusum_chart(values)):
            warned = any(w.code.endswith(".autocorrelated") for w in chart.warnings)
            assert warned == (abs(float(exact)) > band)
    assert rounded_to_band > 0


def test_normality_decisions_use_the_once_rounded_coefficient() -> None:
    # These first two series give +1/5 and -1/5 exactly.
    for values in (
        [-7.0, -2.0, -2.0, 8.0, 3.0, 0.0, 0.0, 0.0],
        [-1.0, -1.0, -1.0, 2.0, -1.0, 1.0, 1.0, 0.0],
        *_near(0.2),
    ):
        exact = _reference(values)
        assert exact is not None
        report = assess_normality(values)
        assert report.lag1_autocorrelation == float(exact)
        warned = any(w.code == "normality.autocorrelation" for w in report.warnings)
        assert warned == (abs(float(exact)) > 0.2)


@pytest.mark.parametrize(
    "scale", [0.5, 1.0, 2.0**30, 2.0**1019, 2.0**-1025, 1.0 + 2.0**-40]
)
def test_exact_boundary_with_an_offset_and_different_units(scale: float) -> None:
    # Mean 11 before scaling. The first three fit the integer grid. Extreme
    # exponents and a finer grid require the full rational fallback.
    block = [4.0, 9.0, 9.0, 19.0, 14.0, 11.0, 11.0, 11.0]
    values = [x * scale for x in block] * 5
    assert _reference(values) == Fraction(1, 5)
    sample = np.asarray(values)
    sample.setflags(write=False)
    assert lag1_autocorrelation(sample) == 0.2


@pytest.mark.parametrize("power", [-1025, -1024, 1021, 1022])
def test_both_sides_of_the_scaling_switch(power: int) -> None:
    values = [math.ldexp(x, power) for x in (1.0, -0.75, 0.125, 0.5, -0.25)]
    expected = _reference(values)
    assert expected is not None
    with np.errstate(all="raise"):
        assert lag1_autocorrelation(values) == pytest.approx(float(expected), abs=1e-15)


@pytest.mark.parametrize("repetitions", [1024, 8192])
def test_fine_grid_repetitions_stay_on_the_warning_threshold(repetitions: int) -> None:
    # Each zero-mean block ends in zero, so the products across blocks
    # vanish. Repetition multiplies both exact sums by the same count.
    block = [x * (1.0 + 2.0**-40) for x in (-7, -2, -2, 8, 3, 0, 0, 0)]
    assert _reference(block) == Fraction(1, 5)
    assert lag1_autocorrelation(block * repetitions) == 0.2
