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

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "AssayLoopRanker",
    "AssayMeasurement",
    "AssayProvenance",
    "CandidatePrior",
    "HitRateSummary",
    "LoopRoundReport",
    "ProvenanceAudit",
    "RankedCandidate",
    "build_demo_loop",
    "compute_posterior",
    "expected_improvement",
    "probability_of_hit",
    "wilson_interval",
]
