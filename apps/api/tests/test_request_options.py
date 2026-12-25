"""Every optional request field reaches the core (T-0111, TQ-12).

A handler that forgets one keyword answers 200 with plausible numbers computed
under a default the caller did not ask for. Eighteen of twenty-four such
omissions passed the suite, because the tests posted mostly defaults. So each
row below posts one non-default value and requires two things: the whole
response equals the core called with that value, and it differs from the
response without it -- otherwise the row would prove nothing.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import pytest
from capstat_api import schemas
from capstat_core import (
    ControlChart,
    ControlLimits,
    LotResult,
    SamplingPlan,
    SwitchingRules,
    analyze_capability,
    apply_switching_rules,
    bias,
    capability,
    cusum_chart,
    design_single_sampling_plan,
    evaluate_plan,
    ewma_chart,
    gage_rr,
    gage_rr_range,
    i_mr_chart,
    inspect_lot,
    linearity,
    nelson_rules,
    oc_curve,
    stability,
    western_electric_rules,
    xbar_r_chart,
    xbar_s_chart,
)
from fastapi.testclient import TestClient
from pydantic import BaseModel

Json = dict[str, Any]

SERIES = [9.8, 10.1, 10.0, 9.9, 10.2, 10.0, 9.7, 10.1, 10.3, 9.9, 10.0, 11.2]
GROUPS = [[9.8, 10.1, 10.0], [9.9, 10.2, 10.1], [9.7, 10.1, 10.3], [9.9, 10.0, 10.4]]
SKEWED = [0.4, 0.5, 0.6, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.3, 1.5, 1.8, 2.2, 2.9, 4.1]
GAGE = [
    [[1.0, 1.1], [1.2, 1.1], [0.9, 1.0]],
    [[2.0, 2.2], [2.3, 2.1], [2.0, 1.9]],
    [[3.1, 3.0], [3.2, 3.4], [2.9, 3.0]],
    [[4.0, 4.1], [4.4, 4.2], [3.8, 4.0]],
]
MASTERS = [2.0, 4.0, 6.0]
MASTER_READINGS = [[2.1, 2.0, 2.1], [4.1, 4.2, 4.0], [6.3, 6.1, 6.2]]
LIMITS: Json = {"lsl": 9.0, "usl": 11.5}
WIDE: Json = {"lsl": 0.05, "usl": 9.0}
BASELINE: Json = {"center": 10.0, "sigma": 0.15}
POINTS = [0.5] * 9 + [3.5]
CHART = ControlChart(
    name="chart",
    points=tuple(POINTS),
    limits=ControlLimits(center=0.0, lower=-3.0, upper=3.0),
    violations=(),
)
RULES_BODY = {
    "points": POINTS,
    "limits": {"center": 0.0, "lower": -3.0, "upper": 3.0},
}
PLAN = SamplingPlan(sample_size=20, acceptance_number=1)
LOT_PLAN = SamplingPlan(sample_size=20, acceptance_number=1, lot_size=100)
PLAN_BODY = {"sample_size": 20, "acceptance_number": 1}
LOT_BODY = {**PLAN_BODY, "lot_size": 100}
LEVELS: Json = {"aql": 0.02, "ltpd": 0.2}
REJECTS = [{"accepted": False}] * 3
ACCEPTS = [{"accepted": True}] * 16

# id -> (endpoint, body without the option, the option, response model, core call)
Row = tuple[str, Json, Json, type[BaseModel], Callable[[Json], Any]]
ROWS: dict[str, Row] = {
    "capability-target": (
        "capability",
        {"data": GROUPS, **LIMITS},
        {"target": 10.4},
        schemas.CapabilityReportOut,
        lambda o: capability(GROUPS, **LIMITS, **o),
    ),
    "capability-within-method": (
        "capability",
        {"data": GROUPS, **LIMITS},
        {"within_method": "sbar_c4"},
        schemas.CapabilityReportOut,
        lambda o: capability(GROUPS, **LIMITS, **o),
    ),
    "capability-alpha": (
        "capability",
        {"data": GROUPS, **LIMITS},
        {"alpha": 0.9999},
        schemas.CapabilityReportOut,
        lambda o: capability(GROUPS, **LIMITS, **o),
    ),
    "analyze-target": (
        "capability/analyze",
        {"data": SERIES[:-1], **LIMITS},
        {"target": 10.4},
        schemas.CapabilityAnalysisOut,
        lambda o: analyze_capability(SERIES[:-1], **LIMITS, **o),
    ),
    "analyze-alpha": (
        "capability/analyze",
        {"data": SKEWED, **WIDE},
        {"alpha": 1e-6},
        schemas.CapabilityAnalysisOut,
        lambda o: analyze_capability(SKEWED, **WIDE, **o),
    ),
    "gage-tolerance": (
        "gage-rr",
        {"data": GAGE},
        {"tolerance": 3.0},
        schemas.GageRRReportOut,
        lambda o: gage_rr(GAGE, **o),
    ),
    "gage-multiplier": (
        "gage-rr",
        {"data": GAGE, "tolerance": 3.0},
        {"study_var_multiplier": 5.15},
        schemas.GageRRReportOut,
        lambda o: gage_rr(GAGE, tolerance=3.0, **o),
    ),
    "gage-interaction-alpha": (
        "gage-rr",
        {"data": GAGE},
        {"interaction_alpha": 0.9999},
        schemas.GageRRReportOut,
        lambda o: gage_rr(GAGE, **o),
    ),
    "gage-range-tolerance": (
        "gage-rr",
        {"data": GAGE, "method": "average_range"},
        {"tolerance": 3.0},
        schemas.GageRRReportOut,
        lambda o: gage_rr_range(GAGE, **o),
    ),
    "gage-range-multiplier": (
        "gage-rr",
        {"data": GAGE, "method": "average_range", "tolerance": 3.0},
        {"study_var_multiplier": 5.15},
        schemas.GageRRReportOut,
        lambda o: gage_rr_range(GAGE, tolerance=3.0, **o),
    ),
    "bias-alpha": (
        "bias",
        {"measurements": SERIES, "reference": 10.0},
        {"alpha": 0.2},
        schemas.BiasReportOut,
        lambda o: bias(SERIES, 10.0, **o),
    ),
    "linearity-alpha": (
        "linearity",
        {"references": MASTERS, "measurements": MASTER_READINGS},
        {"alpha": 0.2},
        schemas.LinearityReportOut,
        lambda o: linearity(MASTERS, MASTER_READINGS, **o),
    ),
    "linearity-process-variation": (
        "linearity",
        {"references": MASTERS, "measurements": MASTER_READINGS},
        {"process_variation": 6.0},
        schemas.LinearityReportOut,
        lambda o: linearity(MASTERS, MASTER_READINGS, **o),
    ),
    "stability-rules": (
        "stability",
        {"measurements": SERIES},
        {"rules": [2]},
        schemas.StabilityReportOut,
        lambda o: stability(SERIES, **o),
    ),
    "i-mr-baseline": (
        "control-chart/i-mr",
        {"data": SERIES},
        BASELINE,
        schemas.ChartPairOut,
        lambda o: i_mr_chart(SERIES, **o),
    ),
    "xbar-r-baseline": (
        "control-chart/xbar-r",
        {"subgroups": GROUPS},
        BASELINE,
        schemas.ChartPairOut,
        lambda o: xbar_r_chart(GROUPS, **o),
    ),
    "xbar-s-baseline": (
        "control-chart/xbar-s",
        {"subgroups": GROUPS},
        BASELINE,
        schemas.ChartPairOut,
        lambda o: xbar_s_chart(GROUPS, **o),
    ),
    **{
        f"ewma-{next(iter(option))}": (
            "control-chart/ewma",
            {"data": SERIES},
            option,
            schemas.EwmaChartOut,
            lambda o: ewma_chart(SERIES, **o),
        )
        for option in (
            {"target": 10.0},
            {"sigma": 0.15},
            {"lmbda": 0.4},
            {"L": 2.5},
            {"time_varying_limits": False},
        )
    },
    **{
        f"cusum-{next(iter(option))}": (
            "control-chart/cusum",
            {"data": SERIES},
            option,
            schemas.CusumChartOut,
            lambda o: cusum_chart(SERIES, **o),
        )
        for option in ({"target": 10.0}, {"sigma": 0.15}, {"k": 0.25}, {"h": 4.0})
    },
    "evaluate-model": (
        "acceptance-sampling/evaluate",
        {"plan": LOT_BODY, **LEVELS},
        {"model": "hypergeometric"},
        schemas.SamplingPlanReportOut,
        lambda o: evaluate_plan(LOT_PLAN, **LEVELS, **o),
    ),
    "evaluate-lot-size": (
        "acceptance-sampling/evaluate",
        {"plan": PLAN_BODY, **LEVELS},
        {"plan": LOT_BODY},
        schemas.SamplingPlanReportOut,
        lambda _: evaluate_plan(LOT_PLAN, **LEVELS),
    ),
    "design-producer-risk": (
        "acceptance-sampling/design",
        LEVELS,
        {"producer_risk": 0.2},
        schemas.SamplingPlanOut,
        lambda o: design_single_sampling_plan(**LEVELS, **o),
    ),
    "design-consumer-risk": (
        "acceptance-sampling/design",
        LEVELS,
        {"consumer_risk": 0.02},
        schemas.SamplingPlanOut,
        lambda o: design_single_sampling_plan(**LEVELS, **o),
    ),
    "design-model": (
        "acceptance-sampling/design",
        LEVELS,
        {"model": "poisson"},
        schemas.SamplingPlanOut,
        lambda o: design_single_sampling_plan(**LEVELS, **o),
    ),
    "design-lot-size": (
        "acceptance-sampling/design",
        LEVELS,
        {"lot_size": 5000},
        schemas.SamplingPlanOut,
        lambda o: design_single_sampling_plan(**LEVELS, **o),
    ),
    "oc-model": (
        "acceptance-sampling/oc-curve",
        {"plan": PLAN_BODY},
        {"model": "poisson"},
        schemas.OCCurveOut,
        lambda o: oc_curve(PLAN, **o),
    ),
    "oc-grid": (
        "acceptance-sampling/oc-curve",
        {"plan": PLAN_BODY},
        {"fraction_defective": [0.01, 0.05]},
        schemas.OCCurveOut,
        lambda o: oc_curve(PLAN, **o),
    ),
    "inspect-model": (
        "acceptance-sampling/inspect",
        {"plan": PLAN_BODY, "defectives": 1},
        {"model": "poisson"},
        schemas.LotDecisionOut,
        lambda o: inspect_lot(PLAN, 1, **o),
    ),
    "switching-start": (
        "acceptance-sampling/switching-rules",
        {"lots": ACCEPTS},
        {"start": "tightened"},
        schemas.SchemeHistoryOut,
        lambda o: apply_switching_rules([True] * 16, **o),
    ),
    "switching-authorised": (
        "acceptance-sampling/switching-rules",
        {"lots": ACCEPTS, "acceptance_number": 1},
        {"reduced_inspection_authorised": True},
        schemas.SchemeHistoryOut,
        lambda o: apply_switching_rules([True] * 16, acceptance_number=1, **o),
    ),
    "switching-acceptance-number": (
        "acceptance-sampling/switching-rules",
        {"lots": ACCEPTS},
        {"acceptance_number": 1},
        schemas.SchemeHistoryOut,
        lambda o: apply_switching_rules([True] * 16, **o),
    ),
    "switching-tighter-aql": (
        "acceptance-sampling/switching-rules",
        {"lots": [{"accepted": True}]},
        {"lots": [{"accepted": True, "accepted_at_tighter_aql": True}]},
        schemas.SchemeHistoryOut,
        lambda _: apply_switching_rules([LotResult(True, True)]),
    ),
    "switching-rules": (
        "acceptance-sampling/switching-rules",
        {"lots": REJECTS},
        {"rules": {"tighten_on_non_acceptable": 3}},
        schemas.SchemeHistoryOut,
        lambda o: apply_switching_rules(
            [False] * 3, rules=SwitchingRules(**o["rules"])
        ),
    ),
}


@pytest.mark.parametrize("row", sorted(ROWS))
def test_the_option_reaches_the_core(client: TestClient, row: str) -> None:
    endpoint, body, option, model, core = ROWS[row]
    without = client.post(f"/compute/{endpoint}", json=body)
    given = client.post(f"/compute/{endpoint}", json={**body, **option})
    assert (without.status_code, given.status_code) == (200, 200), given.text
    assert given.json() == json.loads(
        model.model_validate(core(option)).model_dump_json()
    )
    assert given.json() != without.json(), "this option changes nothing here"


@pytest.mark.parametrize(
    ("path", "core"),
    [("nelson", nelson_rules), ("western-electric", western_electric_rules)],
)
def test_the_rule_selection_reaches_the_core(
    client: TestClient, path: str, core: Callable[..., tuple[Any, ...]]
) -> None:
    every = client.post(f"/compute/rules/{path}", json=RULES_BODY).json()
    only = client.post(f"/compute/rules/{path}", json={**RULES_BODY, "rules": [1]})
    assert [(v["rule"], v["point"]) for v in only.json()] == [(1, 9)]
    assert [(v["rule"], v["point"]) for v in every] == [
        (v.rule, v.point) for v in core(CHART)
    ]
    assert len(every) > 1
