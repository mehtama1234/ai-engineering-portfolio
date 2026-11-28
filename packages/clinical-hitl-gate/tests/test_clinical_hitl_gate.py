"""Tests for clinical_hitl_gate state machine, policy invariants, and CLI."""

from __future__ import annotations

import json
import pytest

from clinical_hitl_gate import (
    ClinicalHitlGate,
    GatePolicy,
    InvalidTransitionError,
    PolicyViolationError,
    ReviewDecision,
    ReviewState,
    RiskTier,
    SignoffRequirementError,
    summarize_queue,
    verify_audit_chain,
)
from clinical_hitl_gate.cli import main as cli_main


def test_cannot_finalize_without_explicit_signoff() -> None:
    gate = ClinicalHitlGate()
    case = gate.submit_case(
        case_id="C-001",
        patient_ref="P-100",
        recommendation="Start amoxicillin 500mg TID.",
        confidence=0.99,
        risk_tier=RiskTier.LOW,
        created_epoch=1_700_000_000,
    )
    assert case.state is ReviewState.QUEUED_FOR_REVIEW

    with pytest.raises(SignoffRequirementError):
        gate.finalize(case, actor_id="ehr_sync", timestamp_epoch=1_700_000_030)

    assert case.state is ReviewState.QUEUED_FOR_REVIEW
    assert case.finalized_recommendation is None


def test_confidence_floor_triggers_escalation_and_attending_requirement() -> None:
    gate = ClinicalHitlGate()
    case = gate.submit_case(
        case_id="C-002",
        patient_ref="P-200",
        recommendation="Administer alteplase.",
        confidence=0.72,
        risk_tier=RiskTier.HIGH,
        created_epoch=1_700_000_000,
    )
    assert case.state is ReviewState.NEEDS_ESCALATION
    assert case.requires_attending is True
    assert case.required_signoffs == 2

    # Non-attending clinician cannot claim escalated case requiring attending first
    with pytest.raises(PolicyViolationError):
        gate.claim_case(
            case, clinician_id="rn-1", role="RN", timestamp_epoch=1_700_000_060
        )

    # Attending claims and approves with edits
    gate.claim_case(
        case, clinician_id="md-1", role="MD", timestamp_epoch=1_700_000_060
    )
    gate.record_signoff(
        case,
        clinician_id="md-1",
        role="MD",
        decision=ReviewDecision.APPROVE_WITH_EDITS,
        timestamp_epoch=1_700_000_120,
        rationale="Hold thrombolytic pending head CT.",
        edited_recommendation="STAT non-contrast head CT before thrombolytic decision.",
    )
    # Needs second distinct clinician before SIGNED_OFF
    assert case.state is ReviewState.QUEUED_FOR_REVIEW

    # Same clinician cannot provide the second signoff
    with pytest.raises(SignoffRequirementError):
        gate.claim_case(
            case, clinician_id="md-1", role="MD", timestamp_epoch=1_700_000_150
        )

    # Second distinct clinician signs off -> SIGNED_OFF -> FINALIZED
    gate.claim_case(
        case, clinician_id="pharm-1", role="PHARMD", timestamp_epoch=1_700_000_180
    )
    gate.record_signoff(
        case,
        clinician_id="pharm-1",
        role="PHARMD",
        decision=ReviewDecision.APPROVE,
        timestamp_epoch=1_700_000_210,
        rationale="Agreed with CT-first plan.",
    )
    assert case.state is ReviewState.SIGNED_OFF

    gate.finalize(case, actor_id="ehr_sync", timestamp_epoch=1_700_000_240)
    assert case.state is ReviewState.FINALIZED
    assert (
        case.finalized_recommendation
        == "STAT non-contrast head CT before thrombolytic decision."
    )
    assert verify_audit_chain(case) is True


def test_rejection_and_staleness_expiration_block_finalization() -> None:
    policy = GatePolicy(max_review_age_seconds=300)
    gate = ClinicalHitlGate(policy=policy)

    # Rejection path requires rationale
    rejected_case = gate.submit_case(
        case_id="C-003",
        patient_ref="P-300",
        recommendation="Prescribe NSAID for acute pain.",
        confidence=0.85,
        risk_tier=RiskTier.MODERATE,
        created_epoch=1_700_000_000,
    )
    gate.claim_case(
        rejected_case, clinician_id="pa-1", role="PA", timestamp_epoch=1_700_000_030
    )
    with pytest.raises(PolicyViolationError):
        gate.record_signoff(
            rejected_case,
            clinician_id="pa-1",
            role="PA",
            decision=ReviewDecision.REJECT,
            timestamp_epoch=1_700_000_060,
            rationale="",
        )
    gate.record_signoff(
        rejected_case,
        clinician_id="pa-1",
        role="PA",
        decision=ReviewDecision.REJECT,
        timestamp_epoch=1_700_000_060,
        rationale="Patient has stage 4 CKD.",
    )
    assert rejected_case.state is ReviewState.REJECTED
    with pytest.raises(SignoffRequirementError):
        gate.finalize(rejected_case, actor_id="ehr", timestamp_epoch=1_700_000_090)

    # Staleness expiration path
    stale_case = gate.submit_case(
        case_id="C-004",
        patient_ref="P-400",
        recommendation="Order chest X-ray.",
        confidence=0.92,
        risk_tier=RiskTier.LOW,
        created_epoch=1_700_000_000,
    )
    with pytest.raises(PolicyViolationError):
        gate.claim_case(
            stale_case, clinician_id="np-1", role="NP", timestamp_epoch=1_700_000_500
        )
    assert stale_case.state is ReviewState.EXPIRED
    assert verify_audit_chain(stale_case) is True


def test_tampered_audit_log_blocks_finalization() -> None:
    gate = ClinicalHitlGate()
    case = gate.submit_case(
        case_id="C-005",
        patient_ref="P-500",
        recommendation="Repeat HbA1c in 3 months.",
        confidence=0.91,
        risk_tier=RiskTier.LOW,
        created_epoch=1_700_000_000,
    )
    gate.claim_case(
        case, clinician_id="md-2", role="MD", timestamp_epoch=1_700_000_030
    )
    gate.record_signoff(
        case,
        clinician_id="md-2",
        role="MD",
        decision=ReviewDecision.APPROVE,
        timestamp_epoch=1_700_000_060,
    )
    assert case.state is ReviewState.SIGNED_OFF

    # Tamper with an earlier audit event by replacing its reason
    original = case.audit_log[0]
    tampered = type(original)(
        seq=original.seq,
        timestamp_epoch=original.timestamp_epoch,
        from_state=original.from_state,
        to_state=original.to_state,
        actor_id=original.actor_id,
        action=original.action,
        reason="tampered reason",
        prev_hash=original.prev_hash,
        event_hash=original.event_hash,
    )
    case.audit_log[0] = tampered

    assert verify_audit_chain(case) is False
    with pytest.raises(PolicyViolationError):
        gate.finalize(case, actor_id="ehr_sync", timestamp_epoch=1_700_000_090)


def test_invalid_inputs_and_transitions_rejected() -> None:
    gate = ClinicalHitlGate()
    with pytest.raises(ValueError):
        gate.evaluate(confidence=1.2, risk_tier=RiskTier.LOW)
    with pytest.raises(ValueError):
        gate.evaluate(confidence=float("nan"), risk_tier=RiskTier.LOW)

    case = gate.submit_case(
        case_id="C-006",
        patient_ref="P-600",
        recommendation="Order CBC.",
        confidence=0.80,
        risk_tier=RiskTier.LOW,
        created_epoch=1_700_000_000,
    )
    with pytest.raises(InvalidTransitionError):
        gate.record_signoff(
            case,
            clinician_id="md-3",
            role="MD",
            decision=ReviewDecision.APPROVE,
            timestamp_epoch=1_700_000_010,
        )

    summary = summarize_queue([case])
    assert summary["total_cases"] == 1
    assert summary["by_state"]["queued_for_review"] == 1
    assert summary["audit_chain_valid_count"] == 1


def test_cli_demo_and_evaluate(capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = cli_main(["--demo"])
    assert exit_code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["summary"]["total_cases"] == 3
    assert payload["summary"]["by_state"]["finalized"] == 2
    assert payload["summary"]["by_state"]["queued_for_review"] == 1
    assert "explicit signoff is required" in payload["blocked_finalization_example"]["error"]

    eval_code = cli_main(["evaluate", "--confidence", "0.75", "--risk-tier", "high"])
    assert eval_code == 0
    eval_payload = json.loads(capsys.readouterr().out)
    assert eval_payload["triggers_escalation"] is True
    assert eval_payload["initial_state"] == "needs_escalation"
    assert eval_payload["required_signoffs"] == 2
