"""Are successive readings independent? The check behind the chart caveats.

Every chart of individual readings in capstat assumes that one reading carries
no information about the next. When that fails, nothing about the chart looks
wrong, so the check has to be made and said (T-0112, CHART-5).

What dependence does to an individuals chart follows from the definition. For a
stationary normal process with standard deviation ``sigma`` and lag-1
autocorrelation ``rho``, the difference of two successive readings has standard
deviation ``sigma * sqrt(2 * (1 - rho))``, so the moving-range estimate settles
at::

    MRbar / d2(2)  ->  sigma * sqrt(1 - rho)

and "three-sigma" limits built from it sit at ``3 * sqrt(1 - rho)`` standard
deviations of the readings: at 2.7 for ``rho = 0.2`` (2.7 times the false
alarms) and at 2.1 for ``rho = 0.5`` (twelve times).

The threshold is not ours. NIST recommends the band ``+/- z(1 - alpha/2) /
sqrt(N)`` for testing randomness, and names the lag-1 coefficient as the one of
interest for it. At ``alpha = 0.05`` it fires on at most about 5 % of
independent series, and on fewer when the series is short.

References
----------
NIST/SEMATECH e-Handbook of Statistical Methods, sections 1.3.3.1
    (Autocorrelation Plot; the confidence band) and 1.3.5.12 (Autocorrelation;
    lag 1 for detecting non-randomness).
"""

from __future__ import annotations

import math

import numpy as np
import numpy.typing as npt

from capstat_core.caveats import Caveat
from capstat_core.descriptive import lag1_autocorrelation

#: The 97.5 % point of the standard normal, for a two-sided 5 % band.
_Z_975 = 1.959963984540054


def autocorrelation_band(n: int) -> float:
    """Half-width of the 95 % band for the lag-1 autocorrelation of white noise."""
    return _Z_975 / math.sqrt(n)


def autocorrelation_caveat(
    values: npt.NDArray[np.float64],
    code: str,
    *,
    if_positive: str,
    if_negative: str,
) -> Caveat | None:
    """The caveat for a series whose successive readings are correlated.

    ``if_positive`` and ``if_negative`` say what that does to the chart at hand;
    ``{limits}`` in either is replaced by ``3 * sqrt(1 - r1)``, where the limits
    of an individuals chart really sit. ``None`` when the coefficient lies
    inside the band, or is undefined because every reading is the same.
    """
    r1 = lag1_autocorrelation(values)
    band = autocorrelation_band(values.size)
    if math.isnan(r1) or abs(r1) <= band:
        return None
    if r1 > 0.0:
        cause = (
            "A drift or a sustained shift does this, and so does a process that "
            "changes slowly compared with how often it is sampled."
        )
        effect = if_positive
    else:
        cause = (
            "Readings that alternate do this: over-adjustment after every "
            "reading, or two streams sampled in turn."
        )
        effect = if_negative
    return Caveat(
        code,
        f"successive readings are not independent: their lag-1 autocorrelation is "
        f"{r1:.2f}, outside the +/-{band:.2f} that {values.size} independent "
        f"readings stay within 95 % of the time. {cause} "
        + effect.format(limits=f"{3.0 * math.sqrt(1.0 - r1):.1f}"),
    )
