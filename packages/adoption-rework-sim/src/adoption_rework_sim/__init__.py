"""Queueing and human-review simulator for AI adoption rework economics."""

from .core import (
    BreakEvenAnalysis,
    QueueMetrics,
    ReworkComparison,
    SimulationConfig,
    SweepPoint,
    compute_break_even,
    run_comparison,
    simulate_queue,
    sweep_error_rates,
)

__version__ = "0.1.0"

__all__ = [
    "BreakEvenAnalysis",
    "QueueMetrics",
    "ReworkComparison",
    "SimulationConfig",
    "SweepPoint",
    "__version__",
    "compute_break_even",
    "run_comparison",
    "simulate_queue",
    "sweep_error_rates",
]
