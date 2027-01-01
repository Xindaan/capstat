"""Run rules: Nelson (1984) and Western Electric (1956).

A point outside the control limits is the only signal a bare Shewhart chart
gives, and it is the one a real process rarely offers first. Processes drift,
trend, and hug the centre line long before they throw a point past three sigma.
The run rules read those patterns.

They are applied *to* a chart, not baked into it: the zones are derived from the
chart's own limits, so ``nelson_rules(pair.location)`` needs nothing else. That
also means :attr:`ControlChart.violations` keeps meaning exactly what it always
meant -- points beyond the limits, which is Nelson rule 1 and Western Electric
rule 1 -- and nothing is reported twice under two names.

Zones only make sense on a symmetric chart
------------------------------------------
Rules 5-8 talk about one- and two-sigma zones either side of the centre line. An
R, s or moving-range chart has no such symmetry: its limits are ``D3*Rbar`` and
``D4*Rbar``, which are not equidistant from ``Rbar``. Applying zone rules there
would be arithmetic without meaning, so these functions refuse. Run rules belong
on the location chart.

The price of more rules
----------------------
Every rule added is another chance to cry wolf, and the cost is far steeper than
it looks. On a perfectly stable process:

* the 3-sigma test alone raises its first false alarm after 370 points on average;
* Nelson 1-4, the default, after about 119;
* all four Western Electric rules together, after about 91;
* all eight Nelson rules together, after about **73**.

So the full Nelson set cries wolf *five times* sooner than the limit test alone.
It flags eight times as many points (1 in 43 against 1 in 370), because a run
that goes on is flagged again at every further point. This is why Nelson himself
advised against running all eight at once, and why both functions here take a
subset. Choose the rules that match the failure you are actually looking for; do
not switch them all on because they are there.

(Simulated, not quoted from a textbook: ``scripts/simulate_caveats.py`` for the
figures, repeated in the test suite.)

References
----------
Nelson, L. S. (1984). The Shewhart control chart -- tests for special causes.
    *Journal of Quality Technology*, 16(4), 237-239.
Western Electric Company (1956). *Statistical Quality Control Handbook*.
NIST/SEMATECH e-Handbook of Statistical Methods, section 6.3.2.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from capstat_core.control_charts import ControlChart
from capstat_core.control_charts import _violations as _outside_limits

__all__ = [
    "DEFAULT_NELSON_RULES",
    "NELSON_RULES",
    "WESTERN_ELECTRIC_RULES",
    "RuleViolation",
    "nelson_rules",
    "western_electric_rules",
]

#: The run rules switched on unless a caller says otherwise: Nelson 1-4, the
#: web app's default too. They decide a verdict wherever one is given -- the
#: stability study, the CLI's ``--fail-on-signal`` and the web badge (T-0104,
#: decided 2026-10-07 and 2026-12-14). Every added rule adds false alarms; the
#: rate for this set is measured in docs/methods/control-charts.md.
DEFAULT_NELSON_RULES: tuple[int, ...] = (1, 2, 3, 4)

#: Nelson's eight tests, exactly as published (JQT 16(4), 1984).
NELSON_RULES: dict[int, str] = {
    1: "one point more than 3 sigma from the centre line",
    2: "nine points in a row on the same side of the centre line",
    3: "six points in a row all increasing, or all decreasing",
    4: "fourteen points in a row alternating up and down",
    5: "two out of three points in a row more than 2 sigma from the centre "
    "line, on the same side",
    6: "four out of five points in a row more than 1 sigma from the centre "
    "line, on the same side",
    7: "fifteen points in a row all within 1 sigma of the centre line",
    8: "eight points in a row none within 1 sigma of the centre line, on both sides",
}

#: The four Western Electric rules as stated by the NIST e-Handbook (6.3.2).
#:
#: Note rule 4: **eight** consecutive points on one side. Nelson's equivalent
#: (his rule 2) requires **nine**. The two standards genuinely disagree, and a
#: run of exactly eight is the sequence that tells them apart -- which is
#: precisely how an off-by-one in either would be caught.
WESTERN_ELECTRIC_RULES: dict[int, str] = {
    1: "one point beyond 3 sigma",
    2: "two out of the last three points beyond 2 sigma, on the same side",
    3: "four out of the last five points beyond 1 sigma, on the same side",
    4: "eight consecutive points on one side of the centre line",
}


@dataclass(frozen=True, slots=True)
class RuleViolation:
    """One firing of one rule.

    ``point`` is the index at which the rule fires -- the point that *completes*
    the pattern. ``window`` is every index the pattern is made of, so a chart can
    highlight the run and not just its final point.
    """

    rule_set: str
    rule: int
    description: str
    point: int
    window: tuple[int, ...]


def _chart_sigma(chart: ControlChart) -> float:
    """Validate symmetry even for rule subsets that use no sigma zones.

    Sigma is recovered from the chart's own limits, which are three-sigma limits
    by construction.

    Raises
    ------
    ValueError
        If the chart's limits are not symmetric about its centre line. On an R,
        s or moving-range chart they are not, and the sigma zones the rules are
        written in terms of simply do not exist there.
    """
    center = chart.limits.center
    above = chart.limits.upper - center
    below = center - chart.limits.lower

    # atol=0.0 on purpose: numpy's default absolute tolerance is 1e-8, which is
    # larger than the entire chart when the measurements are small (nanometres,
    # strain, ppm). A chart with limits at -1e-9 and +3e-9 is three times as far
    # above the centre line as below it, and the default tolerance called that
    # symmetric -- so the zone rules ran on a dispersion chart's limits and
    # reported patterns that do not exist (T-0069). The relative tolerance is
    # what this comparison always meant; it survives the last-ulp difference
    # between ``center + spread`` and ``center - spread``.
    # NumPy 1.26 can raise while multiplying the relative tolerance by
    # a subnormal width. A tolerance that rounds to zero requires equality.
    # Keep that comparison local so the caller's error policy is restored.
    with np.errstate(under="ignore"):
        invalid = above <= 0.0 or not np.isclose(above, below, rtol=1e-9, atol=0.0)
    if invalid:
        raise ValueError(
            f"the {chart.name} chart's limits are not symmetric about its centre "
            f"line (upper is {above:.4g} above, lower is {below:.4g} below), so "
            f"the 1- and 2-sigma zones these rules are defined on do not exist. "
            f"Run rules belong on the location chart (X-bar or individuals), not "
            f"on a dispersion chart."
        )

    return float(above) / 3.0


def _resolve(
    requested: Sequence[int] | None, available: dict[int, str], rule_set: str
) -> list[int]:
    if requested is None:
        return sorted(available)
    unknown = sorted(set(requested) - set(available))
    if unknown:
        raise ValueError(
            f"unknown {rule_set} rule(s) {unknown}; available are {sorted(available)}"
        )
    return sorted(set(requested))


def _all_in_row(mask: npt.NDArray[np.bool_], width: int) -> npt.NDArray[np.bool_]:
    """One result per possible start, including overlapping runs.

    Shift the mask once per position in the pattern. The largest pattern
    needs twelve comparisons per window, regardless of the series length.
    """
    count = mask.size - width + 1
    if count <= 0:
        return np.empty(0, dtype=np.bool_)
    matches = mask[:count].copy()
    for offset in range(1, width):
        matches &= mask[offset : offset + count]
    return matches


def _windows(matches: npt.NDArray[np.bool_], length: int) -> list[tuple[int, ...]]:
    """Allocate index tuples only for complete patterns."""
    return [tuple(range(i, i + length)) for i in np.flatnonzero(matches).tolist()]


def _runs_on_one_side(
    values: npt.NDArray[np.float64], center: float, length: int
) -> list[tuple[int, ...]]:
    """Compare with the centre directly. A tie breaks both runs."""
    above = _all_in_row(values > center, length)
    below = _all_in_row(values < center, length)
    return _windows(above | below, length)


def _k_of_m_beyond(
    z: npt.NDArray[np.float64], k: int, m: int, threshold: float
) -> list[tuple[int, ...]]:
    """Every point beyond `threshold` sigma that is at least the `k`-th such point
    on its side among the last `m`, with the qualifying points up to it.

    The signal belongs on the *last qualifying* point, not on the last point of
    a window: ``[2.5, 2.5, 0.1]`` completes at its second point, and the third
    is harmless. Looking back from each qualifying point gives exactly that.

    Near the start fewer than `m` points exist. They are judged as they are: `k`
    qualifying points among fewer than `m` stay `k` of `m` whatever comes next,
    so the signal is certain and waiting for the window to fill would only delay
    it (T-0129). No signal ever depends on a later point.
    """
    found: list[tuple[int, ...]] = []
    for sign in (1.0, -1.0):
        beyond = sign * z > threshold
        for point in np.flatnonzero(beyond):
            start = max(0, int(point) - m + 1)
            qualifying = start + np.flatnonzero(beyond[start : point + 1])
            if qualifying.size >= k:
                found.append(tuple(int(i) for i in qualifying))
    return found


def _monotone_runs(
    values: npt.NDArray[np.float64], length: int
) -> list[tuple[int, ...]]:
    """Windows of `length` points strictly increasing or strictly decreasing."""
    up = _all_in_row(values[1:] > values[:-1], length - 1)
    down = _all_in_row(values[1:] < values[:-1], length - 1)
    return _windows(up | down, length)


def _alternating_runs(
    values: npt.NDArray[np.float64], length: int
) -> list[tuple[int, ...]]:
    """Windows of `length` points whose direction flips at every step."""
    # Each interior point must be a strict peak or trough. Multiplying
    # successive steps can round a negative product to zero (T-0132).
    left, middle, right = values[:-2], values[1:-1], values[2:]
    turns = ((middle > left) & (middle > right)) | ((middle < left) & (middle < right))
    return _windows(_all_in_row(turns, length - 2), length)


def _violations(
    rule_set: str,
    descriptions: dict[int, str],
    rule: int,
    windows: list[tuple[int, ...]],
    signal_at: list[int],
) -> list[RuleViolation]:
    return [
        RuleViolation(
            rule_set=rule_set,
            rule=rule,
            description=descriptions[rule],
            point=point,
            window=window,
        )
        for window, point in zip(windows, signal_at, strict=True)
    ]


def nelson_rules(
    chart: ControlChart, rules: Sequence[int] | None = None
) -> tuple[RuleViolation, ...]:
    """Apply Nelson's eight tests to a chart.

    Parameters
    ----------
    rules:
        Which of the eight to apply. ``None`` applies all of them, which is the
        most sensitive and the most trigger-happy setting; see the note on false
        alarms in the module docstring.

    Returns
    -------
    tuple[RuleViolation, ...]
        Sorted by the point at which each rule fires, then by rule number. A
        single point may appear more than once if it completes more than one
        pattern -- that is information, not duplication.
    """
    wanted = _resolve(rules, NELSON_RULES, "Nelson")
    sigma = _chart_sigma(chart)
    values = np.asarray(chart.points, dtype=np.float64)
    found: list[RuleViolation] = []

    def add(rule: int, windows: list[tuple[int, ...]]) -> None:
        found.extend(
            _violations(
                "nelson", NELSON_RULES, rule, windows, [max(w) for w in windows]
            )
        )

    if 1 in wanted:
        add(1, [(i,) for i in _outside_limits(values, chart.limits)])
    if 2 in wanted:
        add(2, _runs_on_one_side(values, chart.limits.center, 9))
    if 3 in wanted:
        add(3, _monotone_runs(values, 6))
    if 4 in wanted:
        add(4, _alternating_runs(values, 14))
    if any(rule >= 5 for rule in wanted):
        z = (values - chart.limits.center) / sigma
    if 5 in wanted:
        add(5, _k_of_m_beyond(z, 2, 3, 2.0))
    if 6 in wanted:
        add(6, _k_of_m_beyond(z, 4, 5, 1.0))
    if 7 in wanted:
        windows = [
            tuple(range(start, start + 15))
            for start in range(len(z) - 14)
            if np.all(np.abs(z[start : start + 15]) < 1.0)
        ]
        add(7, windows)
    if 8 in wanted:
        windows = []
        for start in range(len(z) - 7):
            window = z[start : start + 8]
            outside = np.all(np.abs(window) > 1.0)
            both_sides = np.any(window > 0.0) and np.any(window < 0.0)
            if outside and both_sides:
                windows.append(tuple(range(start, start + 8)))
        add(8, windows)

    return tuple(sorted(found, key=lambda v: (v.point, v.rule)))


def western_electric_rules(
    chart: ControlChart, rules: Sequence[int] | None = None
) -> tuple[RuleViolation, ...]:
    """Apply the four Western Electric rules to a chart.

    These predate Nelson's set and are the ones most factory floors were trained
    on. Rules 1-3 coincide with Nelson's 1, 5 and 6. Rule 4 does *not* coincide
    with Nelson's rule 2: Western Electric signals on **eight** consecutive points
    on one side, Nelson on **nine**. A run of exactly eight fires this rule and
    not Nelson's, which is the sequence that would expose an off-by-one in either.
    """
    wanted = _resolve(rules, WESTERN_ELECTRIC_RULES, "Western Electric")
    sigma = _chart_sigma(chart)
    values = np.asarray(chart.points, dtype=np.float64)
    found: list[RuleViolation] = []

    def add(rule: int, windows: list[tuple[int, ...]]) -> None:
        found.extend(
            _violations(
                "western-electric",
                WESTERN_ELECTRIC_RULES,
                rule,
                windows,
                [max(w) for w in windows],
            )
        )

    if 1 in wanted:
        add(1, [(i,) for i in _outside_limits(values, chart.limits)])
    if 2 in wanted or 3 in wanted:
        z = (values - chart.limits.center) / sigma
    if 2 in wanted:
        add(2, _k_of_m_beyond(z, 2, 3, 2.0))
    if 3 in wanted:
        add(3, _k_of_m_beyond(z, 4, 5, 1.0))
    if 4 in wanted:
        add(4, _runs_on_one_side(values, chart.limits.center, 8))

    return tuple(sorted(found, key=lambda v: (v.point, v.rule)))
