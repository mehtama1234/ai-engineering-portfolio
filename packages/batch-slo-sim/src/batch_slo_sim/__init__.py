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
from batch_slo_sim.extensions import (
    BurstyWorkloadConfig,
    ChunkedPrefillConfig,
    ChunkedPrefillScheduler,
    ChunkedPrefillStep,
    DisaggregatedEngineConfig,
    DisaggregatedSimulationResult,
    SLOAttainmentCurve,
    SLOAttainmentPoint,
    compute_slo_attainment_curve,
    generate_bursty_poisson_workload,
    run_benchmark,
    simulate_chunked_prefill,
    simulate_disaggregated_serving,
)

__version__ = "0.2.0"

__all__ = [
    "__version__",
    "BatchEngineConfig",
    "BurstyWorkloadConfig",
    "ChunkedPrefillConfig",
    "ChunkedPrefillScheduler",
    "ChunkedPrefillStep",
    "DisaggregatedEngineConfig",
    "DisaggregatedSimulationResult",
    "InferenceRequest",
    "LatencyStats",
    "LoadSweepPoint",
    "RequestMetrics",
    "SLOAttainmentCurve",
    "SLOAttainmentPoint",
    "SLOTargets",
    "SimulationResult",
    "compute_slo_attainment_curve",
    "generate_bursty_poisson_workload",
    "generate_poisson_workload",
    "percentile",
    "run_benchmark",
    "run_load_sweep",
    "simulate_chunked_prefill",
    "simulate_continuous_batching",
    "simulate_disaggregated_serving",
]

