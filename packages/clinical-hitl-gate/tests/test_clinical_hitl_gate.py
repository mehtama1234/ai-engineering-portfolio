"""Tests for clinical_hitl_gate state machine, policy invariants, and CLI."""

from __future__ import annotations

import json
import pytest

from clinical_hitl_gate import (
    ClinicalHitlGate,
    GatePolicy,
    InvalidTransitionError,
    OverrideCategory,
    OverrideTaxonomyRegistry,
    PolicyViolationError,
    ReviewDecision,
    ReviewState,
    RiskTier,
    SignoffRequirementError,
    SlaAlertSeverity,
    SlaPolicy,
    TwoPersonEscalationEngine,
    TwoPersonEscalationPolicy,
    TwoPersonEscalationStatus,
    evaluate_sla_alerts,
    export_fhir_decision_json,
    export_fhir_decision_record,
    summarize_queue,
    summarize_sla_alerts,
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


def test_two_person_critical_signoff_escalation_and_policy_guards() -> None:
    gate = ClinicalHitlGate()
    engine = TwoPersonEscalationEngine(
        TwoPersonEscalationPolicy(
            require_two_attendings_for_critical=True,
            require_distinct_roles=True,
            cosign_window_seconds=300,
            strict_cosign_window=True,
        )
    )
    base_ts = 1_700_000_000
    case = gate.submit_case(
        case_id="C-CRIT-01",
        patient_ref="P-901",
        recommendation="Administer emergent pressor infusion.",
        confidence=0.96,
        risk_tier=RiskTier.CRITICAL,
        created_epoch=base_ts,
    )

    initial_receipt = engine.evaluate_status(case, now_epoch=base_ts + 10)
    assert initial_receipt.status is TwoPersonEscalationStatus.AWAITING_PRIMARY
    assert initial_receipt.escalated is True

    # Non-attending blocked when require_two_attendings_for_critical=True
    gate.claim_case(case, clinician_id="np-1", role="NP", timestamp_epoch=base_ts + 20)
    with pytest.raises(PolicyViolationError):
        engine.record_critical_signoff(
            gate,
            case,
            clinician_id="np-1",
            role="NP",
            decision=ReviewDecision.APPROVE,
            timestamp_epoch=base_ts + 30,
        )

    # Escalate back to queue via NP, then first attending (MD) signs off
    gate.record_signoff(
        case,
        clinician_id="np-1",
        role="NP",
        decision=ReviewDecision.ESCALATE,
        timestamp_epoch=base_ts + 35,
        rationale="Requires dual attending signoff.",
    )
    gate.claim_case(case, clinician_id="md-10", role="MD", timestamp_epoch=base_ts + 40)
    _, partial_receipt = engine.record_critical_signoff(
        gate,
        case,
        clinician_id="md-10",
        role="MD",
        decision=ReviewDecision.APPROVE,
        timestamp_epoch=base_ts + 60,
        rationale="Primary attending verified.",
    )
    assert partial_receipt.status is TwoPersonEscalationStatus.AWAITING_COSIGNER
    assert partial_receipt.primary_clinician_id == "md-10"

    # Second MD blocked by require_distinct_roles=True
    gate.claim_case(case, clinician_id="md-11", role="MD", timestamp_epoch=base_ts + 80)
    with pytest.raises(PolicyViolationError):
        engine.record_critical_signoff(
            gate,
            case,
            clinician_id="md-11",
            role="MD",
            decision=ReviewDecision.APPROVE,
            timestamp_epoch=base_ts + 90,
        )

    # Late co-sign blocked by strict_cosign_window=True (60 + 400 > 300)
    gate.record_signoff(
        case,
        clinician_id="md-11",
        role="MD",
        decision=ReviewDecision.ESCALATE,
        timestamp_epoch=base_ts + 95,
        rationale="Routing to DO co-signer.",
    )
    gate.claim_case(case, clinician_id="do-20", role="DO", timestamp_epoch=base_ts + 100)
    with pytest.raises(PolicyViolationError):
        engine.record_critical_signoff(
            gate,
            case,
            clinician_id="do-20",
            role="DO",
            decision=ReviewDecision.APPROVE,
            timestamp_epoch=base_ts + 460,
        )

    # Timely DO co-sign satisfies two-person critical policy
    _, satisfied_receipt = engine.record_critical_signoff(
        gate,
        case,
        clinician_id="do-20",
        role="DO",
        decision=ReviewDecision.APPROVE,
        timestamp_epoch=base_ts + 150,
        rationale="Independent DO attending co-sign complete.",
    )
    assert satisfied_receipt.status is TwoPersonEscalationStatus.SATISFIED
    assert satisfied_receipt.escalated is False
    assert satisfied_receipt.cosigner_clinician_id == "do-20"
    assert case.state is ReviewState.SIGNED_OFF


def test_sla_timeout_alerts_cover_warning_critical_breached_and_cosign() -> None:
    gate = ClinicalHitlGate()
    sla_policy = SlaPolicy(
        tier_sla_seconds={
            RiskTier.LOW: 1000,
            RiskTier.MODERATE: 400,
            RiskTier.HIGH: 200,
            RiskTier.CRITICAL: 100,
        },
        warning_ratio=0.75,
        critical_ratio=0.90,
        cosign_sla_seconds=60,
    )
    base_ts = 1_700_000_000

    # Breached critical case (elapsed=120 > 100)
    c_breached = gate.submit_case(
        case_id="SLA-1",
        patient_ref="P-1",
        recommendation="Stat intervention.",
        confidence=0.96,
        risk_tier=RiskTier.CRITICAL,
        created_epoch=base_ts,
    )
    # Critical alert high-risk case (elapsed=185 / 200 = 0.925 >= 0.90)
    c_crit = gate.submit_case(
        case_id="SLA-2",
        patient_ref="P-2",
        recommendation="High-risk titration.",
        confidence=0.92,
        risk_tier=RiskTier.HIGH,
        created_epoch=base_ts - 65,
    )
    # Warning moderate case (elapsed=320 / 400 = 0.80 >= 0.75)
    c_warn = gate.submit_case(
        case_id="SLA-3",
        patient_ref="P-3",
        recommendation="Moderate lab follow-up.",
        confidence=0.88,
        risk_tier=RiskTier.MODERATE,
        created_epoch=base_ts - 200,
    )
    # Partial critical case with breached co-sign SLA
    c_cosign = gate.submit_case(
        case_id="SLA-4",
        patient_ref="P-4",
        recommendation="Critical anticoagulant order.",
        confidence=0.97,
        risk_tier=RiskTier.CRITICAL,
        created_epoch=base_ts + 40,
    )
    gate.claim_case(c_cosign, clinician_id="md-1", role="MD", timestamp_epoch=base_ts + 45)
    gate.record_signoff(
        c_cosign,
        clinician_id="md-1",
        role="MD",
        decision=ReviewDecision.APPROVE,
        timestamp_epoch=base_ts + 50,
    )

    now_epoch = base_ts + 120
    alerts = evaluate_sla_alerts(
        [c_breached, c_crit, c_warn, c_cosign],
        now_epoch=now_epoch,
        sla_policy=sla_policy,
    )
    by_key = {(a.case_id, a.alert_type): a for a in alerts}
    assert by_key[("SLA-1", "review_sla")].severity is SlaAlertSeverity.BREACHED
    assert by_key[("SLA-2", "review_sla")].severity is SlaAlertSeverity.CRITICAL
    assert by_key[("SLA-3", "review_sla")].severity is SlaAlertSeverity.WARNING
    assert by_key[("SLA-4", "cosign_sla")].severity is SlaAlertSeverity.BREACHED

    summary = summarize_sla_alerts(alerts)
    assert summary["by_severity"]["breached"] == 2
    assert summary["breached_case_ids"] == ["SLA-1", "SLA-4"]
    assert summary["worst_remaining_seconds"] == -20

    # Adversarial: now_epoch preceding created_epoch raises ValueError
    with pytest.raises(ValueError):
        evaluate_sla_alerts([c_breached], now_epoch=base_ts - 1, sla_policy=sla_policy)


def test_override_reason_taxonomy_capture_and_validation() -> None:
    gate = ClinicalHitlGate()
    registry = OverrideTaxonomyRegistry()
    base_ts = 1_700_000_000

    case = gate.submit_case(
        case_id="OVR-100",
        patient_ref="P-700",
        recommendation="Start metformin 1000mg BID.",
        confidence=0.89,
        risk_tier=RiskTier.MODERATE,
        created_epoch=base_ts,
    )
    gate.claim_case(case, clinician_id="md-7", role="MD", timestamp_epoch=base_ts + 20)

    # Unknown taxonomy code rejected
    with pytest.raises(PolicyViolationError):
        registry.capture_override(
            gate,
            case,
            clinician_id="md-7",
            role="MD",
            decision=ReviewDecision.REJECT,
            reason_code="OVR-UNKNOWN-99",
            timestamp_epoch=base_ts + 40,
            clinical_note="Invalid code test.",
        )

    # Missing clinical_note rejected when code requires it
    with pytest.raises(PolicyViolationError):
        registry.capture_override(
            gate,
            case,
            clinician_id="md-7",
            role="MD",
            decision=ReviewDecision.REJECT,
            reason_code="OVR-CONTRA-01",
            timestamp_epoch=base_ts + 40,
            clinical_note="   ",
        )

    # Non-override decision (APPROVE) rejected
    with pytest.raises(PolicyViolationError):
        registry.capture_override(
            gate,
            case,
            clinician_id="md-7",
            role="MD",
            decision=ReviewDecision.APPROVE,
            reason_code="OVR-CONTRA-01",
            timestamp_epoch=base_ts + 40,
            clinical_note="Not an override.",
        )

    # Valid structured override capture
    record = registry.capture_override(
        gate,
        case,
        clinician_id="md-7",
        role="MD",
        decision=ReviewDecision.REJECT,
        reason_code="OVR-CONTRA-01",
        timestamp_epoch=base_ts + 50,
        clinical_note="eGFR 22 mL/min contraindication.",
    )
    assert record.category is OverrideCategory.CONTRAINDICATION
    assert record.triggers_safety_review is True
    assert len(record.record_hash) == 64
    assert case.state is ReviewState.REJECTED
    assert "[OVR-CONTRA-01:contraindication]" in case.signoffs[0].rationale

    summary = registry.summarize_overrides()
    assert summary["total_overrides"] == 1
    assert summary["safety_review_flagged"] == 1
    assert summary["by_code"]["OVR-CONTRA-01"] == 1


def test_fhir_decision_record_exporter_bundle_structure() -> None:
    gate = ClinicalHitlGate()
    registry = OverrideTaxonomyRegistry()
    engine = TwoPersonEscalationEngine()
    base_ts = 1_700_000_000

    case = gate.submit_case(
        case_id="FHIR-01",
        patient_ref="PAT-555",
        recommendation="Administer vancomycin 1500mg IV q12h.",
        confidence=0.91,
        risk_tier=RiskTier.CRITICAL,
        created_epoch=base_ts,
    )
    gate.claim_case(case, clinician_id="md-9", role="MD", timestamp_epoch=base_ts + 30)
    ovr = registry.capture_override(
        gate,
        case,
        clinician_id="md-9",
        role="MD",
        decision=ReviewDecision.APPROVE_WITH_EDITS,
        reason_code="OVR-DOSE-01",
        timestamp_epoch=base_ts + 60,
        clinical_note="Reduced to 1000mg for CrCl 35.",
        edited_recommendation="Administer vancomycin 1000mg IV q24h with trough.",
    )
    gate.claim_case(
        case, clinician_id="pharm-9", role="PHARMD", timestamp_epoch=base_ts + 90
    )
    _, receipt = engine.record_critical_signoff(
        gate,
        case,
        clinician_id="pharm-9",
        role="PHARMD",
        decision=ReviewDecision.APPROVE,
        timestamp_epoch=base_ts + 120,
        rationale="Pharmacist verified renal vancomycin dosing.",
    )
    gate.finalize(case, actor_id="ehr_bridge", timestamp_epoch=base_ts + 150)

    bundle = export_fhir_decision_record(
        case,
        overrides=[ovr],
        two_person_receipt=receipt,
    )
    assert bundle["resourceType"] == "Bundle"
    assert bundle["type"] == "collection"
    assert bundle["total"] == 3  # Task + Provenance + DetectedIssue(override)

    resources = {entry["resource"]["resourceType"]: entry["resource"] for entry in bundle["entry"]}
    assert resources["Task"]["status"] == "completed"
    assert resources["Task"]["priority"] == "stat"
    assert resources["Task"]["for"]["reference"] == "Patient/PAT-555"
    assert resources["Task"]["output"][0]["valueString"] == (
        "Administer vancomycin 1000mg IV q24h with trough."
    )
    assert len(resources["Provenance"]["signature"]) == 2
    assert resources["DetectedIssue"]["code"]["coding"][0]["code"] == "OVR-DOSE-01"

    # Canonical JSON round-trip is deterministic
    serialized = export_fhir_decision_json(
        case, overrides=[ovr], two_person_receipt=receipt
    )
    assert json.loads(serialized) == bundle


def test_cli_bench_outputs_deterministic_receipts_within_budget(
    capsys: pytest.CaptureFixture[str],
) -> None:
    exit_code = cli_main(["--bench", "--bench-cases", "120"])
    assert exit_code == 0
    receipt = json.loads(capsys.readouterr().out)
    assert receipt["benchmark"] == "clinical-hitl-gate-scale"
    assert receipt["case_count"] == 120
    assert receipt["audit_chains_verified"] == 120
    assert receipt["finalized_count"] + receipt["pending_count"] == 120
    assert receipt["critical_dual_signoff_satisfied"] > 0
    assert receipt["fhir_bundles_exported"] == receipt["finalized_count"]
    assert receipt["override_summary"]["total_overrides"] > 0
    assert receipt["sla_alert_summary"]["total_alerts"] > 0
    assert receipt["elapsed_ms"] <= 200.0
