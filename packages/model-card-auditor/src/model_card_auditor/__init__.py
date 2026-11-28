"""Model Card Auditor: schema and governance validator for AI model cards."""

from .core import (
    AuditFinding,
    AuditPolicy,
    AuditReport,
    RegistryAuditSummary,
    audit_model_card,
    audit_registry,
    sample_model_cards,
)
from .extensions import (
    EU_ANNEX_III_HIGH_RISK_DOMAINS,
    EU_PROHIBITED_DOMAINS,
    ControlCheckResult,
    ControlMappingReport,
    StalenessAlert,
    StalenessDigest,
    StalenessPolicy,
    build_signed_attestation,
    classify_eu_ai_act_risk,
    evaluate_regulatory_controls,
    evaluate_staleness_alerts,
    generate_staleness_digest,
    run_benchmark,
    verify_signed_attestation,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "AuditFinding",
    "AuditPolicy",
    "AuditReport",
    "RegistryAuditSummary",
    "audit_model_card",
    "audit_registry",
    "sample_model_cards",
    "EU_ANNEX_III_HIGH_RISK_DOMAINS",
    "EU_PROHIBITED_DOMAINS",
    "ControlCheckResult",
    "ControlMappingReport",
    "StalenessAlert",
    "StalenessDigest",
    "StalenessPolicy",
    "build_signed_attestation",
    "classify_eu_ai_act_risk",
    "evaluate_regulatory_controls",
    "evaluate_staleness_alerts",
    "generate_staleness_digest",
    "run_benchmark",
    "verify_signed_attestation",
]
