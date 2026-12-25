"""The independence check on charts of individual readings (T-0112, CHART-5).

The band is NIST's (``references/control_charts.yaml``, ``nist_autocorrelation_band``)
and the series are NIST's too: the StRD datasets come with a *certified* lag-1
autocorrelation, so whether each one lies inside its band is known without
running capstat.
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
import numpy.typing as npt
import pytest
import yaml
from capstat_core import (
    ChartPair,
    CusumChart,
    EwmaChart,
    cusum_chart,
    ewma_chart,
    i_mr_chart,
    lag1_autocorrelation,
    stability,
    std_dev,
)
from capstat_core.caveats import Caveat
from conftest import REFERENCES, load_strd_dataset

DOCUMENT = yaml.safe_load((REFERENCES / "control_charts.yaml").read_text())
CASE = next(
    c for c in DOCUMENT["cases"] if c["id"] == "autocorrelation-band-on-certified-data"
)

Chart = Callable[..., ChartPair | EwmaChart | CusumChart]
CHARTS: list[Chart] = [i_mr_chart, ewma_chart, cusum_chart]


def _dependence(report: ChartPair | EwmaChart | CusumChart) -> list[Caveat]:
    return [w for w in report.warnings if w.code.endswith(".autocorrelated")]


def _ar1(rho: float, n: int, seed: int) -> npt.NDArray[np.float64]:
    noise = np.random.default_rng(seed).normal(size=n) * np.sqrt(1.0 - rho**2)
    series = np.empty(n)
    series[0] = noise[0] / np.sqrt(1.0 - rho**2)
    for i in range(1, n):
        series[i] = rho * series[i - 1] + noise[i]
    return series


@pytest.mark.parametrize("chart", CHARTS)
@pytest.mark.parametrize("name", sorted(CASE["expected"]))
def test_nist_certified_series_fall_on_the_right_side_of_the_band(
    chart: Chart, name: str
) -> None:
    raised = _dependence(chart(load_strd_dataset(f"data/nist_strd/{name}.dat")))
    assert len(raised) == (0 if CASE["expected"][name] == "inside" else 1)


@pytest.mark.parametrize("rho", [0.5, -0.4])
def test_the_limits_sit_where_the_caveat_says(rho: float) -> None:
    """The sentence quotes ``3 * sqrt(1 - r1)``; measure it on the chart itself."""
    data = _ar1(rho, 20_000, seed=12)
    pair = i_mr_chart(data)
    limits = pair.location.limits
    measured = (limits.upper - limits.center) / std_dev(data)
    # From the definition: 3 * sqrt(1 - 0.5) = 2.12 and 3 * sqrt(1.4) = 3.55.
    assert measured == pytest.approx(3.0 * np.sqrt(1.0 - rho), rel=0.03)

    (caveat,) = _dependence(pair)
    assert f"{lag1_autocorrelation(data):.2f}" in caveat
    assert f"at about {measured:.1f} standard deviations" in caveat
    assert ("false alarms" in caveat) == (rho > 0)
    assert ("pass unseen" in caveat) == (rho < 0)


def test_a_supplied_baseline_is_not_blamed_for_the_moving_range() -> None:
    """Phase II limits do not come from these readings, so the sentence about
    where the limits sit would be false there."""
    for rho in (0.5, -0.4):
        (caveat,) = _dependence(i_mr_chart(_ar1(rho, 400, 3), center=0.0, sigma=1.0))
        assert "standard deviations of the readings" not in caveat
        assert "independent readings" in caveat


@pytest.mark.parametrize("chart", [ewma_chart, cusum_chart])
def test_a_known_sigma_does_not_silence_the_time_weighted_charts(chart: Chart) -> None:
    for rho in (0.5, -0.4):
        (caveat,) = _dependence(chart(_ar1(rho, 400, 3), target=0.0, sigma=1.0))
        assert ("signals far more often" in caveat) == (rho > 0)


def test_constant_readings_have_no_autocorrelation_to_report() -> None:
    assert _dependence(i_mr_chart([5.0] * 8, center=5.0, sigma=0.1)) == []


def test_independent_readings_rarely_raise_it() -> None:
    """A 5 % band must fire on about 5 % of independent series, not on most."""
    rng = np.random.default_rng(20261225)
    fired = sum(bool(_dependence(i_mr_chart(rng.normal(size=50)))) for _ in range(2000))
    assert 0.025 < fired / 2000 < 0.065


def test_a_stability_study_passes_the_caveat_on() -> None:
    codes = {w.code for w in stability(_ar1(0.7, 100, 4)).chart.warnings}
    assert "control-chart.autocorrelated" in codes
