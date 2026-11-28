"""Deterministic release-gate runner with locked holdouts and slice metrics."""

from eval_gate.core import (
    CandidateRun,
    ComparisonOp,
    GateDecision,
    GatePolicy,
    GateRule,
    HoldoutDataset,
    HoldoutExample,
    HoldoutIntegrityError,
    PredictionRecord,
    ReleaseGateReport,
    RuleEvaluation,
    Severity,
    SliceMetrics,
    build_demo_scenario,
    compute_slice_metrics,
    evaluate_release_gate,
    load_bundle_from_dict,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "CandidateRun",
    "ComparisonOp",
    "GateDecision",
    "GatePolicy",
    "GateRule",
    "HoldoutDataset",
    "HoldoutExample",
    "HoldoutIntegrityError",
    "PredictionRecord",
    "ReleaseGateReport",
    "RuleEvaluation",
    "Severity",
    "SliceMetrics",
    "build_demo_scenario",
    "compute_slice_metrics",
    "evaluate_release_gate",
    "load_bundle_from_dict",
]
