"""Stability study.

Stability is a control chart on a master part, so the numbers are the
control-chart numbers -- validated against NIST in ``test_control_charts.py``.
These tests pin the wrapper: that it dispatches individuals vs subgroups to the
right chart, that its verdict is the chart's in-control status, and that it
reframes an out-of-control master as gage instability.
"""

from __future__ import annotations

import numpy as np
import pytest
from capstat_core import (
    DEFAULT_NELSON_RULES,
    StabilityReport,
    i_mr_chart,
    stability,
    xbar_r_chart,
)


def _steady(n: int = 30) -> np.ndarray:
    # Deterministic and gentle: a smooth low-amplitude wave stays well inside the
    # control limits, so a genuinely stable master never false-alarms.
    return 10.0 + 0.05 * np.sin(np.arange(n))


def test_steady_master_is_stable() -> None:
    report = stability(_steady())
    assert report.stable is True
    assert report.warnings == ()


@pytest.mark.parametrize("scale", [1.0, 1e-164, 1e-200])
def test_alternation_alone_can_make_the_master_unstable(scale: float) -> None:
    values = [-scale, scale] * 7
    assert stability(values, rules=[1, 2, 3]).stable
    assert not stability(values).stable


def test_drifting_master_is_flagged_unstable() -> None:
    data = _steady().copy()
    data[-1] = 12.0  # a clear excursion: the gage moved, the part did not
    report = stability(data)
    assert report.stable is False
    assert any("not stable" in w for w in report.warnings)


def test_individuals_match_i_mr_chart() -> None:
    data = _steady()
    report = stability(data)
    direct = i_mr_chart(data)
    assert report.chart.location.points == direct.location.points
    assert report.chart.location.limits.upper == direct.location.limits.upper
    assert report.chart.in_control == direct.in_control


def test_subgroups_use_xbar_r_chart() -> None:
    rng = np.random.default_rng(5)
    subgroups = 10.0 + rng.normal(0.0, 0.1, (20, 3))
    report = stability(subgroups)
    direct = xbar_r_chart(subgroups)
    assert report.chart.subgroup_size == 3
    assert report.chart.location.limits.center == direct.location.limits.center


def test_three_dimensional_is_rejected() -> None:
    with pytest.raises(ValueError, match=r"1-D .* or 2-D"):
        stability(np.zeros((2, 2, 2)))


def test_report_is_immutable() -> None:
    report = stability(_steady())
    with pytest.raises(AttributeError):
        report.warnings = ()  # type: ignore[misc]
    assert isinstance(report, StabilityReport)


# ---------------------------------------------------------------------------
# The switched-on run rules count (T-0104)
# ---------------------------------------------------------------------------

# Twelve readings scattered about 10, then nine just above it: no point beyond
# a limit, but Nelson rule 2 (nine on one side) fires at the last one.
_RUN_ONLY = [
    10.0,
    10.2,
    9.9,
    10.1,
    9.8,
    10.0,
    10.1,
    9.9,
    10.2,
    9.8,
    10.0,
    9.9,
    10.08,
    10.12,
    10.05,
    10.1,
    10.07,
    10.11,
    10.06,
    10.09,
    10.1,
]


def test_a_run_rule_signal_makes_the_gage_not_stable() -> None:
    """CHART-9 / MSA-5: the verdict ignored the run rules, so a master whose
    readings settled on one side read "stable". Nelson 1-4 count by default."""
    report = stability(_RUN_ONLY)
    assert report.chart.in_control  # nothing beyond a limit
    assert report.rules == DEFAULT_NELSON_RULES == (1, 2, 3, 4)
    assert [(v.rule, v.point) for v in report.rule_violations] == [(2, 20)]
    assert report.stable is False
    [note] = [w for w in report.warnings if w.code == "stability.not-stable"]
    assert "Nelson rule(s) 2 on the individuals chart" in note
    assert "gage drifted" not in note


def test_limits_alone_when_no_rules_are_switched_on() -> None:
    for rules in ((), None):
        report = stability(_RUN_ONLY, rules=rules)
        assert report.stable is True
        assert report.rule_violations == ()


def test_one_outlier_is_reported_per_chart_not_as_three_points() -> None:
    """CHART-7: one wild reading is one point on the individuals chart and two
    on the moving-range chart; the message summed them to three."""
    readings = [10.0, 10.2, 9.9, 10.1, 9.8, 10.0, 10.1, 9.9, 10.2, 9.8] * 2
    readings[12] = 12.0
    report = stability(readings)
    [note] = [w for w in report.warnings if w.code == "stability.not-stable"]
    assert "1 point(s) beyond the limits of the individuals chart" in note
    assert "2 point(s) beyond the limits of the moving range chart" in note
    assert "3 out-of-control" not in note
    # Rule 1 is the limit breach already named, not a second finding.
    assert "Nelson rule(s) 1" not in note
