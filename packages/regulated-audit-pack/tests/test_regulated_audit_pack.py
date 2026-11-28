"""Tests for regulated-audit-pack."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from regulated_audit_pack import (
    GENESIS_HASH,
    AuditError,
    AuditLedger,
    AuditPack,
    build_demo_pack,
    compute_merkle_root,
    verify_chain,
    verify_pack,
)
from regulated_audit_pack.cli import main as cli_main


def test_demo_pack_deterministic_and_valid() -> None:
    pack_a = build_demo_pack()
    pack_b = build_demo_pack()

    assert pack_a.to_dict() == pack_b.to_dict()
    assert pack_a.entries[0].previous_hash == GENESIS_HASH
    assert pack_a.head_hash == pack_a.entries[-1].entry_hash
    assert pack_a.summary.total_entries == 5
    assert pack_a.summary.total_decisions == 2
    assert pack_a.summary.total_overrides == 1
    assert pack_a.summary.override_rate == 0.5

    report = verify_pack(pack_a)
    assert report.valid is True
    assert report.entries_checked == 5
    assert report.issues == []


def test_tampering_with_payload_detected_by_verify_pack() -> None:
    pack_dict = build_demo_pack().to_dict()
    # Mutate a decision outcome after sealing
    pack_dict["entries"][1]["payload"]["outcome"] = "approve"

    report = verify_pack(pack_dict)
    assert report.valid is False
    codes = {issue.code for issue in report.issues}
    assert "HASH_TAMPERED" in codes


def test_strict_lineage_blocks_unregistered_model_and_orphan_override() -> None:
    ledger = AuditLedger(strict_lineage=True)

    with pytest.raises(AuditError, match="unregistered model version"):
        ledger.record_decision(
            timestamp="2026-02-01T10:00:00Z",
            actor_id="svc",
            decision_id="DEC-1",
            model_id="triage-net",
            model_version="1.0.0",
            subject_id="PAT-1",
            outcome="escalate",
            confidence=0.9,
            input_digest="sha256:abc",
            policy_version="pol-1",
        )

    with pytest.raises(AuditError, match="unknown decision_id"):
        ledger.record_override(
            timestamp="2026-02-01T10:05:00Z",
            actor_id="reviewer-1",
            override_id="OVR-1",
            target_decision_id="DEC-999",
            new_outcome="routine",
            justification="Reviewed chart.",
            authority_role="attending",
        )


def test_timestamp_regression_and_invalid_confidence_rejected() -> None:
    ledger = AuditLedger(strict_lineage=True)
    ledger.register_model(
        timestamp="2026-02-01T12:00:00Z",
        actor_id="gov",
        model_id="risk-clf",
        version="1.0.0",
        artifact_digest="sha256:123",
        risk_tier="high",
        approved_by="committee",
    )

    with pytest.raises(AuditError, match="precedes previous entry timestamp"):
        ledger.record_decision(
            timestamp="2026-02-01T11:59:59Z",
            actor_id="svc",
            decision_id="DEC-1",
            model_id="risk-clf",
            model_version="1.0.0",
            subject_id="SUB-1",
            outcome="flag",
            confidence=0.75,
            input_digest="sha256:xyz",
            policy_version="p1",
        )

    with pytest.raises(AuditError, match="confidence must be within"):
        ledger.record_decision(
            timestamp="2026-02-01T12:01:00Z",
            actor_id="svc",
            decision_id="DEC-2",
            model_id="risk-clf",
            model_version="1.0.0",
            subject_id="SUB-2",
            outcome="flag",
            confidence=1.25,
            input_digest="sha256:xyz",
            policy_version="p1",
        )


def test_verify_chain_catches_broken_link_and_merkle_root_empty() -> None:
    assert compute_merkle_root([]) == GENESIS_HASH

    pack = build_demo_pack()
    entries = list(pack.entries)
    # Drop entry 1 to break sequence and previous_hash continuity
    broken = [entries[0], entries[2]]
    report = verify_chain(broken)
    assert report.valid is False
    codes = {issue.code for issue in report.issues}
    assert "SEQUENCE_GAP" in codes
    assert "PREV_HASH_MISMATCH" in codes


def test_cli_demo_assemble_and_verify(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = cli_main(["--demo"])
    assert exit_code == 0
    demo_output = json.loads(capsys.readouterr().out)
    assert demo_output["verification"]["valid"] is True
    assert demo_output["pack"]["pack_id"] == "PACK-CREDIT-2026-01-15"

    events_file = tmp_path / "events.json"
    pack_file = tmp_path / "sealed.json"
    events_file.write_text(
        json.dumps(
            [
                {
                    "event_type": "model_registration",
                    "timestamp": "2026-03-01T08:00:00Z",
                    "actor_id": "governance",
                    "payload": {
                        "model_id": "claims-triage",
                        "version": "1.2.0",
                        "artifact_digest": "sha256:aaa",
                        "risk_tier": "medium",
                        "approved_by": "risk-board",
                    },
                },
                {
                    "event_type": "ai_decision",
                    "timestamp": "2026-03-01T08:05:00Z",
                    "actor_id": "claims-engine",
                    "payload": {
                        "decision_id": "CLM-100",
                        "model_id": "claims-triage",
                        "model_version": "1.2.0",
                        "subject_id": "POL-55",
                        "outcome": "manual_review",
                        "confidence": 0.64,
                        "input_digest": "sha256:bbb",
                        "policy_version": "claims-2026.1",
                    },
                },
            ]
        ),
        encoding="utf-8",
    )

    rc_assemble = cli_main(
        [
            "assemble",
            str(events_file),
            "--pack-id",
            "PACK-CLAIMS-01",
            "--jurisdiction",
            "EU",
            "--regulation",
            "EU AI Act",
            "--sealed-at",
            "2026-03-01T09:00:00Z",
            "--output",
            str(pack_file),
        ]
    )
    assert rc_assemble == 0
    assembled = json.loads(capsys.readouterr().out)
    assert assembled["pack_id"] == "PACK-CLAIMS-01"
    assert pack_file.exists()

    rc_verify = cli_main(["verify", str(pack_file)])
    assert rc_verify == 0
    verified = json.loads(capsys.readouterr().out)
    assert verified["valid"] is True
    assert verified["entries_checked"] == 2

    # Tamper with sealed file on disk and ensure CLI returns exit code 1
    tampered = AuditPack.from_dict(json.loads(pack_file.read_text(encoding="utf-8"))).to_dict()
    tampered["regulation"] = "Tampered Regulation"
    pack_file.write_text(json.dumps(tampered), encoding="utf-8")

    rc_bad = cli_main(["verify", str(pack_file)])
    assert rc_bad == 1
    bad_report = json.loads(capsys.readouterr().out)
    assert bad_report["valid"] is False
    assert any(i["code"] == "PACK_DIGEST_MISMATCH" for i in bad_report["issues"])
