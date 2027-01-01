"""Time the default Nelson rules and the separate lag-1 calculation.

Run from the worktree root with the same Python environment for both trees.
Set the relevant BLAS thread count to 1 before running. For example, on macOS
using Accelerate, with an earlier checkout in $BASE, run

    export VECLIB_MAXIMUM_THREADS=1
    PYTHONPATH=$BASE/packages/capstat-core/src python -B scripts/benchmark_rules.py
    PYTHONPATH=packages/capstat-core/src python -B scripts/benchmark_rules.py

The timer includes building the returned violations and their full windows.
Input generation, chart construction and imports are outside the timer.

Append --lag1-scaling to both commands to isolate lag-1 at two sizes and
measure peak additional traced bytes in separate calls. The float64 input
is already allocated. The trace includes NumPy buffers registered with
tracemalloc and excludes untracked native workspace and process overhead.
"""

from __future__ import annotations

import argparse
import platform
import statistics
import time
import tracemalloc
from collections.abc import Callable
from pathlib import Path

import capstat_core as core
import numpy as np


def _median_ms(run: Callable[[], object], calls: int = 1) -> float:
    run()  # Warm up once before collecting the seven samples.
    samples = []
    for _ in range(7):
        start = time.perf_counter_ns()
        for _ in range(calls):
            run()
        samples.append((time.perf_counter_ns() - start) / calls / 1e6)
    return statistics.median(samples)


def _rules(label: str, points: list[float]) -> None:
    chart = core.ControlChart(
        name="I",
        points=tuple(points),
        limits=core.ControlLimits(center=0.0, lower=-3.0, upper=3.0),
        violations=tuple(i for i, x in enumerate(points) if abs(x) > 3.0),
    )

    def run() -> tuple[core.RuleViolation, ...]:
        return core.nelson_rules(chart, core.DEFAULT_NELSON_RULES)

    print(
        f"Nelson 1-4 {label} n={len(points)} hits={len(run())} {_median_ms(run):.3f} ms"
    )


def _median_peak_bytes(run: Callable[[], object]) -> int:
    """Three separate single-call peaks with a fresh trace each time."""
    peaks = []
    for _ in range(3):
        tracemalloc.start()
        try:
            run()
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        peaks.append(peak)
    return int(statistics.median(peaks))


def _lag1(label: str, points: list[float], *, measure_peak: bool) -> None:
    sample = np.array(points, dtype=np.float64)

    def run() -> float:
        return core.lag1_autocorrelation(sample)

    result = run()
    if label in ("boundary", "boundary-half") and result != 0.2:
        raise ValueError(f"Expected the exact one-fifth case, got {result!r}")
    elapsed = _median_ms(run, 5)
    memory = f" peak_bytes={_median_peak_bytes(run)}" if measure_peak else ""
    print(f"lag-1 {label} n={len(points)} r={result!r} {elapsed:.4f} ms{memory}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--lag1-scaling", action="store_true", help="Time and trace lag-1 only."
    )
    args = parser.parse_args()
    if tracemalloc.is_tracing():
        parser.error("Start Python without tracing to keep the timer independent.")
    print(f"Python {platform.python_version()}, numpy {np.__version__}")
    print(Path(core.__file__).resolve())
    if args.lag1_scaling:
        # Check that this build registers NumPy data buffers with tracemalloc.
        control = _median_peak_bytes(lambda: np.empty(65536, dtype=np.float64))
        if control < 65536 * 8:
            parser.error("NumPy data buffers are absent from this trace.")
        print(f"float64[65536] control peak_bytes={control}")
    else:
        _rules("normal", np.random.default_rng(8170).standard_normal(8000).tolist())
        _rules("alternating", [1.0, -1.0] * 4000)

    # Each block has zero mean and a zero at its end. Repetition therefore
    # preserves the exact lag-1 quotient of 1/5 at the normality threshold.
    block = [-7.0, -2.0, -2.0, 8.0, 3.0, 0.0, 0.0, 0.0]
    sizes = (8192, 65536) if args.lag1_scaling else (8192,)
    for n in sizes:
        normal = np.random.default_rng(42).standard_normal(n).tolist()
        _lag1("normal", normal, measure_peak=args.lag1_scaling)
        _lag1("boundary", block * (n // len(block)), measure_peak=args.lag1_scaling)
        if args.lag1_scaling:
            # Both factors preserve the exact quotient. Only the finer grid
            # needs the full rational fallback. Older versions can round
            # this case above the threshold, so print every returned digit.
            for label, factor in (("half", 0.5), ("fine", 1.0 + 2.0**-40)):
                points = [x * factor for x in block] * (n // len(block))
                _lag1(f"boundary-{label}", points, measure_peak=True)


if __name__ == "__main__":
    main()
