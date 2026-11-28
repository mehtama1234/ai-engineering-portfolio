"""bio-assay-loop: Lab-in-the-loop candidate ranker with assay provenance and hit-rate feedback."""

from .core import (
    AssayLoopRanker,
    AssayMeasurement,
    AssayProvenance,
    CandidatePrior,
    HitRateSummary,
    LoopRoundReport,
    ProvenanceAudit,
    RankedCandidate,
    build_demo_loop,
    compute_posterior,
    expected_improvement,
    probability_of_hit,
    wilson_interval,
)

from .extensions import (
    AcquisitionPick,
    BatchAcquisitionSelector,
    BatchNormalizer,
    BatchSelectionResult,
    BatchStats,
    ExperimentHitRateTracker,
    HitRateTrackerReport,
    NormalizedMeasurement,
    NumericCandidate,
    RoundHitRecord,
    run_benchmark,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "AcquisitionPick",
    "AssayLoopRanker",
    "AssayMeasurement",
    "AssayProvenance",
    "BatchAcquisitionSelector",
    "BatchNormalizer",
    "BatchSelectionResult",
    "BatchStats",
    "CandidatePrior",
    "ExperimentHitRateTracker",
    "HitRateSummary",
    "HitRateTrackerReport",
    "LoopRoundReport",
    "NormalizedMeasurement",
    "NumericCandidate",
    "ProvenanceAudit",
    "RankedCandidate",
    "RoundHitRecord",
    "build_demo_loop",
    "compute_posterior",
    "expected_improvement",
    "probability_of_hit",
    "run_benchmark",
    "wilson_interval",
]
