"""Goal-Structuring-Notation (GSN) safety-case builder and validator."""

from .core import (
    EvidenceStatus,
    GSNLink,
    GSNNode,
    Hazard,
    HazardSeverity,
    HazardTrace,
    LinkType,
    Mitigation,
    NodeType,
    SafetyCase,
    Severity,
    ValidationIssue,
    ValidationReport,
    build_demo_safety_case,
    validate_safety_case,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "EvidenceStatus",
    "GSNLink",
    "GSNNode",
    "Hazard",
    "HazardSeverity",
    "HazardTrace",
    "LinkType",
    "Mitigation",
    "NodeType",
    "SafetyCase",
    "Severity",
    "ValidationIssue",
    "ValidationReport",
    "build_demo_safety_case",
    "validate_safety_case",
]
