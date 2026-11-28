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

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "AgreementReport",
    "AnnotatorStats",
    "AuditConfig",
    "AuditReport",
    "FlipGroup",
    "LabelFlipReport",
    "LengthBiasReport",
    "PreferencePair",
    "SourceSummary",
    "TieReport",
    "audit_preference_pairs",
    "build_demo_dataset",
    "load_pairs_from_file",
    "load_pairs_from_json",
    "load_pairs_from_jsonl",
]
