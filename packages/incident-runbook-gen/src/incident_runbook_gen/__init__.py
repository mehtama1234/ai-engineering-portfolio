"""Severity classifier and structured AI incident response packet generator."""

from .core import (
    EscalationContact,
    FailureMode,
    IncidentPacket,
    IncidentSignal,
    RollbackStep,
    RollbackStrategy,
    SeverityAssessment,
    SeverityLevel,
    build_escalation_chain,
    build_rollback_steps,
    classify_severity,
    generate_incident_packet,
    incident_from_dict,
    select_rollback_strategy,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "EscalationContact",
    "FailureMode",
    "IncidentPacket",
    "IncidentSignal",
    "RollbackStep",
    "RollbackStrategy",
    "SeverityAssessment",
    "SeverityLevel",
    "build_escalation_chain",
    "build_rollback_steps",
    "classify_severity",
    "generate_incident_packet",
    "incident_from_dict",
    "select_rollback_strategy",
]
