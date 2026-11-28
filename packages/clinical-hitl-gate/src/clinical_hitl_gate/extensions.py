"""Production extensions for clinical-hitl-gate: two-person critical escalation,
SLA timeout alerting, override-reason taxonomy capture, FHIR-shaped JSON export,
and deterministic scale benchmarking.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
import hashlib
import json
import time
from typing import Any, Sequence

from .core import (
    ClinicalCase,
    ClinicalHitlGate,
    PolicyViolationError,
    ReviewDecision,
    ReviewState,
    RiskTier,
    TERMINAL_STATES,
    verify_audit_chain,
)


def _sha256_hex(payload: dict[str, Any]) -> str:
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _epoch_to_iso8601(epoch_seconds: int) -> str:
    return datetime.fromtimestamp(epoch_seconds, tz=timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )


# ---------------------------------------------------------------------------
# 1. Two-Person Signoff Escalation for Critical Severity
# ---------------------------------------------------------------------------


class TwoPersonEscalationStatus(str, Enum):
    """Status of mandatory two-person signoff governance."""

    NOT_REQUIRED = "not_required"
    AWAITING_PRIMARY = "awaiting_primary"
    AWAITING_COSIGNER = "awaiting_cosigner"
    SATISFIED = "satisfied"
    BREACHED = "breached"


@dataclass(frozen=True)
class TwoPersonEscalationPolicy:
    """Governance rules for two-person signoff escalation on critical cases."""

    require_two_attendings_for_critical: bool = False
    require_distinct_roles: bool = False
    cosign_window_seconds: int = 900
    strict_cosign_window: bool = False

    def __post_init__(self) -> None:
        if self.cosign_window_seconds <= 0:
            raise ValueError("cosign_window_seconds must be positive")


@dataclass(frozen=True)
class TwoPersonSignoffReceipt:
    """Deterministic governance receipt for two-person signoff tracking."""

    case_id: str
    risk_tier: RiskTier
    status: TwoPersonEscalationStatus
    primary_clinician_id: str | None
    primary_role: str | None
    cosigner_clinician_id: str | None
    cosigner_role: str | None
    escalated: bool
    escalation_reasons: tuple[str, ...]
    cosign_elapsed_seconds: int | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "case_id": self.case_id,
            "risk_tier": self.risk_tier.value,
            "status": self.status.value,
            "primary_clinician_id": self.primary_clinician_id,
            "primary_role": self.primary_role,
            "cosigner_clinician_id": self.cosigner_clinician_id,
            "cosigner_role": self.cosigner_role,
            "escalated": self.escalated,
            "escalation_reasons": list(self.escalation_reasons),
            "cosign_elapsed_seconds": self.cosign_elapsed_seconds,
        }


class TwoPersonEscalationEngine:
    """Enforces two-person signoff escalation invariants for critical severity cases."""

    def __init__(self, policy: TwoPersonEscalationPolicy | None = None) -> None:
        self.policy = policy or TwoPersonEscalationPolicy()

    def evaluate_status(
        self,
        case: ClinicalCase,
        *,
        now_epoch: int,
        attending_roles: Sequence[str] = ("MD", "DO"),
    ) -> TwoPersonSignoffReceipt:
        """Compute deterministic two-person escalation status for a case."""
        if now_epoch < case.created_epoch:
            raise ValueError("now_epoch cannot precede case.created_epoch")

        requires_two = case.risk_tier is RiskTier.CRITICAL or case.required_signoffs >= 2
        if not requires_two:
            return TwoPersonSignoffReceipt(
                case_id=case.case_id,
                risk_tier=case.risk_tier,
                status=TwoPersonEscalationStatus.NOT_REQUIRED,
                primary_clinician_id=None,
                primary_role=None,
                cosigner_clinician_id=None,
                cosigner_role=None,
                escalated=False,
                escalation_reasons=(),
                cosign_elapsed_seconds=None,
            )

        approvals = case.approval_signoffs()
        reasons: list[str] = []
        attending_set = {role.upper() for role in attending_roles}

        if case.risk_tier is RiskTier.CRITICAL:
            reasons.append("critical severity requires independent two-person signoff")

        if case.state in {ReviewState.EXPIRED, ReviewState.REJECTED}:
            reasons.append(f"case terminated in state {case.state.value} before dual signoff completion")
            primary = approvals[0] if approvals else None
            return TwoPersonSignoffReceipt(
                case_id=case.case_id,
                risk_tier=case.risk_tier,
                status=TwoPersonEscalationStatus.BREACHED,
                primary_clinician_id=primary.clinician_id if primary else None,
                primary_role=primary.role if primary else None,
                cosigner_clinician_id=None,
                cosigner_role=None,
                escalated=True,
                escalation_reasons=tuple(reasons),
                cosign_elapsed_seconds=(
                    now_epoch - primary.timestamp_epoch if primary else None
                ),
            )

        if not approvals:
            reasons.append("awaiting primary clinician signoff")
            return TwoPersonSignoffReceipt(
                case_id=case.case_id,
                risk_tier=case.risk_tier,
                status=TwoPersonEscalationStatus.AWAITING_PRIMARY,
                primary_clinician_id=None,
                primary_role=None,
                cosigner_clinician_id=None,
                cosigner_role=None,
                escalated=True,
                escalation_reasons=tuple(reasons),
                cosign_elapsed_seconds=None,
            )

        primary = approvals[0]
        if len(approvals) == 1:
            cosign_elapsed = now_epoch - primary.timestamp_epoch
            status = TwoPersonEscalationStatus.AWAITING_COSIGNER
            reasons.append(
                f"primary signoff by {primary.clinician_id} ({primary.role}) recorded; awaiting independent co-signer"
            )
            if cosign_elapsed > self.policy.cosign_window_seconds:
                status = TwoPersonEscalationStatus.BREACHED
                reasons.append(
                    f"co-sign window exceeded ({cosign_elapsed}s > {self.policy.cosign_window_seconds}s)"
                )
            return TwoPersonSignoffReceipt(
                case_id=case.case_id,
                risk_tier=case.risk_tier,
                status=status,
                primary_clinician_id=primary.clinician_id,
                primary_role=primary.role,
                cosigner_clinician_id=None,
                cosigner_role=None,
                escalated=True,
                escalation_reasons=tuple(reasons),
                cosign_elapsed_seconds=cosign_elapsed,
            )

        cosigner = approvals[1]
        cosign_elapsed = cosigner.timestamp_epoch - primary.timestamp_epoch
        breach_reasons: list[str] = []

        if primary.clinician_id == cosigner.clinician_id:
            breach_reasons.append("two-person signoff requires two distinct clinicians")
        if self.policy.require_distinct_roles and primary.role == cosigner.role:
            breach_reasons.append(
                f"two-person signoff requires distinct clinical roles, both were {primary.role}"
            )
        if case.risk_tier is RiskTier.CRITICAL and self.policy.require_two_attendings_for_critical:
            if primary.role not in attending_set or cosigner.role not in attending_set:
                breach_reasons.append(
                    "critical severity policy mandates two attending-level signoffs"
                )
        elif primary.role not in attending_set and cosigner.role not in attending_set:
            breach_reasons.append("at least one attending-level signoff is required")

        if cosign_elapsed > self.policy.cosign_window_seconds:
            breach_reasons.append(
                f"co-sign latency {cosign_elapsed}s exceeded window {self.policy.cosign_window_seconds}s"
            )

        if breach_reasons:
            reasons.extend(breach_reasons)
            return TwoPersonSignoffReceipt(
                case_id=case.case_id,
                risk_tier=case.risk_tier,
                status=TwoPersonEscalationStatus.BREACHED,
                primary_clinician_id=primary.clinician_id,
                primary_role=primary.role,
                cosigner_clinician_id=cosigner.clinician_id,
                cosigner_role=cosigner.role,
                escalated=True,
                escalation_reasons=tuple(reasons),
                cosign_elapsed_seconds=cosign_elapsed,
            )

        return TwoPersonSignoffReceipt(
            case_id=case.case_id,
            risk_tier=case.risk_tier,
            status=TwoPersonEscalationStatus.SATISFIED,
            primary_clinician_id=primary.clinician_id,
            primary_role=primary.role,
            cosigner_clinician_id=cosigner.clinician_id,
            cosigner_role=cosigner.role,
            escalated=False,
            escalation_reasons=tuple(reasons),
            cosign_elapsed_seconds=cosign_elapsed,
        )

    def record_critical_signoff(
        self,
        gate: ClinicalHitlGate,
        case: ClinicalCase,
        *,
        clinician_id: str,
        role: str,
        decision: ReviewDecision,
        timestamp_epoch: int,
        rationale: str = "",
        edited_recommendation: str | None = None,
    ) -> tuple[ClinicalCase, TwoPersonSignoffReceipt]:
        """Record a signoff while enforcing critical-severity two-person escalation rules."""
        normalized_role = role.strip().upper()
        is_approval = decision in {
            ReviewDecision.APPROVE,
            ReviewDecision.APPROVE_WITH_EDITS,
        }

        if case.risk_tier is RiskTier.CRITICAL and is_approval:
            if (
                self.policy.require_two_attendings_for_critical
                and normalized_role not in gate.policy.attending_roles
            ):
                raise PolicyViolationError(
                    f"Critical case {case.case_id} requires two attending roles "
                    f"{gate.policy.attending_roles}, got {normalized_role}"
                )

            existing_approvals = case.approval_signoffs()
            if existing_approvals:
                primary = existing_approvals[0]
                if self.policy.require_distinct_roles and primary.role == normalized_role:
                    raise PolicyViolationError(
                        f"Critical case {case.case_id} requires distinct roles for co-signoff; "
                        f"primary signer already used role {normalized_role}"
                    )
                cosign_elapsed = timestamp_epoch - primary.timestamp_epoch
                if (
                    self.policy.strict_cosign_window
                    and cosign_elapsed > self.policy.cosign_window_seconds
                ):
                    raise PolicyViolationError(
                        f"Critical case {case.case_id} co-sign window exceeded "
                        f"({cosign_elapsed}s > {self.policy.cosign_window_seconds}s)"
                    )

        gate.record_signoff(
            case,
            clinician_id=clinician_id,
            role=normalized_role,
            decision=decision,
            timestamp_epoch=timestamp_epoch,
            rationale=rationale,
            edited_recommendation=edited_recommendation,
        )
        receipt = self.evaluate_status(
            case,
            now_epoch=timestamp_epoch,
            attending_roles=gate.policy.attending_roles,
        )
        return case, receipt


# ---------------------------------------------------------------------------
# 2. SLA Timeout Alerts
# ---------------------------------------------------------------------------


class SlaAlertSeverity(str, Enum):
    """Severity level for review SLA monitoring."""

    OK = "ok"
    WARNING = "warning"
    CRITICAL = "critical"
    BREACHED = "breached"


_SEVERITY_ORDER: dict[SlaAlertSeverity, int] = {
    SlaAlertSeverity.BREACHED: 0,
    SlaAlertSeverity.CRITICAL: 1,
    SlaAlertSeverity.WARNING: 2,
    SlaAlertSeverity.OK: 3,
}


@dataclass(frozen=True)
class SlaPolicy:
    """Tiered SLA thresholds and alert ratios for pending clinical reviews."""

    tier_sla_seconds: dict[RiskTier, int] = field(
        default_factory=lambda: {
            RiskTier.LOW: 3600,
            RiskTier.MODERATE: 1800,
            RiskTier.HIGH: 900,
            RiskTier.CRITICAL: 300,
        }
    )
    warning_ratio: float = 0.75
    critical_ratio: float = 0.90
    cosign_sla_seconds: int = 180

    def __post_init__(self) -> None:
        for tier in RiskTier:
            if tier not in self.tier_sla_seconds:
                raise ValueError(f"Missing SLA threshold for tier {tier.value}")
            if self.tier_sla_seconds[tier] <= 0:
                raise ValueError(f"SLA threshold for {tier.value} must be positive")
        if not (0.0 < self.warning_ratio < self.critical_ratio <= 1.0):
            raise ValueError(
                "SLA ratios must satisfy 0.0 < warning_ratio < critical_ratio <= 1.0"
            )
        if self.cosign_sla_seconds <= 0:
            raise ValueError("cosign_sla_seconds must be positive")


@dataclass(frozen=True)
class SlaTimeoutAlert:
    """Deterministic SLA timeout alert for an active clinical review case."""

    case_id: str
    risk_tier: RiskTier
    state: ReviewState
    severity: SlaAlertSeverity
    elapsed_seconds: int
    sla_limit_seconds: int
    remaining_seconds: int
    utilization_ratio: float
    alert_type: str
    recommended_action: str
    evaluated_epoch: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "case_id": self.case_id,
            "risk_tier": self.risk_tier.value,
            "state": self.state.value,
            "severity": self.severity.value,
            "elapsed_seconds": self.elapsed_seconds,
            "sla_limit_seconds": self.sla_limit_seconds,
            "remaining_seconds": self.remaining_seconds,
            "utilization_ratio": self.utilization_ratio,
            "alert_type": self.alert_type,
            "recommended_action": self.recommended_action,
            "evaluated_epoch": self.evaluated_epoch,
        }


def _classify_sla(
    *,
    elapsed: int,
    limit: int,
    warning_ratio: float,
    critical_ratio: float,
) -> tuple[SlaAlertSeverity, float, str]:
    ratio = round(elapsed / limit, 4)
    if elapsed > limit:
        return (
            SlaAlertSeverity.BREACHED,
            ratio,
            "Page on-call attending immediately and expire or expedite review",
        )
    if ratio >= critical_ratio:
        return (
            SlaAlertSeverity.CRITICAL,
            ratio,
            "Escalate to charge clinician; SLA breach imminent",
        )
    if ratio >= warning_ratio:
        return (
            SlaAlertSeverity.WARNING,
            ratio,
            "Notify assigned review queue to claim and sign off",
        )
    return (SlaAlertSeverity.OK, ratio, "Within SLA window")


def evaluate_sla_alerts(
    cases: Sequence[ClinicalCase],
    *,
    now_epoch: int,
    sla_policy: SlaPolicy | None = None,
    include_ok: bool = False,
) -> list[SlaTimeoutAlert]:
    """Evaluate active cases against tier SLA and co-sign SLA thresholds."""
    policy = sla_policy or SlaPolicy()
    alerts: list[SlaTimeoutAlert] = []

    for case in cases:
        if case.state in TERMINAL_STATES:
            continue
        if now_epoch < case.created_epoch:
            raise ValueError(
                f"now_epoch ({now_epoch}) cannot precede created_epoch ({case.created_epoch}) "
                f"for case {case.case_id}"
            )

        elapsed = now_epoch - case.created_epoch
        limit = policy.tier_sla_seconds[case.risk_tier]
        severity, ratio, action = _classify_sla(
            elapsed=elapsed,
            limit=limit,
            warning_ratio=policy.warning_ratio,
            critical_ratio=policy.critical_ratio,
        )
        if include_ok or severity is not SlaAlertSeverity.OK:
            alerts.append(
                SlaTimeoutAlert(
                    case_id=case.case_id,
                    risk_tier=case.risk_tier,
                    state=case.state,
                    severity=severity,
                    elapsed_seconds=elapsed,
                    sla_limit_seconds=limit,
                    remaining_seconds=limit - elapsed,
                    utilization_ratio=ratio,
                    alert_type="review_sla",
                    recommended_action=action,
                    evaluated_epoch=now_epoch,
                )
            )

        approvals = case.approval_signoffs()
        if len(approvals) == 1 and case.required_signoffs >= 2:
            cosign_elapsed = now_epoch - approvals[0].timestamp_epoch
            if cosign_elapsed < 0:
                raise ValueError(
                    f"now_epoch ({now_epoch}) cannot precede primary signoff timestamp "
                    f"({approvals[0].timestamp_epoch}) for case {case.case_id}"
                )
            cs_sev, cs_ratio, cs_action = _classify_sla(
                elapsed=cosign_elapsed,
                limit=policy.cosign_sla_seconds,
                warning_ratio=policy.warning_ratio,
                critical_ratio=policy.critical_ratio,
            )
            if include_ok or cs_sev is not SlaAlertSeverity.OK:
                alerts.append(
                    SlaTimeoutAlert(
                        case_id=case.case_id,
                        risk_tier=case.risk_tier,
                        state=case.state,
                        severity=cs_sev,
                        elapsed_seconds=cosign_elapsed,
                        sla_limit_seconds=policy.cosign_sla_seconds,
                        remaining_seconds=policy.cosign_sla_seconds - cosign_elapsed,
                        utilization_ratio=cs_ratio,
                        alert_type="cosign_sla",
                        recommended_action=cs_action,
                        evaluated_epoch=now_epoch,
                    )
                )

    alerts.sort(
        key=lambda a: (
            _SEVERITY_ORDER[a.severity],
            a.remaining_seconds,
            a.case_id,
            a.alert_type,
        )
    )
    return alerts


def summarize_sla_alerts(alerts: Sequence[SlaTimeoutAlert]) -> dict[str, Any]:
    """Summarize SLA alert counts and breached case identifiers."""
    by_severity = {sev.value: 0 for sev in SlaAlertSeverity}
    breached_case_ids: list[str] = []
    for alert in alerts:
        by_severity[alert.severity.value] += 1
        if alert.severity is SlaAlertSeverity.BREACHED and alert.case_id not in breached_case_ids:
            breached_case_ids.append(alert.case_id)
    worst_remaining = min((a.remaining_seconds for a in alerts), default=0)
    return {
        "total_alerts": len(alerts),
        "by_severity": by_severity,
        "breached_case_ids": sorted(breached_case_ids),
        "worst_remaining_seconds": worst_remaining,
    }


# ---------------------------------------------------------------------------
# 3. Override-Reason Taxonomy Capture
# ---------------------------------------------------------------------------


class OverrideCategory(str, Enum):
    """Structured clinical override taxonomy categories."""

    CONTRAINDICATION = "contraindication"
    DOSING_ADJUSTMENT = "dosing_adjustment"
    MISSING_PATIENT_CONTEXT = "missing_patient_context"
    CLINICAL_GUIDELINE_MISMATCH = "clinical_guideline_mismatch"
    DIAGNOSTIC_UNCERTAINTY = "diagnostic_uncertainty"
    PATIENT_PREFERENCE = "patient_preference"
    FALSE_POSITIVE_ALERT = "false_positive_alert"
    DATA_QUALITY_ISSUE = "data_quality_issue"


@dataclass(frozen=True)
class OverrideReasonCode:
    """Definition of a governed override reason code."""

    code: str
    category: OverrideCategory
    label: str
    requires_clinical_note: bool = True
    triggers_safety_review: bool = False


DEFAULT_OVERRIDE_TAXONOMY: dict[str, OverrideReasonCode] = {
    "OVR-CONTRA-01": OverrideReasonCode(
        code="OVR-CONTRA-01",
        category=OverrideCategory.CONTRAINDICATION,
        label="Medication or procedure contraindicated by comorbidity/allergy",
        requires_clinical_note=True,
        triggers_safety_review=True,
    ),
    "OVR-DOSE-01": OverrideReasonCode(
        code="OVR-DOSE-01",
        category=OverrideCategory.DOSING_ADJUSTMENT,
        label="Dose adjusted for renal, hepatic, weight, or age factors",
        requires_clinical_note=True,
        triggers_safety_review=False,
    ),
    "OVR-CTX-01": OverrideReasonCode(
        code="OVR-CTX-01",
        category=OverrideCategory.MISSING_PATIENT_CONTEXT,
        label="Recommendation omitted relevant bedside or history context",
        requires_clinical_note=True,
        triggers_safety_review=False,
    ),
    "OVR-GUIDE-01": OverrideReasonCode(
        code="OVR-GUIDE-01",
        category=OverrideCategory.CLINICAL_GUIDELINE_MISMATCH,
        label="Recommendation conflicted with institutional clinical protocol",
        requires_clinical_note=True,
        triggers_safety_review=True,
    ),
    "OVR-DIAG-01": OverrideReasonCode(
        code="OVR-DIAG-01",
        category=OverrideCategory.DIAGNOSTIC_UNCERTAINTY,
        label="Further diagnostic confirmation required prior to intervention",
        requires_clinical_note=True,
        triggers_safety_review=False,
    ),
    "OVR-PREF-01": OverrideReasonCode(
        code="OVR-PREF-01",
        category=OverrideCategory.PATIENT_PREFERENCE,
        label="Modified or declined per patient goals of care",
        requires_clinical_note=False,
        triggers_safety_review=False,
    ),
    "OVR-FP-01": OverrideReasonCode(
        code="OVR-FP-01",
        category=OverrideCategory.FALSE_POSITIVE_ALERT,
        label="Model recommendation judged clinically non-actionable",
        requires_clinical_note=True,
        triggers_safety_review=True,
    ),
    "OVR-DATA-01": OverrideReasonCode(
        code="OVR-DATA-01",
        category=OverrideCategory.DATA_QUALITY_ISSUE,
        label="Stale or erroneous chart inputs invalidated model suggestion",
        requires_clinical_note=True,
        triggers_safety_review=True,
    ),
}


@dataclass(frozen=True)
class OverrideRecord:
    """Immutable, hash-attested record of a structured clinician override."""

    case_id: str
    clinician_id: str
    role: str
    decision: ReviewDecision
    reason_code: str
    category: OverrideCategory
    clinical_note: str
    original_recommendation: str
    edited_recommendation: str | None
    timestamp_epoch: int
    triggers_safety_review: bool
    record_hash: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "case_id": self.case_id,
            "clinician_id": self.clinician_id,
            "role": self.role,
            "decision": self.decision.value,
            "reason_code": self.reason_code,
            "category": self.category.value,
            "clinical_note": self.clinical_note,
            "original_recommendation": self.original_recommendation,
            "edited_recommendation": self.edited_recommendation,
            "timestamp_epoch": self.timestamp_epoch,
            "triggers_safety_review": self.triggers_safety_review,
            "record_hash": self.record_hash,
        }


class OverrideTaxonomyRegistry:
    """Validates, captures, and aggregates structured clinical override reasons."""

    def __init__(
        self, codes: dict[str, OverrideReasonCode] | None = None
    ) -> None:
        self._codes: dict[str, OverrideReasonCode] = dict(
            codes if codes is not None else DEFAULT_OVERRIDE_TAXONOMY
        )
        if not self._codes:
            raise ValueError("Override taxonomy cannot be empty")
        self._records: list[OverrideRecord] = []

    @property
    def records(self) -> tuple[OverrideRecord, ...]:
        return tuple(self._records)

    def validate_code(self, reason_code: str) -> OverrideReasonCode:
        normalized = reason_code.strip().upper()
        if normalized not in self._codes:
            raise PolicyViolationError(
                f"Unknown override reason code {reason_code!r}; "
                f"allowed codes: {sorted(self._codes)}"
            )
        return self._codes[normalized]

    def capture_override(
        self,
        gate: ClinicalHitlGate,
        case: ClinicalCase,
        *,
        clinician_id: str,
        role: str,
        decision: ReviewDecision,
        reason_code: str,
        timestamp_epoch: int,
        clinical_note: str = "",
        edited_recommendation: str | None = None,
    ) -> OverrideRecord:
        """Capture a taxonomy-coded override and record the underlying clinician signoff."""
        if decision not in {ReviewDecision.APPROVE_WITH_EDITS, ReviewDecision.REJECT}:
            raise PolicyViolationError(
                f"Override capture only applies to approve_with_edits or reject, got {decision.value}"
            )

        spec = self.validate_code(reason_code)
        cleaned_note = clinical_note.strip()
        if spec.requires_clinical_note and not cleaned_note:
            raise PolicyViolationError(
                f"Override reason code {spec.code} requires a non-empty clinical_note"
            )

        structured_rationale = (
            f"[{spec.code}:{spec.category.value}] {cleaned_note}"
            if cleaned_note
            else f"[{spec.code}:{spec.category.value}] {spec.label}"
        )

        gate.record_signoff(
            case,
            clinician_id=clinician_id,
            role=role,
            decision=decision,
            timestamp_epoch=timestamp_epoch,
            rationale=structured_rationale,
            edited_recommendation=edited_recommendation,
        )

        normalized_role = role.strip().upper()
        cleaned_edit = (
            edited_recommendation.strip()
            if edited_recommendation is not None
            else None
        )
        record_hash = _sha256_hex(
            {
                "case_id": case.case_id,
                "clinician_id": clinician_id,
                "role": normalized_role,
                "decision": decision.value,
                "reason_code": spec.code,
                "category": spec.category.value,
                "clinical_note": cleaned_note,
                "original_recommendation": case.recommendation,
                "edited_recommendation": cleaned_edit,
                "timestamp_epoch": timestamp_epoch,
            }
        )
        record = OverrideRecord(
            case_id=case.case_id,
            clinician_id=clinician_id,
            role=normalized_role,
            decision=decision,
            reason_code=spec.code,
            category=spec.category,
            clinical_note=cleaned_note,
            original_recommendation=case.recommendation,
            edited_recommendation=cleaned_edit,
            timestamp_epoch=timestamp_epoch,
            triggers_safety_review=spec.triggers_safety_review,
            record_hash=record_hash,
        )
        self._records.append(record)
        return record

    def summarize_overrides(self) -> dict[str, Any]:
        """Produce deterministic override analytics grouped by taxonomy category and code."""
        by_category = {cat.value: 0 for cat in OverrideCategory}
        by_code: dict[str, int] = {}
        safety_review_count = 0

        for rec in self._records:
            by_category[rec.category.value] += 1
            by_code[rec.reason_code] = by_code.get(rec.reason_code, 0) + 1
            if rec.triggers_safety_review:
                safety_review_count += 1

        return {
            "total_overrides": len(self._records),
            "safety_review_flagged": safety_review_count,
            "by_category": by_category,
            "by_code": dict(sorted(by_code.items())),
        }


# ---------------------------------------------------------------------------
# 4. FHIR-Shaped JSON Decision Record Exporter
# ---------------------------------------------------------------------------

_FHIR_TASK_STATUS: dict[ReviewState, str] = {
    ReviewState.DRAFT: "draft",
    ReviewState.QUEUED_FOR_REVIEW: "ready",
    ReviewState.IN_REVIEW: "in-progress",
    ReviewState.NEEDS_ESCALATION: "on-hold",
    ReviewState.SIGNED_OFF: "completed",
    ReviewState.FINALIZED: "completed",
    ReviewState.REJECTED: "rejected",
    ReviewState.EXPIRED: "cancelled",
}

_FHIR_PRIORITY: dict[RiskTier, str] = {
    RiskTier.LOW: "routine",
    RiskTier.MODERATE: "urgent",
    RiskTier.HIGH: "asap",
    RiskTier.CRITICAL: "stat",
}


def export_fhir_decision_record(
    case: ClinicalCase,
    *,
    overrides: Sequence[OverrideRecord] = (),
    sla_alerts: Sequence[SlaTimeoutAlert] = (),
    two_person_receipt: TwoPersonSignoffReceipt | None = None,
    system_uri: str = "urn:clinical-hitl-gate",
) -> dict[str, Any]:
    """Export a clinical review decision as a deterministic HL7 FHIR R4-shaped Bundle."""
    latest_epoch = (
        case.audit_log[-1].timestamp_epoch if case.audit_log else case.created_epoch
    )
    bundle_timestamp = _epoch_to_iso8601(latest_epoch)
    task_id = f"task-{case.case_id}"
    provenance_id = f"provenance-{case.case_id}"
    audit_valid = verify_audit_chain(case)
    head_hash = case.audit_log[-1].event_hash if case.audit_log else "GENESIS"

    case_overrides = [o for o in overrides if o.case_id == case.case_id]
    case_alerts = [a for a in sla_alerts if a.case_id == case.case_id]

    task_extensions: list[dict[str, Any]] = [
        {
            "url": f"{system_uri}/StructureDefinition/model-confidence",
            "valueDecimal": case.confidence,
        },
        {
            "url": f"{system_uri}/StructureDefinition/risk-tier",
            "valueCode": case.risk_tier.value,
        },
        {
            "url": f"{system_uri}/StructureDefinition/audit-chain-valid",
            "valueBoolean": audit_valid,
        },
        {
            "url": f"{system_uri}/StructureDefinition/audit-head-hash",
            "valueString": head_hash,
        },
    ]
    if two_person_receipt is not None:
        task_extensions.append(
            {
                "url": f"{system_uri}/StructureDefinition/two-person-escalation-status",
                "valueCode": two_person_receipt.status.value,
            }
        )

    task_resource: dict[str, Any] = {
        "resourceType": "Task",
        "id": task_id,
        "status": _FHIR_TASK_STATUS[case.state],
        "businessStatus": {
            "coding": [
                {
                    "system": f"{system_uri}/review-state",
                    "code": case.state.value,
                }
            ]
        },
        "intent": "order",
        "priority": _FHIR_PRIORITY[case.risk_tier],
        "code": {
            "coding": [
                {
                    "system": f"{system_uri}/task-type",
                    "code": "clinical-ai-hitl-review",
                    "display": "Clinical AI Human-in-the-Loop Signoff",
                }
            ]
        },
        "description": case.finalized_recommendation or case.recommendation,
        "for": {"reference": f"Patient/{case.patient_ref}"},
        "authoredOn": _epoch_to_iso8601(case.created_epoch),
        "lastModified": bundle_timestamp,
        "input": [
            {
                "type": {"text": "ai-recommendation"},
                "valueString": case.recommendation,
            },
            {
                "type": {"text": "required-signoffs"},
                "valueInteger": case.required_signoffs,
            },
        ],
        "output": (
            [
                {
                    "type": {"text": "finalized-recommendation"},
                    "valueString": case.finalized_recommendation,
                }
            ]
            if case.finalized_recommendation is not None
            else []
        ),
        "extension": task_extensions,
    }

    agents: list[dict[str, Any]] = []
    signatures: list[dict[str, Any]] = []
    for signoff in case.signoffs:
        agents.append(
            {
                "type": {
                    "coding": [
                        {
                            "system": "http://terminology.hl7.org/CodeSystem/provenance-participant-type",
                            "code": "verifier",
                            "display": "Verifier",
                        }
                    ]
                },
                "role": [
                    {
                        "coding": [
                            {
                                "system": f"{system_uri}/clinician-role",
                                "code": signoff.role,
                            }
                        ]
                    }
                ],
                "who": {"reference": f"Practitioner/{signoff.clinician_id}"},
            }
        )
        signatures.append(
            {
                "type": [
                    {
                        "system": "urn:iso-astm:E1762-95:2013",
                        "code": "1.2.840.10065.1.12.1.5",
                        "display": "Verification Signature",
                    }
                ],
                "when": _epoch_to_iso8601(signoff.timestamp_epoch),
                "who": {"reference": f"Practitioner/{signoff.clinician_id}"},
                "sigFormat": "application/sha256+hex",
                "data": signoff.attestation_hash,
            }
        )

    provenance_reasons = [
        {
            "coding": [
                {
                    "system": f"{system_uri}/override-taxonomy",
                    "code": ovr.reason_code,
                    "display": ovr.category.value,
                }
            ],
            "text": ovr.clinical_note,
        }
        for ovr in case_overrides
    ]

    provenance_resource: dict[str, Any] = {
        "resourceType": "Provenance",
        "id": provenance_id,
        "target": [{"reference": f"Task/{task_id}"}],
        "recorded": bundle_timestamp,
        "agent": agents,
        "signature": signatures,
        "reason": provenance_reasons,
    }

    entries: list[dict[str, Any]] = [
        {
            "fullUrl": f"{system_uri}/Task/{task_id}",
            "resource": task_resource,
        },
        {
            "fullUrl": f"{system_uri}/Provenance/{provenance_id}",
            "resource": provenance_resource,
        },
    ]

    for idx, ovr in enumerate(case_overrides, start=1):
        issue_id = f"override-{case.case_id}-{idx}"
        entries.append(
            {
                "fullUrl": f"{system_uri}/DetectedIssue/{issue_id}",
                "resource": {
                    "resourceType": "DetectedIssue",
                    "id": issue_id,
                    "status": "final",
                    "severity": "high" if ovr.triggers_safety_review else "moderate",
                    "code": {
                        "coding": [
                            {
                                "system": f"{system_uri}/override-taxonomy",
                                "code": ovr.reason_code,
                                "display": ovr.category.value,
                            }
                        ]
                    },
                    "patient": {"reference": f"Patient/{case.patient_ref}"},
                    "identifiedDateTime": _epoch_to_iso8601(ovr.timestamp_epoch),
                    "author": {"reference": f"Practitioner/{ovr.clinician_id}"},
                    "detail": ovr.clinical_note,
                },
            }
        )

    for idx, alert in enumerate(case_alerts, start=1):
        alert_id = f"sla-alert-{case.case_id}-{idx}"
        fhir_sev = (
            "high"
            if alert.severity in {SlaAlertSeverity.BREACHED, SlaAlertSeverity.CRITICAL}
            else "moderate"
            if alert.severity is SlaAlertSeverity.WARNING
            else "low"
        )
        entries.append(
            {
                "fullUrl": f"{system_uri}/DetectedIssue/{alert_id}",
                "resource": {
                    "resourceType": "DetectedIssue",
                    "id": alert_id,
                    "status": "registered",
                    "severity": fhir_sev,
                    "code": {
                        "coding": [
                            {
                                "system": f"{system_uri}/sla-alert",
                                "code": f"{alert.alert_type}:{alert.severity.value}",
                                "display": alert.recommended_action,
                            }
                        ]
                    },
                    "patient": {"reference": f"Patient/{case.patient_ref}"},
                    "identifiedDateTime": _epoch_to_iso8601(alert.evaluated_epoch),
                    "detail": (
                        f"elapsed={alert.elapsed_seconds}s, "
                        f"limit={alert.sla_limit_seconds}s, "
                        f"remaining={alert.remaining_seconds}s"
                    ),
                },
            }
        )

    return {
        "resourceType": "Bundle",
        "id": f"decision-bundle-{case.case_id}",
        "type": "collection",
        "timestamp": bundle_timestamp,
        "total": len(entries),
        "entry": entries,
    }


def export_fhir_decision_json(
    case: ClinicalCase,
    *,
    overrides: Sequence[OverrideRecord] = (),
    sla_alerts: Sequence[SlaTimeoutAlert] = (),
    two_person_receipt: TwoPersonSignoffReceipt | None = None,
    system_uri: str = "urn:clinical-hitl-gate",
) -> str:
    """Serialize a FHIR-shaped decision Bundle to canonical JSON."""
    bundle = export_fhir_decision_record(
        case,
        overrides=overrides,
        sla_alerts=sla_alerts,
        two_person_receipt=two_person_receipt,
        system_uri=system_uri,
    )
    return json.dumps(bundle, indent=2, sort_keys=True)


# ---------------------------------------------------------------------------
# 5. Deterministic Scale / Stress Benchmark
# ---------------------------------------------------------------------------


def run_benchmark(case_count: int = 200) -> dict[str, Any]:
    """Run a fast, deterministic scale benchmark exercising all gate extensions."""
    if case_count <= 0:
        raise ValueError("case_count must be positive")

    gate = ClinicalHitlGate()
    escalation_engine = TwoPersonEscalationEngine(
        TwoPersonEscalationPolicy(
            require_two_attendings_for_critical=False,
            require_distinct_roles=True,
            cosign_window_seconds=600,
        )
    )
    override_registry = OverrideTaxonomyRegistry()
    sla_policy = SlaPolicy()

    base_epoch = 1_700_000_000
    tiers = (RiskTier.LOW, RiskTier.MODERATE, RiskTier.HIGH, RiskTier.CRITICAL)
    confidences = (0.91, 0.84, 0.76, 0.92)

    start = time.perf_counter()

    finalized_count = 0
    critical_dual_satisfied = 0
    fhir_bundles_exported = 0
    pending_cases: list[ClinicalCase] = []
    all_cases: list[ClinicalCase] = []

    for idx in range(case_count):
        tier = tiers[idx % 4]
        conf = confidences[idx % 4]
        ts = base_epoch + idx * 5
        case = gate.submit_case(
            case_id=f"BENCH-{idx:04d}",
            patient_ref=f"PT-{idx:04d}",
            recommendation=f"Clinical recommendation #{idx}",
            confidence=conf,
            risk_tier=tier,
            created_epoch=ts,
        )
        all_cases.append(case)

        # Leave every 10th case pending to exercise SLA timeout alerting
        if idx % 10 == 9:
            pending_cases.append(case)
            continue

        if tier is RiskTier.CRITICAL:
            gate.claim_case(
                case, clinician_id=f"md-{idx}", role="MD", timestamp_epoch=ts + 20
            )
            override_registry.capture_override(
                gate,
                case,
                clinician_id=f"md-{idx}",
                role="MD",
                decision=ReviewDecision.APPROVE_WITH_EDITS,
                reason_code="OVR-DOSE-01",
                timestamp_epoch=ts + 45,
                clinical_note="Adjusted critical dose per renal clearance.",
                edited_recommendation=f"Renal-adjusted critical recommendation #{idx}",
            )
            gate.claim_case(
                case, clinician_id=f"pharm-{idx}", role="PHARMD", timestamp_epoch=ts + 70
            )
            _, receipt = escalation_engine.record_critical_signoff(
                gate,
                case,
                clinician_id=f"pharm-{idx}",
                role="PHARMD",
                decision=ReviewDecision.APPROVE,
                timestamp_epoch=ts + 95,
                rationale="Independent pharmacist co-sign verified.",
            )
            if receipt.status is TwoPersonEscalationStatus.SATISFIED:
                critical_dual_satisfied += 1
            gate.finalize(case, actor_id="ehr_bridge", timestamp_epoch=ts + 110)
            finalized_count += 1
            export_fhir_decision_record(
                case,
                overrides=override_registry.records[-1:],
                two_person_receipt=receipt,
            )
            fhir_bundles_exported += 1
        elif case.required_signoffs >= 2:
            gate.claim_case(
                case, clinician_id=f"md-{idx}", role="MD", timestamp_epoch=ts + 20
            )
            gate.record_signoff(
                case,
                clinician_id=f"md-{idx}",
                role="MD",
                decision=ReviewDecision.APPROVE,
                timestamp_epoch=ts + 45,
                rationale="Attending review passed.",
            )
            gate.claim_case(
                case, clinician_id=f"np-{idx}", role="NP", timestamp_epoch=ts + 70
            )
            gate.record_signoff(
                case,
                clinician_id=f"np-{idx}",
                role="NP",
                decision=ReviewDecision.APPROVE,
                timestamp_epoch=ts + 95,
                rationale="Secondary clinician review passed.",
            )
            gate.finalize(case, actor_id="ehr_bridge", timestamp_epoch=ts + 110)
            finalized_count += 1
            export_fhir_decision_record(case)
            fhir_bundles_exported += 1
        else:
            gate.claim_case(
                case, clinician_id=f"pa-{idx}", role="PA", timestamp_epoch=ts + 20
            )
            gate.record_signoff(
                case,
                clinician_id=f"pa-{idx}",
                role="PA",
                decision=ReviewDecision.APPROVE,
                timestamp_epoch=ts + 40,
                rationale="Routine review approved.",
            )
            gate.finalize(case, actor_id="ehr_bridge", timestamp_epoch=ts + 60)
            finalized_count += 1
            export_fhir_decision_record(case)
            fhir_bundles_exported += 1

    sla_eval_epoch = base_epoch + case_count * 5 + 1000
    sla_alerts = evaluate_sla_alerts(
        pending_cases, now_epoch=sla_eval_epoch, sla_policy=sla_policy
    )
    sla_summary = summarize_sla_alerts(sla_alerts)
    audit_valid_count = sum(1 for c in all_cases if verify_audit_chain(c))

    elapsed_ms = round((time.perf_counter() - start) * 1000.0, 3)
    throughput = round(case_count / max(elapsed_ms / 1000.0, 1e-6), 1)

    return {
        "benchmark": "clinical-hitl-gate-scale",
        "case_count": case_count,
        "elapsed_ms": elapsed_ms,
        "throughput_cases_per_sec": throughput,
        "finalized_count": finalized_count,
        "pending_count": len(pending_cases),
        "critical_dual_signoff_satisfied": critical_dual_satisfied,
        "fhir_bundles_exported": fhir_bundles_exported,
        "audit_chains_verified": audit_valid_count,
        "override_summary": override_registry.summarize_overrides(),
        "sla_alert_summary": sla_summary,
    }
