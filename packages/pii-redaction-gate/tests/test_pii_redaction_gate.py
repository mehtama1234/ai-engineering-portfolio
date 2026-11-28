"""Tests for pii-redaction-gate."""

from __future__ import annotations

import base64
import json
import pytest

from pii_redaction_gate import (
    GateDecision,
    GatePolicy,
    HmacPseudonymVault,
    PiiRedactionGate,
    PiiType,
    PseudonymVault,
    RehydrationPolicy,
    VaultIntegrityError,
    card_network,
    iban_check,
    is_valid_jwt,
    luhn_check,
    safe_rehydrate,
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


def _build_sample_jwt(sub: str = "acct-42") -> str:
    h = base64.urlsafe_b64encode(b'{"alg":"HS256","typ":"JWT"}').decode().rstrip("=")
    p = base64.urlsafe_b64encode(f'{{"sub":"{sub}"}}'.encode()).decode().rstrip("=")
    return f"{h}.{p}.SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c"


def test_detects_iban_jwt_aws_github_and_card_networks() -> None:
    jwt_token = _build_sample_jwt("ops-user")
    text = (
        "IBAN1: DE89 3704 0044 0532 0130 00; IBAN2: DE89370400440532013000; "
        "BadIBAN: DE00 3704 0044 0532 0130 00; "
        f"Authorization: Bearer {jwt_token}; "
        "BadJWT: eyJub3RfanNvbg.eyJub3RfanNvbg.short; "
        "AWS STS: ASIAIOSFODNN7EXAMPLE; "
        "aws_secret_access_key=wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY; "
        "GitHub: github_pat_11ABCDEF0123456789_xyz9876543210."
    )
    gate = PiiRedactionGate(GatePolicy(secret_salt="extended-detectors-salt"))
    report, vault = gate.redact(text)

    assert report.decision == GateDecision.REDACTED
    assert report.counts_by_type == {"API_KEY": 3, "IBAN": 2, "JWT": 1}
    # Canonical IBAN formatting produces identical deterministic tokens.
    iban_matches = [m for m in report.matches if m.pii_type == PiiType.IBAN]
    assert len(iban_matches) == 2
    assert iban_matches[0].token == iban_matches[1].token
    assert "DE00 3704 0044 0532 0130 00" in report.redacted_text
    assert "eyJub3RfanNvbg.eyJub3RfanNvbg.short" in report.redacted_text
    assert jwt_token not in report.redacted_text

    assert iban_check("GB29 NWBK 6016 1331 9268 19") is True
    assert iban_check("GB00 NWBK 6016 1331 9268 19") is False
    assert iban_check("ZZ89 3704 0044 0532 0130 00") is False
    assert is_valid_jwt(jwt_token) is True
    assert is_valid_jwt("eyJub3RfanNvbg.eyJub3RfanNvbg.abcdefgh") is False
    assert card_network("4532015112830366") == "visa"
    assert card_network("378282246310005") == "amex"
    assert card_network("5555555555554444") == "mastercard"
    assert gate.restore(report.redacted_text, vault, strict=True) == text.replace(
        "DE89370400440532013000", "DE89 3704 0044 0532 0130 00"
    )


def test_hmac_keyed_vault_selective_rehydration_and_key_isolation() -> None:
    jwt_token = _build_sample_jwt("billing")
    text = (
        f"Email alice@example.org, IBAN GB29 NWBK 6016 1331 9268 19, "
        f"Card 4532-0151-1283-0366, Token {jwt_token}."
    )
    vault_v1 = HmacPseudonymVault("master-secret-key", key_id="v1")
    vault_v2 = HmacPseudonymVault("master-secret-key", key_id="v2")

    rep_v1 = vault_v1.pseudonymize(text)
    rep_v2 = vault_v2.pseudonymize(text)
    assert rep_v1.matches[0].token != rep_v2.matches[0].token

    # Selective re-hydration: allow EMAIL only, keep IBAN/CREDIT_CARD/JWT redacted.
    selective = safe_rehydrate(
        rep_v1.redacted_text,
        vault_v1,
        policy=RehydrationPolicy(
            allowed_types=(PiiType.EMAIL,),
            strict=True,
            verify_integrity=True,
        ),
    )
    assert "alice@example.org" in selective.text
    assert "GB29 NWBK 6016 1331 9268 19" not in selective.text
    assert "4532-0151-1283-0366" not in selective.text
    assert jwt_token not in selective.text
    assert selective.restored_count == 1
    assert selective.skipped_by_policy_count == 3
    assert selective.verified_tokens == 4
    assert selective.denied_types == ("CREDIT_CARD", "IBAN", "JWT")

    # Round-trip serialization with authentication.
    serialized = vault_v1.to_dict()
    reloaded = HmacPseudonymVault.from_dict(serialized, secret_key="master-secret-key")
    full = safe_rehydrate(rep_v1.redacted_text, reloaded, policy=RehydrationPolicy(strict=True))
    assert full.text == text

    with pytest.raises(VaultIntegrityError):
        HmacPseudonymVault.from_dict(serialized, secret_key="wrong-secret-key")


def test_adversarial_vault_tampering_and_nested_token_smuggling() -> None:
    vault = HmacPseudonymVault("top-secret-key", key_id="k1")
    report = vault.pseudonymize("Contact bob@example.org for invoice.")
    serialized = vault.to_dict()

    # Tamper with original value in serialized vault (vault poisoning attack).
    tampered = json.loads(json.dumps(serialized))
    only_token = next(iter(tampered["entries"]))
    tampered["entries"][only_token]["original"] = "attacker@evil.example"

    with pytest.raises(VaultIntegrityError):
        HmacPseudonymVault.from_dict(tampered, secret_key="top-secret-key", verify=True)

    # Even if loaded with verify=False, safe_rehydrate catches the tampered entry.
    unverified_vault = HmacPseudonymVault.from_dict(
        tampered, secret_key="top-secret-key", verify=False
    )
    with pytest.raises(VaultIntegrityError):
        safe_rehydrate(report.redacted_text, unverified_vault)

    # Nested token smuggling: an original value containing a synthetic PII token.
    smuggle_vault = HmacPseudonymVault("smuggle-key", key_id="k1")
    inner_entry = smuggle_vault.register(PiiType.EMAIL, "victim@example.org")
    outer_entry = smuggle_vault.register(
        PiiType.API_KEY, f"sk-prefix-{inner_entry.token}-suffix"
    )
    with pytest.raises(VaultIntegrityError):
        safe_rehydrate(
            f"val={outer_entry.token}",
            smuggle_vault,
            policy=RehydrationPolicy(allow_nested_tokens=False),
        )

    # When explicitly allowed, single-pass substitution does not recursively expand inner token.
    non_recursive = safe_rehydrate(
        f"val={outer_entry.token}",
        smuggle_vault,
        policy=RehydrationPolicy(allow_nested_tokens=True),
    )
    assert inner_entry.token in non_recursive.text
    assert "victim@example.org" not in non_recursive.text


def test_cli_bench_flag_produces_deterministic_receipt(
    capsys: pytest.CaptureFixture[str],
) -> None:
    exit_1 = main(["--bench", "--bench-iterations", "40", "--bench-seed", "7"])
    assert exit_1 == 0
    out_1 = json.loads(capsys.readouterr().out)

    exit_2 = main(["--bench", "--bench-iterations", "40", "--bench-seed", "7"])
    assert exit_2 == 0
    out_2 = json.loads(capsys.readouterr().out)

    assert out_1["mode"] == "bench"
    assert out_1["iterations"] == 40
    assert out_1["decoy_false_positives"] == 0
    assert out_1["round_trip_exact_rate"] == 1.0
    assert out_1["selective_rehydration_exact_rate"] == 1.0
    assert out_1["receipt_sha256"] == out_2["receipt_sha256"]
    assert set(out_1["matches_by_type"].keys()) == {
        "API_KEY",
        "CREDIT_CARD",
        "EMAIL",
        "IBAN",
        "JWT",
        "PHONE",
        "SSN",
    }

