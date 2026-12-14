"""Stability: does the measurement system hold still over time?

Bias and linearity are snapshots. Stability is the movie: measure the *same*
master part again and again over days or weeks and watch whether the readings
stay put. It is not new statistics -- it is a control chart on a master.

Measure the master once per time point and the readings are individuals (an I-MR
chart); measure it several times per point and they are subgroups (an X-bar & R
chart). Either way the verdict is the control chart's: the measurement system is
stable exactly when neither chart has a point beyond its limits *and* none of
the switched-on run rules fires on the location chart (Nelson 1-4 unless
``rules`` says otherwise; T-0104). A signal says the master's readings moved --
the part's true value never changed -- and the warning names the chart it came
from, because a moving-range signal and a location signal point at different
causes.

This is a thin, deliberately honest wrapper over :func:`~capstat_core.i_mr_chart`
and :func:`~capstat_core.xbar_r_chart`; those carry the reference-validated
limits, and over :func:`~capstat_core.nelson_rules`. What it adds is the
framing: a single ``stable`` verdict and a warning that says where it came from.

Every rule switched on adds false alarms. On a stable process the pair with
Nelson 1-4 signals in about a quarter of 25-reading studies (see the
false-alarm table in docs/methods/control-charts.md); a single signal is a
reason to look, not proof that the gage drifted.

References
----------
AIAG. *Measurement Systems Analysis (MSA)*, 4th ed., 2010, ch. II sec. C
    (Stability) and ch. III sec. B.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from capstat_core.caveats import Caveat
from capstat_core.control_charts import ChartPair, i_mr_chart, xbar_r_chart
from capstat_core.rules import DEFAULT_NELSON_RULES, RuleViolation, nelson_rules

__all__ = [
    "StabilityReport",
    "stability",
]


@dataclass(frozen=True, slots=True)
class StabilityReport:
    """A stability study: the control chart of a master part, framed as a verdict.

    Everything quantitative lives on ``chart`` (the same :class:`ChartPair` the
    control-chart functions return). ``rule_violations`` are the run-rule
    firings on the location chart for ``rules``. ``stable`` is "no limit
    violation on either chart and no rule firing", read as a statement about
    the measurement system.
    """

    chart: ChartPair
    rules: tuple[int, ...]
    rule_violations: tuple[RuleViolation, ...]
    warnings: tuple[Caveat, ...]

    @property
    def stable(self) -> bool:
        return self.chart.in_control and not self.rule_violations


def stability(
    measurements: npt.ArrayLike,
    *,
    rules: Sequence[int] | None = DEFAULT_NELSON_RULES,
) -> StabilityReport:
    """Stability study: a control chart on repeated readings of one master.

    Parameters
    ----------
    measurements
        Time-ordered readings of a single master part. A 1-D sequence is treated
        as individuals (I-MR); a 2-D sequence is treated as subgroups over time,
        one row per time point (X-bar & R).
    rules
        The Nelson rules that count towards the verdict, applied to the
        location chart. Default Nelson 1-4; ``()`` or ``None`` judges by the
        control limits alone.

    Raises
    ------
    ValueError
        If the data is neither 1-D nor 2-D, or the underlying control chart
        rejects it (too few points, non-finite values).
    """
    arr = np.asarray(measurements, dtype=np.float64)
    if arr.ndim == 1:
        chart = i_mr_chart(arr)
    elif arr.ndim == 2:
        chart = xbar_r_chart(arr)
    else:
        raise ValueError(
            f"expected 1-D (individuals) or 2-D (subgroups over time) data, "
            f"got {arr.ndim} dimensions"
        )

    applied = tuple(sorted(set(rules))) if rules else ()
    violations = nelson_rules(chart.location, applied) if applied else ()

    # Said per chart rather than summed (CHART-7): one outlier is one point on
    # the individuals chart and two on the moving-range chart, and a sum of
    # three overstated it.
    signals: list[str] = []
    for one in (chart.location, chart.dispersion):
        if one.violations:
            signals.append(
                f"{len(one.violations)} point(s) beyond the limits of the "
                f"{one.name} chart"
            )
    # Rule 1 is a point beyond the limits, already said above.
    patterns = sorted({v.rule for v in violations} - {1})
    if patterns:
        fired = ", ".join(str(r) for r in patterns)
        signals.append(f"Nelson rule(s) {fired} on the {chart.location.name} chart")

    warnings: list[Caveat] = []
    if signals:
        warnings.append(
            Caveat(
                "stability.not-stable",
                "the measurement system is not stable: "
                + "; ".join(signals)
                + ". The master's readings moved; look for the cause on the chart "
                "named -- a single signal can also be a false alarm.",
            )
        )
    return StabilityReport(
        chart=chart,
        rules=applied,
        rule_violations=violations,
        warnings=tuple(warnings),
    )
