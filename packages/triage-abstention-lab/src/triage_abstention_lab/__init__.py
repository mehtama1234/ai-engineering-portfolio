"""Selective-prediction threshold optimizer trading coverage against false-negative risk via abstention."""

from .core import (
    AbstentionCostConfig,
    OptimizationResult,
    PolicyMetrics,
    TriageCase,
    compute_aurc,
    evaluate_policy,
    generate_demo_dataset,
    optimize_thresholds,
    risk_coverage_frontier,
    wilson_upper_bound,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "AbstentionCostConfig",
    "OptimizationResult",
    "PolicyMetrics",
    "TriageCase",
    "compute_aurc",
    "evaluate_policy",
    "generate_demo_dataset",
    "optimize_thresholds",
    "risk_coverage_frontier",
    "wilson_upper_bound",
]
