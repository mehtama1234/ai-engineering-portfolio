"""Discrete-event continuous-batching LLM inference simulator."""

from batch_slo_sim.core import (
    BatchEngineConfig,
    InferenceRequest,
    LatencyStats,
    LoadSweepPoint,
    RequestMetrics,
    SLOTargets,
    SimulationResult,
    generate_poisson_workload,
    percentile,
    run_load_sweep,
    simulate_continuous_batching,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "BatchEngineConfig",
    "InferenceRequest",
    "LatencyStats",
    "LoadSweepPoint",
    "RequestMetrics",
    "SLOTargets",
    "SimulationResult",
    "generate_poisson_workload",
    "percentile",
    "run_load_sweep",
    "simulate_continuous_batching",
]
