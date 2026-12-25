# API reference

Generated from the docstrings. For the reasoning behind each method — when it
applies and how it misleads — see [Methods](methods/index.md).

## Warnings

Every report carries its warnings as `Caveat` objects: a string that reads as the
message, with a stable `.code` a program can branch on.

::: capstat_core.Caveat

## Descriptive statistics

::: capstat_core.describe
::: capstat_core.DescriptiveSummary
::: capstat_core.mean
::: capstat_core.variance
::: capstat_core.std_dev
::: capstat_core.skewness
::: capstat_core.kurtosis
::: capstat_core.lag1_autocorrelation

## Robust statistics

::: capstat_core.median
::: capstat_core.mad
::: capstat_core.MAD_NORMAL_CONSISTENCY
::: capstat_core.iqr
::: capstat_core.trimmed_mean
::: capstat_core.winsorized_mean

## Normality

::: capstat_core.assess_normality
::: capstat_core.NormalityAssessment
::: capstat_core.NormalityTestResult
::: capstat_core.anderson_darling
::: capstat_core.shapiro_wilk
::: capstat_core.anderson_darling_pvalue

## Capability

::: capstat_core.capability
::: capstat_core.CapabilityReport
::: capstat_core.analyze_capability
::: capstat_core.CapabilityAnalysis
::: capstat_core.box_cox_capability
::: capstat_core.BoxCoxCapability
::: capstat_core.percentile_capability
::: capstat_core.PercentileCapability
::: capstat_core.fit_distribution
::: capstat_core.DistributionFit

## Control charts

::: capstat_core.xbar_r_chart
::: capstat_core.xbar_s_chart
::: capstat_core.i_mr_chart
::: capstat_core.ChartPair
::: capstat_core.ControlChart
::: capstat_core.ControlLimits

## Time-weighted charts

::: capstat_core.ewma_chart
::: capstat_core.EwmaChart
::: capstat_core.cusum_chart
::: capstat_core.CusumChart

## Run rules

::: capstat_core.nelson_rules
::: capstat_core.western_electric_rules
::: capstat_core.RuleViolation
::: capstat_core.NELSON_RULES
::: capstat_core.DEFAULT_NELSON_RULES
::: capstat_core.WESTERN_ELECTRIC_RULES

## Measurement systems

::: capstat_core.gage_rr
::: capstat_core.gage_rr_range
::: capstat_core.GageRRReport
::: capstat_core.bias
::: capstat_core.BiasReport
::: capstat_core.linearity
::: capstat_core.LinearityReport
::: capstat_core.stability
::: capstat_core.StabilityReport

## Acceptance sampling

::: capstat_core.SamplingPlan
::: capstat_core.design_single_sampling_plan
::: capstat_core.evaluate_plan
::: capstat_core.SamplingPlanReport
::: capstat_core.inspect_lot
::: capstat_core.LotDecision
::: capstat_core.probability_of_acceptance
::: capstat_core.quality_for_acceptance
::: capstat_core.oc_curve
::: capstat_core.OCCurve
::: capstat_core.average_outgoing_quality
::: capstat_core.aoq_limit
::: capstat_core.AOQLimit
::: capstat_core.average_total_inspection
::: capstat_core.apply_switching_rules
::: capstat_core.SwitchingRules
::: capstat_core.LotResult
::: capstat_core.SchemeHistory
::: capstat_core.SchemeStep
::: capstat_core.InspectionSeverity

## Constants

::: capstat_core.d2
::: capstat_core.d3
::: capstat_core.d2_star
::: capstat_core.c4
::: capstat_core.A2
::: capstat_core.A3
::: capstat_core.B3
::: capstat_core.B4
::: capstat_core.D3
::: capstat_core.D4
::: capstat_core.E2
