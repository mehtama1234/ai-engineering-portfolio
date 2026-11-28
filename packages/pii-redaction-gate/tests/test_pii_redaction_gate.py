"""Tests for pii-redaction-gate."""

from __future__ import annotations

import json
import pytest

from pii_redaction_gate import (
    GateDecision,
    GatePolicy,
    PiiRedactionGate,
    PiiType,
    PseudonymVault,
    luhn_check,
    shannon_entropy,
)
from pii_redaction_gate.cli import main


def test_detects_all_five_pii_categories_and_round_trips() -> None:
    text = (
        "Email: jane.doe@example.com; Phone: +1 (415) 555-0192; "
        "SSN: 123-45-6789; Card: 4532-0151-1283-0366; "
        "AWS: AKIAIOSFODNN7EXAMPLE."
    )
    gate = PiiRedactionGate(GatePolicy(secret_salt="unit-test-salt"))
    report, vault = gate.redact(text)

    assert report.decision == GateDecision.REDACTED
    assert report.counts_by_type == {
        "API_KEY": 1,
        "CREDIT_CARD": 1,
        "EMAIL": 1,
        "PHONE": 1,
        "SSN": 1,
    }
    assert "jane.doe@example.com" not in report.redacted_text
    assert "123-45-6789" not in report.redacted_text
    assert "4532-0151-1283-0366" not in report.redacted_text
    assert "AKIAIOSFODNN7EXAMPLE" not in report.redacted_text

    restored = gate.restore(report.redacted_text, vault, strict=True)
    assert restored == text


def test_deterministic_pseudonyms_preserve_referential_integrity() -> None:
    text = "Primary: Alice@Example.org, secondary: alice@example.org"
    gate_a = PiiRedactionGate(GatePolicy(secret_salt="same-salt"))
    gate_b = PiiRedactionGate(GatePolicy(secret_salt="same-salt"))
    gate_other = PiiRedactionGate(GatePolicy(secret_salt="different-salt"))

    report_a, _ = gate_a.redact(text)
    report_b, _ = gate_b.redact(text)
    report_other, _ = gate_other.redact(text)

    assert report_a.redacted_text == report_b.redacted_text
    assert report_a.matches[0].token == report_a.matches[1].token
    assert report_a.matches[0].token != report_other.matches[0].token


def test_validation_rejects_invalid_ssn_luhn_and_low_entropy_secrets() -> None:
    text = (
        "Invalid SSNs: 000-12-3456, 666-12-3456, 900-12-3456, 123-00-4567. "
        "Invalid card (bad Luhn): 4532-0151-1283-0367. "
        "Low-entropy labeled key: api_key=aaaaaaaaaaaaaaaaaaaaaaaa."
    )
    gate = PiiRedactionGate()
    report, _ = gate.redact(text)

    assert report.decision == GateDecision.ALLOW
    assert report.matches == ()
    assert report.redacted_text == text
    assert luhn_check("4532015112830366") is True
    assert luhn_check("4532015112830367") is False
    assert shannon_entropy("aaaaaaaaaa") == 0.0


def test_block_policy_mask_mode_and_strict_restore_failure() -> None:
    policy = GatePolicy(
        secret_salt="policy-salt",
        mode="mask",
        block_on_types=(PiiType.SSN, PiiType.API_KEY),
    )
    gate = PiiRedactionGate(policy)
    report, vault = gate.redact("Secret key: sk-AbCdEfGhIjKlMnOpQrStUvWxYz")

    assert report.decision == GateDecision.BLOCKED
    assert report.blocked_types == ("API_KEY",)
    assert "[REDACTED:API_KEY]" in report.redacted_text
    assert vault.token_to_value == {}

    with pytest.raises(KeyError):
        gate.restore("Missing <<PII:EMAIL:deadbeef01>>", vault, strict=True)

    with pytest.raises(ValueError):
        GatePolicy(secret_salt="   ")


def test_vault_serialization_and_cli_execution(capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = main(["--demo"])
    assert exit_code == 0
    demo_payload = json.loads(capsys.readouterr().out)
    assert demo_payload["round_trip_exact_match"] is True
    assert demo_payload["report"]["decision"] == "REDACTED"

    exit_code = main(
        [
            "redact",
            "--text",
            "User bob@example.net with SSN 123-45-6789",
            "--salt",
            "cli-salt",
            "--include-vault",
        ]
    )
    assert exit_code == 0
    redact_payload = json.loads(capsys.readouterr().out)
    redacted_text = redact_payload["redacted_text"]
    vault_json = json.dumps(redact_payload["vault"])

    round_tripped_vault = PseudonymVault.from_dict(redact_payload["vault"])
    assert len(round_tripped_vault.token_to_value) == 2

    exit_code = main(
        ["restore", "--text", redacted_text, "--vault-json", vault_json, "--strict"]
    )
    assert exit_code == 0
    restore_payload = json.loads(capsys.readouterr().out)
    assert restore_payload["restored_text"] == "User bob@example.net with SSN 123-45-6789"
