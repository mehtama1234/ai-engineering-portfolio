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

__version__ = "0.1.0"

__all__ = [
    "BatterySpec",
    "DispatchPlan",
    "DispatchStep",
    "ForecastInput",
    "GridConstraints",
    "HistoricalInterval",
    "ProbabilisticLoadForecaster",
    "ProbabilisticLoadPoint",
    "__version__",
    "build_synthetic_history",
    "optimize_dispatch",
    "run_demo_scenario",
]
