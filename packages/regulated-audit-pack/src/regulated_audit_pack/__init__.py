"""Immutable hash-chained audit log assembler for regulated AI systems."""

from .core import (
    EVENT_TYPES,
    GENESIS_HASH,
    RISK_TIERS,
    AuditEntry,
    AuditError,
    AuditLedger,
    AuditPack,
    PackSummary,
    VerificationIssue,
    VerificationReport,
    build_demo_pack,
    canonical_json,
    compute_entry_hash,
    compute_merkle_root,
    compute_sha256,
    verify_chain,
    verify_pack,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "EVENT_TYPES",
    "GENESIS_HASH",
    "RISK_TIERS",
    "AuditEntry",
    "AuditError",
    "AuditLedger",
    "AuditPack",
    "PackSummary",
    "VerificationIssue",
    "VerificationReport",
    "build_demo_pack",
    "canonical_json",
    "compute_entry_hash",
    "compute_merkle_root",
    "compute_sha256",
    "verify_chain",
    "verify_pack",
]
