"""Core state machine and policy engine for clinical human-in-the-loop signoff."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import hashlib
import json
import math
from typing import Any


class ReviewState(str, Enum):
    """Lifecycle states for a clinical AI recommendation."""

    DRAFT = "draft"
    QUEUED_FOR_REVIEW = "queued_for_review"
    IN_REVIEW = "in_review"
    NEEDS_ESCALATION = "needs_escalation"
    SIGNED_OFF = "signed_off"
    FINALIZED = "finalized"
    REJECTED = "rejected"
    EXPIRED = "expired"


class RiskTier(str, Enum):
    """Clinical acuity tier governing confidence floors and signoff depth."""

    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    CRITICAL = "critical"


class ReviewDecision(str, Enum):
    """Explicit clinician review actions."""

    APPROVE = "approve"
    APPROVE_WITH_EDITS = "approve_with_edits"
    ESCALATE = "escalate"
    REJECT = "reject"


class GateError(Exception):
    """Base error for clinical HITL gate violations."""


class InvalidTransitionError(GateError):
    """Raised when an operation violates the review state machine transitions."""


class SignoffRequirementError(GateError):
    """Raised when explicit signoff prerequisites are not satisfied."""


class PolicyViolationError(GateError):
    """Raised when a policy constraint (role, rationale, staleness, integrity) fails."""


ALLOWED_TRANSITIONS: dict[ReviewState, frozenset[ReviewState]] = {
    ReviewState.DRAFT: frozenset(
        {ReviewState.QUEUED_FOR_REVIEW, ReviewState.NEEDS_ESCALATION}
    ),
    ReviewState.QUEUED_FOR_REVIEW: frozenset(
        {ReviewState.IN_REVIEW, ReviewState.EXPIRED}
    ),
    ReviewState.NEEDS_ESCALATION: frozenset(
        {ReviewState.IN_REVIEW, ReviewState.EXPIRED}
    ),
    ReviewState.IN_REVIEW: frozenset(
        {
            ReviewState.QUEUED_FOR_REVIEW,
            ReviewState.NEEDS_ESCALATION,
            ReviewState.SIGNED_OFF,
            ReviewState.REJECTED,
            ReviewState.EXPIRED,
        }
    ),
    ReviewState.SIGNED_OFF: frozenset({ReviewState.FINALIZED, ReviewState.EXPIRED}),
    ReviewState.FINALIZED: frozenset(),
    ReviewState.REJECTED: frozenset(),
    ReviewState.EXPIRED: frozenset(),
}

TERMINAL_STATES: frozenset[ReviewState] = frozenset(
    {ReviewState.FINALIZED, ReviewState.REJECTED, ReviewState.EXPIRED}
)


def _sha256_hex(payload: dict[str, Any]) -> str:
    """Compute a deterministic SHA-256 hex digest over a JSON-serializable payload."""
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


@dataclass(frozen=True)
class GatePolicy:
    """Policy governing confidence floors, escalation triggers, and signoff depth."""

    confidence_floors: dict[RiskTier, float] = field(
        default_factory=lambda: {
            RiskTier.LOW: 0.70,
            RiskTier.MODERATE: 0.80,
            RiskTier.HIGH: 0.90,
            RiskTier.CRITICAL: 0.95,
        }
    )
    escalation_floors: dict[RiskTier, float] = field(
        default_factory=lambda: {
            RiskTier.LOW: 0.50,
            RiskTier.MODERATE: 0.65,
            RiskTier.HIGH: 0.80,
            RiskTier.CRITICAL: 0.88,
        }
    )
    required_signoffs: dict[RiskTier, int] = field(
        default_factory=lambda: {
            RiskTier.LOW: 1,
            RiskTier.MODERATE: 1,
            RiskTier.HIGH: 1,
            RiskTier.CRITICAL: 2,
        }
    )
    max_review_age_seconds: int = 3600
    require_rationale_on_edit: bool = True
    require_rationale_on_reject: bool = True
    allowed_roles: tuple[str, ...] = ("MD", "DO", "NP", "PA", "RN", "PHARMD")
    attending_roles: tuple[str, ...] = ("MD", "DO")

    def __post_init__(self) -> None:
        for tier in RiskTier:
            if tier not in self.confidence_floors:
                raise ValueError(f"Missing confidence floor for tier {tier.value}")
            if tier not in self.escalation_floors:
                raise ValueError(f"Missing escalation floor for tier {tier.value}")
            if tier not in self.required_signoffs:
                raise ValueError(f"Missing required signoffs for tier {tier.value}")

            conf_floor = self.confidence_floors[tier]
            esc_floor = self.escalation_floors[tier]
            signoffs = self.required_signoffs[tier]

            if not (0.0 <= conf_floor <= 1.0):
                raise ValueError(
                    f"Confidence floor for {tier.value} must be in [0.0, 1.0], got {conf_floor}"
                )
            if not (0.0 <= esc_floor <= 1.0):
                raise ValueError(
                    f"Escalation floor for {tier.value} must be in [0.0, 1.0], got {esc_floor}"
                )
            if esc_floor > conf_floor:
                raise ValueError(
                    f"Escalation floor ({esc_floor}) cannot exceed confidence floor ({conf_floor}) for {tier.value}"
                )
            if signoffs < 1:
                raise ValueError(
                    f"Required signoffs for {tier.value} must be >= 1, got {signoffs}"
                )

        if self.max_review_age_seconds <= 0:
            raise ValueError("max_review_age_seconds must be positive")
        if not self.allowed_roles:
            raise ValueError("allowed_roles cannot be empty")
        if not self.attending_roles:
            raise ValueError("attending_roles cannot be empty")
        if not set(self.attending_roles).issubset(set(self.allowed_roles)):
            raise ValueError("attending_roles must be a subset of allowed_roles")


@dataclass(frozen=True)
class GateEvaluation:
    """Deterministic routing decision produced from confidence and risk tier."""

    confidence: float
    risk_tier: RiskTier
    confidence_floor: float
    escalation_floor: float
    meets_confidence_floor: bool
    triggers_escalation: bool
    confidence_margin: float
    required_signoffs: int
    requires_attending: bool
    initial_state: ReviewState
    reasons: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "confidence": self.confidence,
            "risk_tier": self.risk_tier.value,
            "confidence_floor": self.confidence_floor,
            "escalation_floor": self.escalation_floor,
            "meets_confidence_floor": self.meets_confidence_floor,
            "triggers_escalation": self.triggers_escalation,
            "confidence_margin": self.confidence_margin,
            "required_signoffs": self.required_signoffs,
            "requires_attending": self.requires_attending,
            "initial_state": self.initial_state.value,
            "reasons": list(self.reasons),
        }


@dataclass(frozen=True)
class ClinicianSignoff:
    """Immutable record of a clinician's explicit review attestation."""

    clinician_id: str
    role: str
    decision: ReviewDecision
    timestamp_epoch: int
    attestation_hash: str
    rationale: str = ""
    edited_recommendation: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "clinician_id": self.clinician_id,
            "role": self.role,
            "decision": self.decision.value,
            "timestamp_epoch": self.timestamp_epoch,
            "attestation_hash": self.attestation_hash,
            "rationale": self.rationale,
            "edited_recommendation": self.edited_recommendation,
        }


@dataclass(frozen=True)
class AuditEvent:
    """Hash-chained audit entry for every state transition."""

    seq: int
    timestamp_epoch: int
    from_state: ReviewState | None
    to_state: ReviewState
    actor_id: str
    action: str
    reason: str
    prev_hash: str
    event_hash: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "seq": self.seq,
            "timestamp_epoch": self.timestamp_epoch,
            "from_state": self.from_state.value if self.from_state else None,
            "to_state": self.to_state.value,
            "actor_id": self.actor_id,
            "action": self.action,
            "reason": self.reason,
            "prev_hash": self.prev_hash,
            "event_hash": self.event_hash,
        }


@dataclass
class ClinicalCase:
    """Stateful clinical recommendation tracked through explicit HITL signoff."""

    case_id: str
    patient_ref: str
    recommendation: str
    confidence: float
    risk_tier: RiskTier
    created_epoch: int
    state: ReviewState = ReviewState.DRAFT
    requires_attending: bool = False
    required_signoffs: int = 1
    claimed_by: str | None = None
    claimed_role: str | None = None
    signoffs: list[ClinicianSignoff] = field(default_factory=list)
    audit_log: list[AuditEvent] = field(default_factory=list)
    finalized_recommendation: str | None = None

    def approval_signoffs(self) -> list[ClinicianSignoff]:
        """Return signoffs that approved (with or without edits) the recommendation."""
        return [
            item
            for item in self.signoffs
            if item.decision
            in {ReviewDecision.APPROVE, ReviewDecision.APPROVE_WITH_EDITS}
        ]

    def to_dict(self) -> dict[str, Any]:
        return {
            "case_id": self.case_id,
            "patient_ref": self.patient_ref,
            "recommendation": self.recommendation,
            "confidence": self.confidence,
            "risk_tier": self.risk_tier.value,
            "created_epoch": self.created_epoch,
            "state": self.state.value,
            "requires_attending": self.requires_attending,
            "required_signoffs": self.required_signoffs,
            "claimed_by": self.claimed_by,
            "claimed_role": self.claimed_role,
            "signoffs": [item.to_dict() for item in self.signoffs],
            "audit_log": [event.to_dict() for event in self.audit_log],
            "finalized_recommendation": self.finalized_recommendation,
        }


def _compute_event_hash(
    *,
    seq: int,
    timestamp_epoch: int,
    from_state: ReviewState | None,
    to_state: ReviewState,
    actor_id: str,
    action: str,
    reason: str,
    prev_hash: str,
) -> str:
    return _sha256_hex(
        {
            "seq": seq,
            "timestamp_epoch": timestamp_epoch,
            "from_state": from_state.value if from_state else None,
            "to_state": to_state.value,
            "actor_id": actor_id,
            "action": action,
            "reason": reason,
            "prev_hash": prev_hash,
        }
    )


def verify_audit_chain(case: ClinicalCase) -> bool:
    """Verify that the case audit log has an unbroken, untampered hash chain."""
    if not case.audit_log:
        return False

    expected_prev = "GENESIS"
    for expected_seq, event in enumerate(case.audit_log, start=1):
        if event.seq != expected_seq:
            return False
        if event.prev_hash != expected_prev:
            return False
        recomputed = _compute_event_hash(
            seq=event.seq,
            timestamp_epoch=event.timestamp_epoch,
            from_state=event.from_state,
            to_state=event.to_state,
            actor_id=event.actor_id,
            action=event.action,
            reason=event.reason,
            prev_hash=event.prev_hash,
        )
        if recomputed != event.event_hash:
            return False
        expected_prev = event.event_hash
    return True


class ClinicalHitlGate:
    """Confidence-floor and clinician-review state machine enforcing explicit signoff."""

    def __init__(self, policy: GatePolicy | None = None) -> None:
        self.policy = policy or GatePolicy()

    def evaluate(self, confidence: float, risk_tier: RiskTier) -> GateEvaluation:
        """Evaluate confidence against tier floors and compute signoff requirements."""
        if not isinstance(confidence, (int, float)) or isinstance(confidence, bool):
            raise ValueError("confidence must be a finite float in [0.0, 1.0]")
        if not math.isfinite(confidence) or not (0.0 <= float(confidence) <= 1.0):
            raise ValueError(f"confidence must be in [0.0, 1.0], got {confidence}")

        conf = round(float(confidence), 6)
        conf_floor = self.policy.confidence_floors[risk_tier]
        esc_floor = self.policy.escalation_floors[risk_tier]
        base_signoffs = self.policy.required_signoffs[risk_tier]

        meets_floor = conf >= conf_floor
        triggers_escalation = conf < esc_floor
        margin = round(conf - conf_floor, 4)

        reasons: list[str] = []
        requires_attending = risk_tier in {RiskTier.HIGH, RiskTier.CRITICAL}
        required_signoffs = base_signoffs

        if triggers_escalation:
            initial_state = ReviewState.NEEDS_ESCALATION
            requires_attending = True
            required_signoffs = max(base_signoffs, 2)
            reasons.append(
                f"confidence {conf:.4f} is below escalation floor {esc_floor:.4f} for {risk_tier.value} risk"
            )
        elif not meets_floor:
            initial_state = ReviewState.NEEDS_ESCALATION
            requires_attending = True
            reasons.append(
                f"confidence {conf:.4f} is below confidence floor {conf_floor:.4f} for {risk_tier.value} risk"
            )
        else:
            initial_state = ReviewState.QUEUED_FOR_REVIEW
            reasons.append(
                f"confidence {conf:.4f} meets floor {conf_floor:.4f}; explicit clinician signoff still required"
            )

        if risk_tier is RiskTier.CRITICAL:
            reasons.append("critical risk tier mandates dual clinician signoff")

        return GateEvaluation(
            confidence=conf,
            risk_tier=risk_tier,
            confidence_floor=conf_floor,
            escalation_floor=esc_floor,
            meets_confidence_floor=meets_floor,
            triggers_escalation=triggers_escalation,
            confidence_margin=margin,
            required_signoffs=required_signoffs,
            requires_attending=requires_attending,
            initial_state=initial_state,
            reasons=tuple(reasons),
        )

    def submit_case(
        self,
        *,
        case_id: str,
        patient_ref: str,
        recommendation: str,
        confidence: float,
        risk_tier: RiskTier,
        created_epoch: int,
        actor_id: str = "model_service",
    ) -> ClinicalCase:
        """Create and route a new clinical recommendation into the review queue."""
        if not case_id.strip():
            raise ValueError("case_id must be non-empty")
        if not patient_ref.strip():
            raise ValueError("patient_ref must be non-empty")
        if not recommendation.strip():
            raise ValueError("recommendation must be non-empty")
        if created_epoch < 0:
            raise ValueError("created_epoch must be non-negative")

        evaluation = self.evaluate(confidence=confidence, risk_tier=risk_tier)
        case = ClinicalCase(
            case_id=case_id.strip(),
            patient_ref=patient_ref.strip(),
            recommendation=recommendation.strip(),
            confidence=evaluation.confidence,
            risk_tier=risk_tier,
            created_epoch=created_epoch,
            state=ReviewState.DRAFT,
            requires_attending=evaluation.requires_attending,
            required_signoffs=evaluation.required_signoffs,
        )
        self._append_event(
            case=case,
            from_state=None,
            to_state=ReviewState.DRAFT,
            timestamp_epoch=created_epoch,
            actor_id=actor_id,
            action="submit_draft",
            reason="AI recommendation submitted",
        )
        self._transition(
            case=case,
            to_state=evaluation.initial_state,
            timestamp_epoch=created_epoch,
            actor_id=actor_id,
            action="route_recommendation",
            reason="; ".join(evaluation.reasons),
        )
        return case

    def claim_case(
        self,
        case: ClinicalCase,
        *,
        clinician_id: str,
        role: str,
        timestamp_epoch: int,
    ) -> ClinicalCase:
        """Assign a queued or escalated case to an eligible clinician for review."""
        self._validate_timestamp(case, timestamp_epoch)
        self._enforce_not_expired(case, actor_id=clinician_id, timestamp_epoch=timestamp_epoch)
        self._validate_role(role)

        if not clinician_id.strip():
            raise ValueError("clinician_id must be non-empty")

        if case.state not in {ReviewState.QUEUED_FOR_REVIEW, ReviewState.NEEDS_ESCALATION}:
            raise InvalidTransitionError(
                f"Cannot claim case {case.case_id} from state {case.state.value}"
            )

        if any(s.clinician_id == clinician_id for s in case.approval_signoffs()):
            raise SignoffRequirementError(
                f"Clinician {clinician_id} already signed off on case {case.case_id}; distinct reviewer required"
            )

        normalized_role = role.upper()
        if (
            case.state is ReviewState.NEEDS_ESCALATION
            and case.requires_attending
            and not self._has_attending_approval(case)
            and normalized_role not in self.policy.attending_roles
        ):
            raise PolicyViolationError(
                f"Escalated case {case.case_id} requires an attending role {self.policy.attending_roles}, got {normalized_role}"
            )

        case.claimed_by = clinician_id.strip()
        case.claimed_role = normalized_role
        self._transition(
            case=case,
            to_state=ReviewState.IN_REVIEW,
            timestamp_epoch=timestamp_epoch,
            actor_id=case.claimed_by,
            action="claim_case",
            reason=f"Claimed for review by {case.claimed_by} ({normalized_role})",
        )
        return case

    def record_signoff(
        self,
        case: ClinicalCase,
        *,
        clinician_id: str,
        role: str,
        decision: ReviewDecision,
        timestamp_epoch: int,
        rationale: str = "",
        edited_recommendation: str | None = None,
    ) -> ClinicalCase:
        """Record an explicit clinician review decision and advance state."""
        self._validate_timestamp(case, timestamp_epoch)
        self._enforce_not_expired(case, actor_id=clinician_id, timestamp_epoch=timestamp_epoch)
        normalized_role = self._validate_role(role)

        if case.state is not ReviewState.IN_REVIEW:
            raise InvalidTransitionError(
                f"Case {case.case_id} must be in_review before signoff, current state is {case.state.value}"
            )
        if case.claimed_by != clinician_id:
            raise PolicyViolationError(
                f"Case {case.case_id} is claimed by {case.claimed_by}, not {clinician_id}"
            )
        if any(s.clinician_id == clinician_id for s in case.signoffs):
            raise SignoffRequirementError(
                f"Clinician {clinician_id} has already recorded a signoff on case {case.case_id}"
            )

        cleaned_rationale = rationale.strip()
        cleaned_edit = (
            edited_recommendation.strip()
            if edited_recommendation is not None
            else None
        )

        if decision is ReviewDecision.APPROVE_WITH_EDITS:
            if not cleaned_edit:
                raise PolicyViolationError(
                    "edited_recommendation is required for approve_with_edits"
                )
            if self.policy.require_rationale_on_edit and not cleaned_rationale:
                raise PolicyViolationError(
                    "rationale is required for approve_with_edits"
                )
        elif decision is ReviewDecision.REJECT:
            if self.policy.require_rationale_on_reject and not cleaned_rationale:
                raise PolicyViolationError("rationale is required for reject")
        elif decision is ReviewDecision.ESCALATE and not cleaned_rationale:
            raise PolicyViolationError("rationale is required for escalate")

        attestation_hash = _sha256_hex(
            {
                "case_id": case.case_id,
                "recommendation": case.recommendation,
                "clinician_id": clinician_id,
                "role": normalized_role,
                "decision": decision.value,
                "timestamp_epoch": timestamp_epoch,
                "rationale": cleaned_rationale,
                "edited_recommendation": cleaned_edit,
            }
        )
        signoff = ClinicianSignoff(
            clinician_id=clinician_id,
            role=normalized_role,
            decision=decision,
            timestamp_epoch=timestamp_epoch,
            attestation_hash=attestation_hash,
            rationale=cleaned_rationale,
            edited_recommendation=cleaned_edit,
        )
        case.signoffs.append(signoff)
        case.claimed_by = None
        case.claimed_role = None

        if decision is ReviewDecision.REJECT:
            self._transition(
                case=case,
                to_state=ReviewState.REJECTED,
                timestamp_epoch=timestamp_epoch,
                actor_id=clinician_id,
                action="reject_recommendation",
                reason=cleaned_rationale,
            )
            return case

        if decision is ReviewDecision.ESCALATE:
            case.requires_attending = True
            case.required_signoffs = max(case.required_signoffs, 2)
            self._transition(
                case=case,
                to_state=ReviewState.NEEDS_ESCALATION,
                timestamp_epoch=timestamp_epoch,
                actor_id=clinician_id,
                action="escalate_case",
                reason=cleaned_rationale,
            )
            return case

        approvals = case.approval_signoffs()
        has_attending = self._has_attending_approval(case)
        enough_approvals = len(approvals) >= case.required_signoffs

        if enough_approvals and (not case.requires_attending or has_attending):
            self._transition(
                case=case,
                to_state=ReviewState.SIGNED_OFF,
                timestamp_epoch=timestamp_epoch,
                actor_id=clinician_id,
                action="sign_off",
                reason=f"Explicit signoff satisfied ({len(approvals)}/{case.required_signoffs})",
            )
        else:
            next_state = (
                ReviewState.NEEDS_ESCALATION
                if (case.requires_attending and not has_attending)
                else ReviewState.QUEUED_FOR_REVIEW
            )
            remaining = max(0, case.required_signoffs - len(approvals))
            reason = (
                f"Recorded approval {len(approvals)}/{case.required_signoffs}; "
                f"awaiting {remaining} additional signoff(s)"
            )
            if case.requires_attending and not has_attending:
                reason += " including attending clinician"
            self._transition(
                case=case,
                to_state=next_state,
                timestamp_epoch=timestamp_epoch,
                actor_id=clinician_id,
                action="record_partial_signoff",
                reason=reason,
            )
        return case

    def finalize(
        self,
        case: ClinicalCase,
        *,
        actor_id: str,
        timestamp_epoch: int,
    ) -> ClinicalCase:
        """Finalize a recommendation ONLY after all explicit signoff invariants hold."""
        self._validate_timestamp(case, timestamp_epoch)
        self._enforce_not_expired(case, actor_id=actor_id, timestamp_epoch=timestamp_epoch)

        if case.state is not ReviewState.SIGNED_OFF:
            raise SignoffRequirementError(
                f"Cannot finalize case {case.case_id} in state {case.state.value}; explicit signoff is required"
            )
        if not verify_audit_chain(case):
            raise PolicyViolationError(
                f"Audit chain integrity check failed for case {case.case_id}"
            )

        approvals = case.approval_signoffs()
        distinct_clinicians = {s.clinician_id for s in approvals}
        if len(distinct_clinicians) < case.required_signoffs:
            raise SignoffRequirementError(
                f"Case {case.case_id} has {len(distinct_clinicians)} distinct approval(s), "
                f"requires {case.required_signoffs}"
            )
        if case.requires_attending and not self._has_attending_approval(case):
            raise SignoffRequirementError(
                f"Case {case.case_id} requires an attending clinician signoff before finalization"
            )

        latest_edit = None
        for signoff in reversed(approvals):
            if signoff.edited_recommendation:
                latest_edit = signoff.edited_recommendation
                break
        case.finalized_recommendation = latest_edit or case.recommendation

        self._transition(
            case=case,
            to_state=ReviewState.FINALIZED,
            timestamp_epoch=timestamp_epoch,
            actor_id=actor_id,
            action="finalize_case",
            reason=f"Finalized with {len(distinct_clinicians)} verified clinician signoff(s)",
        )
        return case

    def expire_case(
        self,
        case: ClinicalCase,
        *,
        actor_id: str,
        timestamp_epoch: int,
        reason: str = "Review SLA window elapsed",
    ) -> ClinicalCase:
        """Explicitly transition a non-terminal case to expired."""
        self._validate_timestamp(case, timestamp_epoch)
        if case.state in TERMINAL_STATES:
            raise InvalidTransitionError(
                f"Cannot expire terminal case {case.case_id} in state {case.state.value}"
            )
        case.claimed_by = None
        case.claimed_role = None
        self._transition(
            case=case,
            to_state=ReviewState.EXPIRED,
            timestamp_epoch=timestamp_epoch,
            actor_id=actor_id,
            action="expire_case",
            reason=reason,
        )
        return case

    def _validate_role(self, role: str) -> str:
        normalized = role.strip().upper()
        if normalized not in self.policy.allowed_roles:
            raise PolicyViolationError(
                f"Role {role!r} is not permitted; allowed roles: {self.policy.allowed_roles}"
            )
        return normalized

    def _validate_timestamp(self, case: ClinicalCase, timestamp_epoch: int) -> None:
        if case.audit_log and timestamp_epoch < case.audit_log[-1].timestamp_epoch:
            raise PolicyViolationError(
                f"Timestamp {timestamp_epoch} precedes last audit event {case.audit_log[-1].timestamp_epoch}"
            )

    def _enforce_not_expired(
        self, case: ClinicalCase, *, actor_id: str, timestamp_epoch: int
    ) -> None:
        if case.state in TERMINAL_STATES:
            return
        age = timestamp_epoch - case.created_epoch
        if age > self.policy.max_review_age_seconds:
            case.claimed_by = None
            case.claimed_role = None
            self._transition(
                case=case,
                to_state=ReviewState.EXPIRED,
                timestamp_epoch=timestamp_epoch,
                actor_id=actor_id,
                action="auto_expire",
                reason=f"Case age {age}s exceeds max_review_age_seconds {self.policy.max_review_age_seconds}s",
            )
            raise PolicyViolationError(
                f"Case {case.case_id} expired after {age}s (limit {self.policy.max_review_age_seconds}s)"
            )

    def _has_attending_approval(self, case: ClinicalCase) -> bool:
        return any(
            s.role in self.policy.attending_roles for s in case.approval_signoffs()
        )

    def _transition(
        self,
        *,
        case: ClinicalCase,
        to_state: ReviewState,
        timestamp_epoch: int,
        actor_id: str,
        action: str,
        reason: str,
    ) -> None:
        allowed = ALLOWED_TRANSITIONS[case.state]
        if to_state not in allowed:
            raise InvalidTransitionError(
                f"Invalid transition for case {case.case_id}: {case.state.value} -> {to_state.value}"
            )
        prev_state = case.state
        case.state = to_state
        self._append_event(
            case=case,
            from_state=prev_state,
            to_state=to_state,
            timestamp_epoch=timestamp_epoch,
            actor_id=actor_id,
            action=action,
            reason=reason,
        )

    def _append_event(
        self,
        *,
        case: ClinicalCase,
        from_state: ReviewState | None,
        to_state: ReviewState,
        timestamp_epoch: int,
        actor_id: str,
        action: str,
        reason: str,
    ) -> None:
        seq = len(case.audit_log) + 1
        prev_hash = case.audit_log[-1].event_hash if case.audit_log else "GENESIS"
        event_hash = _compute_event_hash(
            seq=seq,
            timestamp_epoch=timestamp_epoch,
            from_state=from_state,
            to_state=to_state,
            actor_id=actor_id,
            action=action,
            reason=reason,
            prev_hash=prev_hash,
        )
        case.audit_log.append(
            AuditEvent(
                seq=seq,
                timestamp_epoch=timestamp_epoch,
                from_state=from_state,
                to_state=to_state,
                actor_id=actor_id,
                action=action,
                reason=reason,
                prev_hash=prev_hash,
                event_hash=event_hash,
            )
        )


def summarize_queue(cases: list[ClinicalCase]) -> dict[str, Any]:
    """Produce deterministic operational summary metrics for a batch of cases."""
    by_state = {state.value: 0 for state in ReviewState}
    by_tier = {tier.value: 0 for tier in RiskTier}
    for case in cases:
        by_state[case.state.value] += 1
        by_tier[case.risk_tier.value] += 1

    avg_confidence = (
        round(sum(c.confidence for c in cases) / len(cases), 4) if cases else 0.0
    )
    audit_valid_count = sum(1 for c in cases if verify_audit_chain(c))

    return {
        "total_cases": len(cases),
        "average_confidence": avg_confidence,
        "by_state": by_state,
        "by_risk_tier": by_tier,
        "audit_chain_valid_count": audit_valid_count,
    }
