"""Unit and CLI tests for model-card-auditor."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from model_card_auditor import (
    AuditPolicy,
    __version__,
    audit_model_card,
    audit_registry,
    sample_model_cards,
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
