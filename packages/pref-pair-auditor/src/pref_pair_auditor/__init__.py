"""Audit human and synthetic preference pairs for quality and bias."""

from .core import (
    AgreementReport,
    AnnotatorStats,
    AuditConfig,
    AuditReport,
    FlipGroup,
    LabelFlipReport,
    LengthBiasReport,
    PreferencePair,
    SourceSummary,
    TieReport,
    audit_preference_pairs,
    build_demo_dataset,
    load_pairs_from_file,
    load_pairs_from_json,
    load_pairs_from_jsonl,
)
from .extensions import (
    AnnotatorConfusionMatrix,
    AnnotatorPairConfusion,
    DebiasedSubsetResult,
    TransitivityCycle,
    TransitivityReport,
    build_benchmark_dataset,
    compute_annotator_confusion_matrix,
    detect_transitivity_violations,
    run_benchmark,
    sample_debiased_subset,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "AgreementReport",
    "AnnotatorConfusionMatrix",
    "AnnotatorPairConfusion",
    "AnnotatorStats",
    "AuditConfig",
    "AuditReport",
    "DebiasedSubsetResult",
    "FlipGroup",
    "LabelFlipReport",
    "LengthBiasReport",
    "PreferencePair",
    "SourceSummary",
    "TieReport",
    "TransitivityCycle",
    "TransitivityReport",
    "audit_preference_pairs",
    "build_benchmark_dataset",
    "build_demo_dataset",
    "compute_annotator_confusion_matrix",
    "detect_transitivity_violations",
    "load_pairs_from_file",
    "load_pairs_from_json",
    "load_pairs_from_jsonl",
    "run_benchmark",
    "sample_debiased_subset",
]

