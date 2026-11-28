"""Probabilistic load-forecasting and battery-dispatch optimizer."""

from .core import (
    BatterySpec,
    DispatchPlan,
    DispatchStep,
    ForecastInput,
    GridConstraints,
    HistoricalInterval,
    ProbabilisticLoadForecaster,
    ProbabilisticLoadPoint,
    build_synthetic_history,
    optimize_dispatch,
    run_demo_scenario,
)

from .extensions import (
    CounterfactualBaselineMetrics,
    CounterfactualSavingsReport,
    CycleDegradationModel,
    HorizonEvaluationRow,
    RecedingHorizonConfig,
    RecedingHorizonPlan,
    RecedingHorizonScheduler,
    RecedingStepRecord,
    compare_horizons,
    run_benchmark,
    schedule_receding_horizon,
)

__version__ = "0.2.0"

__all__ = [
    "BatterySpec",
    "CounterfactualBaselineMetrics",
    "CounterfactualSavingsReport",
    "CycleDegradationModel",
    "DispatchPlan",
    "DispatchStep",
    "ForecastInput",
    "GridConstraints",
    "HistoricalInterval",
    "HorizonEvaluationRow",
    "ProbabilisticLoadForecaster",
    "ProbabilisticLoadPoint",
    "RecedingHorizonConfig",
    "RecedingHorizonPlan",
    "RecedingHorizonScheduler",
    "RecedingStepRecord",
    "__version__",
    "build_synthetic_history",
    "compare_horizons",
    "optimize_dispatch",
    "run_benchmark",
    "run_demo_scenario",
    "schedule_receding_horizon",
]
