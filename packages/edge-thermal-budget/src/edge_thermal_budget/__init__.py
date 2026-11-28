"""Edge-AI power, thermal throttling, and latency budget planner."""

from .core import (
    AcceleratorSpec,
    BudgetPlanResult,
    StageMetrics,
    ThermalProfile,
    ThermalStep,
    WorkloadStage,
    build_demo_scenario,
    compute_clock_scale,
    evaluate_stage,
    recommend_max_hz_scale,
    simulate_thermal_budget,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "AcceleratorSpec",
    "BudgetPlanResult",
    "StageMetrics",
    "ThermalProfile",
    "ThermalStep",
    "WorkloadStage",
    "build_demo_scenario",
    "compute_clock_scale",
    "evaluate_stage",
    "recommend_max_hz_scale",
    "simulate_thermal_budget",
]
