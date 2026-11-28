"""Deterministic PII detector and reversible pseudonymizer."""

from .core import (
    GateDecision,
    GatePolicy,
    GateReport,
    PiiMatch,
    PiiRedactionGate,
    PiiType,
    PseudonymVault,
    luhn_check,
    shannon_entropy,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "GateDecision",
    "GatePolicy",
    "GateReport",
    "PiiMatch",
    "PiiRedactionGate",
    "PiiType",
    "PseudonymVault",
    "luhn_check",
    "shannon_entropy",
]
