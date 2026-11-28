"""Deterministic PII detector and reversible pseudonymizer."""

from .core import (
    GateDecision,
    GatePolicy,
    GateReport,
    PiiMatch,
    PiiRedactionGate,
    PiiType,
    PseudonymVault,
    card_network,
    iban_check,
    is_valid_jwt,
    luhn_check,
    shannon_entropy,
)
from .extensions import (
    HmacPseudonymVault,
    RehydrationPolicy,
    RehydrationReport,
    VaultEntry,
    VaultIntegrityError,
    run_benchmark,
    safe_rehydrate,
)

__version__ = "0.2.0"

__all__ = [
    "__version__",
    "GateDecision",
    "GatePolicy",
    "GateReport",
    "HmacPseudonymVault",
    "PiiMatch",
    "PiiRedactionGate",
    "PiiType",
    "PseudonymVault",
    "RehydrationPolicy",
    "RehydrationReport",
    "VaultEntry",
    "VaultIntegrityError",
    "card_network",
    "iban_check",
    "is_valid_jwt",
    "luhn_check",
    "run_benchmark",
    "safe_rehydrate",
    "shannon_entropy",
]
