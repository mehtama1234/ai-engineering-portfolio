"""Unit and CLI tests for model-card-auditor."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from model_card_auditor import (
    AuditPolicy,
    StalenessPolicy,
    __version__,
    audit_model_card,
    audit_registry,
    build_signed_attestation,
    classify_eu_ai_act_risk,
    evaluate_regulatory_controls,
    evaluate_staleness_alerts,
    generate_staleness_digest,
    sample_model_cards,
    verify_signed_attestation,
)
from model_card_auditor.cli import main


def _valid_high_risk_card() -> dict:
    return {
        "model_id": "fraud-detector-v3",
        "version": "3.1.2",
        "risk_tier": "high",
        "registry_uri": "s3://governance-models/fraud-detector/3.1.2",
        "artifact_sha256": "0123456789abcdef" * 4,
        "intended_use": {
            "primary_domains": ["payment-fraud-detection"],
            "out_of_scope_uses": ["credit-scoring", "hiring"],
            "geographic_regions": ["US", "UK"],
            "max_autonomy_level": "human_on_the_loop",
            "min_confidence_threshold": 0.9,
        },
        "owner": {
            "name": "Alex Rivera",
            "email": "alex.rivera@example.com",
            "team": "Payments Risk",
        },
        "signoffs": [
            {
                "reviewer": "Alex Rivera",
                "role": "model_owner",
                "email": "alex.rivera@example.com",
                "approved": True,
                "signed_at": "2026-04-01",
            },
            {
                "reviewer": "Jordan Chen",
                "role": "risk_officer",
                "email": "jordan.chen@example.com",
                "approved": True,
                "signed_at": "2026-04-02",
            },
        ],
        "review": {
            "registered_at": "2026-01-10",
            "last_reviewed_at": "2026-04-02",
            "review_expires_at": "2026-09-25",
        },
    }


def test_valid_high_risk_card_passes_with_full_score() -> None:
    assert __version__ == "0.1.0"
    report = audit_model_card(_valid_high_risk_card(), reference_date="2026-06-01")
    assert report.passed is True
    assert report.status == "pass"
    assert report.compliance_score == 100
    assert report.days_until_expiry == 116
    assert report.findings == []


def test_expiring_soon_emits_warning_and_passes() -> None:
    card = _valid_high_risk_card()
    report = audit_model_card(card, reference_date="2026-09-10")
    assert report.passed is True
    assert report.status == "pass_with_warnings"
    assert report.days_until_expiry == 15
    assert any(f.code == "REVIEW_EXPIRING_SOON" for f in report.findings)
    assert report.compliance_score == 95


def test_expired_review_and_cadence_violation_fail() -> None:
    card = _valid_high_risk_card()
    card["review"]["review_expires_at"] = "2026-12-31"  # 273 days > 180-day high-risk limit
    cadence_report = audit_model_card(card, reference_date="2026-06-01")
    assert cadence_report.passed is False
    assert any(f.code == "REVIEW_CADENCE_EXCEEDED" for f in cadence_report.findings)

    card["review"]["review_expires_at"] = "2026-05-01"
    expired_report = audit_model_card(card, reference_date="2026-06-01")
    assert expired_report.passed is False
    assert expired_report.days_until_expiry == -31
    assert any(f.code == "REVIEW_EXPIRED" for f in expired_report.findings)


def test_intended_use_conflict_and_autonomous_tier_restriction() -> None:
    card = _valid_high_risk_card()
    card["intended_use"]["out_of_scope_uses"].append("Payment Fraud Detection")
    card["intended_use"]["max_autonomy_level"] = "autonomous"
    card["intended_use"]["min_confidence_threshold"] = 1.5

    report = audit_model_card(card, reference_date="2026-06-01")
    codes = {f.code for f in report.findings}
    assert report.passed is False
    assert "INTENDED_USE_CONFLICT" in codes
    assert "AUTONOMOUS_DISALLOWED_FOR_TIER" in codes
    assert "INVALID_CONFIDENCE_THRESHOLD" in codes


def test_owner_signoff_separation_of_duties_and_rejection() -> None:
    card = _valid_high_risk_card()
    card["signoffs"] = [
        {
            "reviewer": "Alex Rivera",
            "role": "model_owner",
            "email": "alex.rivera@example.com",
            "approved": True,
            "signed_at": "2026-04-01",
        }
    ]
    report = audit_model_card(card, reference_date="2026-06-01")
    codes = {f.code for f in report.findings}
    assert report.passed is False
    assert "INSUFFICIENT_SIGNOFFS" in codes
    assert "MISSING_REQUIRED_SIGNOFF_ROLES" in codes
    assert "SEPARATION_OF_DUTIES_VIOLATION" in codes

    card["signoffs"].append(
        {
            "reviewer": "Jordan Chen",
            "role": "risk_officer",
            "email": "jordan.chen@example.com",
            "approved": False,
            "signed_at": "2026-04-03",
        }
    )
    rejected_report = audit_model_card(card, reference_date="2026-06-01")
    assert any(f.code == "SIGNOFF_REJECTED" for f in rejected_report.findings)


def test_registry_audit_detects_duplicate_registrations() -> None:
    card_a = _valid_high_risk_card()
    card_b = _valid_high_risk_card()
    summary = audit_registry([card_a, card_b], reference_date="2026-06-01")
    assert summary.total_cards == 2
    assert summary.passed_cards == 1
    assert summary.failed_cards == 1
    assert summary.duplicate_registrations == ["fraud-detector-v3@3.1.2"]
    assert any(f.code == "DUPLICATE_REGISTRATION" for f in summary.reports[1].findings)


def test_custom_policy_and_invalid_reference_date() -> None:
    card = _valid_high_risk_card()
    strict_policy = AuditPolicy(expiry_warning_days=120)
    report = audit_model_card(card, reference_date="2026-06-01", policy=strict_policy)
    assert report.status == "pass_with_warnings"

    with pytest.raises(ValueError, match="Invalid reference_date"):
        audit_model_card(card, reference_date="not-a-date")


def test_cli_demo_and_file_input(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = main(["--demo", "--reference-date", "2026-06-01"])
    assert exit_code == 0
    demo_payload = json.loads(capsys.readouterr().out)
    assert demo_payload["total_cards"] == len(sample_model_cards())
    assert demo_payload["passed_cards"] == 1
    assert demo_payload["failed_cards"] == 1

    card_path = tmp_path / "card.json"
    card_path.write_text(json.dumps(_valid_high_risk_card()), encoding="utf-8")
    strict_exit = main(
        ["--input", str(card_path), "--reference-date", "2026-06-01", "--strict"]
    )
    assert strict_exit == 0
    file_payload = json.loads(capsys.readouterr().out)
    assert file_payload["status"] == "pass"
    assert file_payload["model_id"] == "fraud-detector-v3"


def test_eu_ai_act_and_nist_rmf_control_mapping_pass_and_adversarial_failures() -> None:
    valid_card = _valid_high_risk_card()
    ctrl_report = evaluate_regulatory_controls(valid_card, reference_date="2026-06-01")
    assert ctrl_report.eu_ai_act_risk_category == "high"
    assert ctrl_report.overall_compliant is True
    assert ctrl_report.controls_failed == 0
    assert ctrl_report.framework_coverage["EU_AI_ACT"]["passed"] == 5
    assert ctrl_report.framework_coverage["NIST_AI_RMF"]["passed"] == 4

    # Adversarial card: EU AI Act Art. 5 prohibited domain + autonomous high-risk + conflict
    bad_card = _valid_high_risk_card()
    bad_card["intended_use"]["primary_domains"] = ["Social-Scoring", "payment-fraud-detection"]
    bad_card["intended_use"]["max_autonomy_level"] = "autonomous"
    bad_card["intended_use"]["out_of_scope_uses"].append("social scoring")
    bad_card["signoffs"] = bad_card["signoffs"][:1]

    assert classify_eu_ai_act_risk(bad_card) == "unacceptable"
    bad_ctrl = evaluate_regulatory_controls(bad_card, reference_date="2026-06-01")
    assert bad_ctrl.overall_compliant is False
    failed_ids = {c.control_id for c in bad_ctrl.checks if c.status == "fail"}
    assert "EU-AI-ACT-ART-5" in failed_ids
    assert "EU-AI-ACT-ART-14" in failed_ids
    assert "NIST-GOVERN-1.2" in failed_ids
    assert "NIST-MAP-1.1" in failed_ids


def test_automated_staleness_and_expiry_alerts_with_escalation_and_edge_cases() -> None:
    expired_card = _valid_high_risk_card()
    expired_card["model_id"] = "expired-model"
    expired_card["review"]["review_expires_at"] = "2026-05-01"  # 31 days overdue
    expired_card["signoffs"][0]["signed_at"] = "2025-10-01"  # > 180 days old

    critical_soon_card = _valid_high_risk_card()
    critical_soon_card["model_id"] = "expiring-soon-model"
    critical_soon_card["review"]["review_expires_at"] = "2026-06-05"  # 4 days left

    notice_card = _valid_high_risk_card()
    notice_card["model_id"] = "notice-model"
    notice_card["review"]["review_expires_at"] = "2026-07-20"  # 49 days left

    missing_review_card = _valid_high_risk_card()
    missing_review_card["model_id"] = "missing-review-model"
    missing_review_card.pop("review")

    digest = generate_staleness_digest(
        [notice_card, critical_soon_card, expired_card, missing_review_card],
        reference_date="2026-06-01",
        staleness_policy=StalenessPolicy(),
    )
    assert digest.total_cards_scanned == 4
    assert digest.critical_alerts >= 4  # expired + stale_signoff + critical_soon + missing_review
    assert digest.notice_alerts == 1
    assert digest.escalations_required >= 3
    # Deterministic prioritization: critical alerts come before notice alerts
    assert digest.alerts[0].severity == "critical"
    assert digest.alerts[-1].severity == "notice"

    expired_alerts = evaluate_staleness_alerts(expired_card, reference_date="2026-06-01")
    types = {a.alert_type for a in expired_alerts}
    assert "review_expired" in types
    assert "stale_signoff" in types
    exp_alert = next(a for a in expired_alerts if a.alert_type == "review_expired")
    assert exp_alert.escalation_required is True
    assert exp_alert.recommended_action == "suspend_deployment"


def test_signed_jsonld_compliance_attestation_verification_and_tamper_detection() -> None:
    card = _valid_high_risk_card()
    key = "unit-test-hmac-secret-2026"
    attestation = build_signed_attestation(
        card,
        signing_key=key,
        issuer="urn:mca:issuer:test-suite",
        key_id="k1",
        reference_date="2026-06-01",
    )

    assert "https://www.w3.org/ns/credentials/v2" in attestation["@context"]
    assert "ModelCardComplianceAttestation" in attestation["type"]
    assert attestation["credentialSubject"]["passed"] is True
    assert attestation["credentialSubject"]["regulatoryCompliant"] is True
    assert attestation["proof"]["type"] == "HmacSha256Signature2026"

    valid, reason = verify_signed_attestation(attestation, signing_key=key)
    assert valid is True
    assert reason == "valid"

    # Wrong signing key must fail signature verification
    ok_wrong_key, reason_wrong_key = verify_signed_attestation(
        attestation, signing_key="wrong-key"
    )
    assert ok_wrong_key is False
    assert reason_wrong_key == "signature_mismatch"

    # Tampering with credentialSubject must fail digest verification
    tampered = json.loads(json.dumps(attestation))
    tampered["credentialSubject"]["complianceScore"] = 42
    ok_tampered, reason_tampered = verify_signed_attestation(tampered, signing_key=key)
    assert ok_tampered is False
    assert reason_tampered == "payload_digest_mismatch"

    # Missing proof and empty signing key edge cases
    no_proof = {k: v for k, v in attestation.items() if k != "proof"}
    assert verify_signed_attestation(no_proof, signing_key=key) == (False, "missing_proof")
    with pytest.raises(ValueError, match="signing_key must be non-empty"):
        build_signed_attestation(card, signing_key="", reference_date="2026-06-01")


def test_cli_bench_and_extended_demo_flags(capsys: pytest.CaptureFixture[str]) -> None:
    bench_exit = main(["--bench", "--bench-cards", "100", "--reference-date", "2026-06-01"])
    assert bench_exit == 0
    bench_out = json.loads(capsys.readouterr().out)
    assert bench_out["benchmark"] == "model-card-auditor"
    assert bench_out["card_count"] == 100
    assert bench_out["attestations_signed_and_verified"] == 25
    assert bench_out["timings_ms"]["total_ms"] < 200.0
    assert bench_out["receipts"]["total_alerts"] > 0

    demo_exit = main(
        [
            "--demo",
            "--reference-date",
            "2026-06-01",
            "--controls",
            "--alerts",
            "--attest-key",
            "cli-demo-key",
        ]
    )
    assert demo_exit == 0
    demo_out = json.loads(capsys.readouterr().out)
    assert len(demo_out["regulatory_controls"]) == len(sample_model_cards())
    assert demo_out["staleness_digest"]["total_cards_scanned"] == len(sample_model_cards())
    assert len(demo_out["attestations"]) == len(sample_model_cards())
    for att in demo_out["attestations"]:
        assert verify_signed_attestation(att, signing_key="cli-demo-key") == (True, "valid")
