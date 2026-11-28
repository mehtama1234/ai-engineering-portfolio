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
from .extensions import (
    AmbientSpike,
    BurstEnvelopeWindow,
    DVFSStep,
    FPSEnvelopeReport,
    RCNetworkSimulationResult,
    RCNetworkStep,
    RCThermalNetwork,
    build_default_rc_scenario,
    compute_fps_envelope,
    evaluate_ambient_c,
    run_benchmark,
    simulate_rc_network_transient,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "AcceleratorSpec",
    "AmbientSpike",
    "BudgetPlanResult",
    "BurstEnvelopeWindow",
    "DVFSStep",
    "FPSEnvelopeReport",
    "RCNetworkSimulationResult",
    "RCNetworkStep",
    "RCThermalNetwork",
    "StageMetrics",
    "ThermalProfile",
    "ThermalStep",
    "WorkloadStage",
    "build_default_rc_scenario",
    "build_demo_scenario",
    "compute_clock_scale",
    "compute_fps_envelope",
    "evaluate_ambient_c",
    "evaluate_stage",
    "recommend_max_hz_scale",
    "run_benchmark",
    "simulate_rc_network_transient",
    "simulate_thermal_budget",
]
