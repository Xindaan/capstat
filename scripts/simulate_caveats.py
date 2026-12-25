"""Reproduce the simulated figures behind the caveats and the run-rule costs.

    uv run python scripts/simulate_caveats.py

* ``control-chart.autocorrelated`` / ``time-weighted.autocorrelated``: what
  lag-1 autocorrelation does to the false alarms of an individuals, EWMA and
  CUSUM chart, and how often the check fires on independent readings.
* ``normality.shapiro-wilk-extrapolated``: how often Shapiro-Wilk rejects normal
  samples beyond the 5000 readings its p-value was derived for.
* ``gage-rr.small-study``: how far %Study Variation scatters around its true
  value for several study sizes.
* Run rules: how soon a stable process raises its first false alarm, and what
  share of its points is flagged, for four sets of rules.

Everything runs through the public functions, so the figures describe the
library and not a second implementation. Seeded; takes a few minutes.
"""

from __future__ import annotations

import math
import warnings
from collections.abc import Callable

import numpy as np
import numpy.typing as npt
from capstat_core import (
    ControlChart,
    ControlLimits,
    RuleViolation,
    cusum_chart,
    ewma_chart,
    gage_rr,
    i_mr_chart,
    nelson_rules,
    shapiro_wilk,
    western_electric_rules,
)

SEED = 20261225

RuleSet = tuple[Callable[..., tuple[RuleViolation, ...]], list[int] | None]


def ar1(
    rng: np.random.Generator, rho: float, size: int, burn_in: int = 100
) -> npt.NDArray[np.float64]:
    """A stationary normal AR(1) series with mean 0 and standard deviation 1."""
    noise = rng.normal(size=size + burn_in) * math.sqrt(1.0 - rho**2)
    series = np.empty_like(noise)
    series[0] = noise[0] / math.sqrt(1.0 - rho**2)
    for i in range(1, noise.size):
        series[i] = rho * series[i - 1] + noise[i]
    return series[burn_in:]


def fires(readings: npt.NDArray[np.float64]) -> bool:
    codes = {w.code for w in i_mr_chart(readings).warnings}
    return "control-chart.autocorrelated" in codes


def firing_rates(rng: np.random.Generator, studies: int = 4000) -> None:
    print("share of I-MR studies that raise the autocorrelation caveat")
    for n in (10, 25, 50, 100):
        shares = [
            sum(fires(ar1(rng, rho, n)) for _ in range(studies)) / studies
            for rho in (0.0, 0.2, 0.5)
        ]
        print(f"  n={n:3d}  " + "  ".join(f"{s:6.1%}" for s in shares))


def individuals_false_alarms(rng: np.random.Generator, points: int = 400_000) -> None:
    print("individuals chart, points beyond the limits on a stable process")
    for rho in (0.0, 0.2, 0.5):
        chart = i_mr_chart(ar1(rng, rho, points)).location
        theory = math.erfc(3.0 * math.sqrt(1.0 - rho) / math.sqrt(2.0))
        rate = len(chart.violations) / points
        print(f"  rho={rho:.1f}  {rate:.4f}  (from the definition: {theory:.4f})")


def run_lengths(
    rng: np.random.Generator, series: int = 1500, points: int = 6000
) -> None:
    print("average readings to the first false signal, target and sigma known")
    for rho in (0.0, 0.2, 0.5):
        ewma: list[int] = []
        cusum: list[int] = []
        for _ in range(series):
            data = ar1(rng, rho, points)
            for out, chart in (
                (ewma, ewma_chart(data, target=0.0, sigma=1.0).violations),
                (cusum, cusum_chart(data, target=0.0, sigma=1.0).violations),
            ):
                out.append(chart[0] + 1 if chart else points)
        print(
            f"  rho={rho:.1f}  EWMA {np.mean(ewma):5.0f}  CUSUM {np.mean(cusum):5.0f}"
        )


def run_rule_cost(rng: np.random.Generator, series: int = 4000) -> None:
    """Average run length and flagged share of the rule sets, stable process."""
    print("run rules on a stable process with known limits")
    limits = ControlLimits(center=0.0, lower=-3.0, upper=3.0)

    def signals(z: npt.NDArray[np.float64], rules: RuleSet) -> list[int]:
        apply, selection = rules
        chart = ControlChart("X", tuple(z.tolist()), limits, ())
        return [v.point for v in apply(chart, selection)]

    sets: dict[str, RuleSet] = {
        "limits alone": (nelson_rules, [1]),
        "Nelson 1-4": (nelson_rules, [1, 2, 3, 4]),
        "Western Electric 1-4": (western_electric_rules, None),
        "Nelson 1-8": (nelson_rules, None),
    }
    for name, rules in sets.items():
        first = np.empty(series)
        for i in range(series):
            z = rng.normal(size=250)
            # The last points of a stretch are not final: a pattern may still
            # complete there. Lengthen until the first signal is clear of them.
            while not (found := signals(z, rules)) or found[0] >= z.size - 20:
                z = np.concatenate([z, rng.normal(size=250)])
            first[i] = found[0] + 1
        flagged = sum(
            len(set(signals(rng.normal(size=1000), rules))) for _ in range(400)
        )
        error = first.std() / math.sqrt(series)
        print(
            f"  {name:21s} first false alarm after {first.mean():.0f} points "
            f"(+-{error:.1f}), 1 point in {400_000 / flagged:.0f} flagged"
        )


def shapiro_wilk_size(rng: np.random.Generator) -> None:
    print("share of normal samples Shapiro-Wilk rejects at alpha = 5 %")
    for n, samples in ((5000, 2000), (20_000, 2000), (100_000, 600)):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)  # scipy's own n > 5000
            rejected = sum(
                not shapiro_wilk(rng.normal(size=n)).normal for _ in range(samples)
            )
        print(f"  n={n:6d}  {rejected / samples:.1%}")


def gage_scatter(rng: np.random.Generator, studies: int = 4000) -> None:
    # True %Study Variation 20 % ("marginal"); repeatability and operators each
    # carry half of the measurement variance, no interaction.
    grr = 0.20
    print("%Study Variation of a gage whose true value is 20 %")
    for p, o, r in ((10, 3, 3), (10, 3, 2), (10, 2, 2), (5, 3, 2), (5, 2, 2)):
        got = np.empty(studies)
        for i in range(studies):
            data = (
                rng.normal(0.0, math.sqrt(1.0 - grr**2), (p, 1, 1))
                + rng.normal(0.0, grr / math.sqrt(2.0), (1, o, 1))
                + rng.normal(0.0, grr / math.sqrt(2.0), (p, o, r))
            )
            got[i] = gage_rr(data).pct_study_var_gage_rr
        low, high = np.percentile(got, [5.0, 95.0])
        wrong = float(np.mean((got <= 10.0) | (got > 30.0)))
        print(
            f"  {p:2d} parts x {o} operators x {r} trials: 90 % of studies "
            f"{low:.0f}-{high:.0f} %, wrong band {wrong:.0%}"
        )


def main() -> None:
    rng = np.random.default_rng(SEED)
    firing_rates(rng)
    individuals_false_alarms(rng)
    run_lengths(rng)
    gage_scatter(rng)
    shapiro_wilk_size(rng)
    run_rule_cost(np.random.default_rng(SEED))


if __name__ == "__main__":
    main()
