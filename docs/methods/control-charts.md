# Control charts

## Read the dispersion chart first

An X-bar chart's limits are computed *from* the dispersion estimate. While the
spread is unstable, those limits — and any verdict drawn from them — mean
nothing. capstat returns both charts as a pair and warns when the dispersion
chart is out of control, because a location signal read off unstable limits is
not a signal at all.

## The charts

| Function | Use | Sigma from |
|---|---|---|
| `xbar_r_chart` | Subgroups, n ≤ 10 | `Rbar / d2(n)` |
| `xbar_s_chart` | Subgroups, larger n | `sbar / c4(n)` |
| `i_mr_chart` | Individual measurements | moving range of consecutive points |

```
X-bar:  xbarbar +/- A2 * Rbar        (equivalently +/- 3 sigma / sqrt(n))
R:      D3 * Rbar  ..  D4 * Rbar
```

The range uses only the largest and smallest value of each subgroup, so it
discards information and loses efficiency as n grows. Beyond n = 10, prefer
`xbar_s_chart`.

!!! note "D3 is zero for small subgroups, and that matters"
    The R chart's lower limit is `max(0, 1 - 3*d3/d2)`, which is zero for
    n ≤ 6. That is not a rounding convention: the unclamped value is genuinely
    negative and a range cannot be negative. The practical consequence is worth
    knowing — with small subgroups an R chart **cannot** signal that the spread
    has *improved*, because there is no lower limit to cross.

## Phase I and Phase II

By default the limits are estimated from the data being plotted. That is what
you do when establishing a chart, and it has a cost worth stating: a sustained
shift drags the centre line towards itself. On a 25-subgroup series with a
shift over the last five, the centre moves from 9.98 to 11.18 — which does not
merely soften the signal on the shifted subgroups, it flags seven *stable* ones
for sitting too far below a centre the shift invented. The chart misattributes
the fault.

Once a process is known to be stable, pass the centre and within-subgroup sigma
from that period:

```python
baseline = xbar_r_chart(stable_period)
today = xbar_r_chart(new_data,
                     center=baseline.location.limits.center,
                     sigma=baseline.sigma_within)
today.phase   # "II"
```

Now the limits cannot move, and only the genuinely shifted subgroups signal.

!!! note "Both halves or neither"
    A known centre combined with a sigma estimated from the data under test is
    neither phase, so capstat refuses it rather than producing limits that
    belong to no defensible chart.

!!! note "No spread, no limits"
    When every range (or moving range, or subgroup standard deviation) is zero
    — a stuck gauge, or a resolution so coarse that repeat readings always
    agree — the estimated sigma is zero and every limit would sit on the centre
    line. A Phase I chart refuses that with a "zero spread" error, as Phase II,
    EWMA, CUSUM and capability refuse a zero sigma. "Zero" is judged against
    the data's own magnitude (a root mean square below about 1e-13 of the
    largest reading), so twenty readings of 3.3 are refused exactly like twenty
    readings of 5.0, although the float mean of the first is one bit off.

The arithmetic is the same in both phases — every limit follows from a centre
and a sigma, and the only question is where those came from. Handed exactly
what it would have estimated, a Phase II chart reproduces the Phase I limits;
that identity is asserted for all three chart pairs.

**Sources.** NIST/SEMATECH §6.3.2 and §6.3.2.1; Montgomery Appendix VI; ASTM
E2587. See [Sources](../validation-sources.md#shewhart-control-charts).

## Time-weighted charts

A Shewhart chart only looks at the current point, so it is slow to notice a
small sustained shift. EWMA and CUSUM accumulate evidence across points and see
those shifts far sooner.

- **`ewma_chart`** — an exponentially weighted moving average, `lambda = 0.2` by
  default, with time-varying limits that widen to their steady state.
- **`cusum_chart`** — accumulates deviations from target, signalling when the
  running sum crosses a decision interval `h`.

Both NIST worked examples are reproduced to the precision of NIST's printed
figures: the EWMA values to 0.005, the CUSUM values, where the rounding of every
earlier input adds up, to 0.03. *Which* group first signals is a decision, not
a value, so it is asserted with no tolerance at all.

### Readings that are not independent

I-MR, EWMA and CUSUM charts assume that one reading says nothing about the next.
capstat measures the lag-1 autocorrelation `r1` of the series and warns
(`control-chart.autocorrelated`, `time-weighted.autocorrelated`) when it lies
outside the 95 % band NIST recommends for testing randomness. The exact
comparison is `abs(r1) > 1.959963984540054 / sqrt(n)`. Equality leaves the
warning off. Use the full returned coefficient for this check, since the
message displays only two decimal places.

The calculation rescales the readings by a power of two and removes any
residual mean before forming the products. At a close decision, capstat
checks whether the readings and mean fit a grid on which all the sums are
exact. Otherwise it recomputes them with integers. The quotient rounds to a
float once. If the root mean square deviation is at most `2**-43` times the
largest absolute reading, the correlation remains undefined.

A drift or a sustained shift raises `r1`; so does a process that changes slowly
compared with how often it is sampled. The caveat cannot tell the two apart.

What it costs, for a stable normal process with autocorrelation ρ: the
moving-range sigma settles at `sigma * sqrt(1 - ρ)`, so the individuals chart's
limits really sit at `3 * sqrt(1 - ρ)` standard deviations. EWMA and CUSUM
accumulate the dependence instead (default settings, target and sigma known):

| ρ | Individuals limits at | False alarms per point | EWMA, readings to a false alarm | CUSUM, same |
|----:|------:|-------:|----:|----:|
| 0   | 3.0 σ | 0.27 % | 560 | 470 |
| 0.2 | 2.7 σ | 0.73 % | 180 | 140 |
| 0.5 | 2.1 σ | 3.4 %  | 60  | 50  |

The first two columns follow from the definition; the run lengths are simulated
(`scripts/simulate_caveats.py`, 1,500 series each) and rounded. The check itself has
limits: at 25 readings it notices ρ = 0.5 in about half of all studies, and on
independent readings it fires in up to 5 %.

**Sources.** NIST/SEMATECH §1.3.3.1 and §1.3.5.12 (autocorrelation), §6.3.2.3 (CUSUM) and §6.3.2.4 (EWMA). See
[Sources](../validation-sources.md#ewma-and-cusum).

## Run rules

A point outside the limits is the only signal a bare Shewhart chart gives, and
it is rarely the one a real process offers first. Processes drift, trend, and
hug the centre line long before they throw a point past 3σ.

Rules are applied **to** a chart, not baked into it — the zones are derived from
the chart's own limits. So `ControlChart.violations` keeps meaning exactly what
it always meant (points beyond the limits, which *is* Nelson rule 1), and
nothing gets reported twice under two names. Each violation carries the point
that completed the pattern *and* the whole window, so a plot can highlight the
run rather than just its last point.

A `k`-of-`m` rule (Nelson 5 and 6, Western Electric 2 and 3) fires as soon as `k`
points meet it, even if fewer than `m` have been plotted: two points beyond 2σ on
one side are two of three whatever the third one is. With fixed limits no signal
of any rule depends on a later point, so a chart extended reading by reading
flags each point when it is made, and never one in hindsight. Limits estimated
from the readings move with every new one, and flags can move with them.

!!! warning "More rules are not free"
    What they cost, on a perfectly stable process with known limits:

    | Rules | Points to the first false alarm, on average | Share of points flagged |
    |---|---:|---:|
    | 3σ limits alone | 370 | 1 in 370 |
    | Nelson 1-4 (the default) | 119 | 1 in 73 |
    | Western Electric 1-4 | 91 | 1 in 62 |
    | Nelson 1-8 | 73 | 1 in 43 |

    The first column is the average run length (ARL) that textbooks compare
    charts by. The second rises faster, because a run that goes on is flagged
    again at every further point. Nelson himself advised against running all
    eight at once. Pass a subset and pick the rules that match the failure you
    are hunting.

    The first row is exact (1 / 0.0027). The others are simulated, not quoted
    from a textbook: 20,000 series and 2,000,000 points per row
    (`scripts/simulate_caveats.py`), with a standard error of about 1 % or less.

### The default: Nelson 1-4

Wherever capstat gives a single verdict -- the web badge, `stability()`, the
CLI's `chart` command and its `--fail-on-signal` exit code -- it applies Nelson
rules 1-4 on the individuals (or means) chart on top of the limits of both
charts. The set can be changed everywhere: the rule picker on the page,
`stability(..., rules=...)`, `"rules"` in the `/compute/stability` request and
`--rules 1,2` (or `--rules none`) on the command line.

Rule 1 uses the chart limits directly. A reading on a limit is inside.
Rule 2 needs nine readings strictly on one side of the centre. Rules 3 and
4 use the ordering of neighbouring readings, so a tie breaks both patterns.
Fourteen alternating readings of `-1e-200` and `1e-200` therefore trigger
rule 4 just as `-1` and `1` do. With the default rules the master is unstable
even if both charts are within limits. The independence warning is separate
and does not decide the verdict.

The price is false alarms, and per *study* it is higher than the per-point rates
above suggest, because a study looks at every point and at both charts. Share of
perfectly stable I-MR studies (normal data, Phase I limits estimated from the
same data) that end with a verdict other than "in control":

| Readings | Limits only (I and MR chart) | Limits + Nelson 1-4 |
|---------:|-----------------------------:|--------------------:|
| 25       | 20 %                         | 26 %                |
| 50       | 37 %                         | 49 %                |
| 100      | 63 %                         | 77 %                |

4,000 simulated studies per row (seed 20261214), so each figure is good to about
one percentage point. Two things follow. A single signal on a long series is
expected even when nothing changed: it is a reason to look at the chart, not
proof of a cause. And most of the alarms come from the limits themselves --
mostly the moving-range chart -- not from the run rules; switching the rules
off buys less quiet than it seems.

**The two standards disagree, and that is useful.** Western Electric rule 4
fires on **eight** consecutive points on one side; Nelson's rule 2 needs
**nine**. A run of exactly eight fires one and not the other — which is exactly
the sequence that would expose an off-by-one in either implementation, and
capstat tests it.

**Sources.** Nelson (1984); Western Electric Statistical Quality Control
Handbook (1956). See [Sources](../validation-sources.md#run-rules).
