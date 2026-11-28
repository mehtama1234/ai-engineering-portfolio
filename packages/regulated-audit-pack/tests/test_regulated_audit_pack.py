"""Tests for regulated-audit-pack."""

from __future__ import annotations

import json
from pathlib import Path

import sqlite3
import zipfile

import pytest

from regulated_audit_pack import (
    GENESIS_HASH,
    AuditError,
    AuditLedger,
    AuditPack,
    CFRPart11Exporter,
    ChainAuditor,
    ElectronicSignature,
    SQLiteAuditLog,
    build_demo_pack,
    compute_merkle_root,
    verify_chain,
    verify_merkle_proof,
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


def test_sqlite_merkle_log_append_only_checkpoints_and_proofs(tmp_path: Path) -> None:
    db_path = tmp_path / "ledger.sqlite"
    key = "test-hmac-key"
    demo_pack = build_demo_pack()

    with SQLiteAuditLog(db_path, strict_lineage=True, signing_key=key) as log:
        for entry in demo_pack.entries:
            log.append_entry(
                event_type=entry.event_type,
                timestamp=entry.timestamp,
                actor_id=entry.actor_id,
                payload=entry.payload,
                signer_meaning="authorship",
            )
        cp = log.create_checkpoint(created_at="2026-01-15T17:05:00Z")
        assert cp.up_to_sequence == 4
        assert log.count == 5
        assert log.merkle_root == demo_pack.merkle_root
        assert log.head_hash == demo_pack.head_hash

        # Verify Merkle inclusion proofs for every leaf
        for idx in range(log.count):
            proof = log.merkle_proof(idx)
            assert verify_merkle_proof(proof) is True

        # Append-only SQL triggers must reject UPDATE and DELETE
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            log.connection.execute(
                "UPDATE audit_entries SET actor_id = 'mallory' WHERE sequence = 0"
            )
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            log.connection.execute("DELETE FROM audit_entries WHERE sequence = 0")

    auditor = ChainAuditor()
    result = auditor.audit_sqlite(db_path, signing_key=key)
    assert result.valid is True
    assert result.entries_verified == 5
    assert result.checkpoints_verified == 1
    assert result.findings == []


def test_chain_auditor_detects_single_byte_sqlite_tampering(tmp_path: Path) -> None:
    db_path = tmp_path / "clean.sqlite"
    tampered_raw_path = tmp_path / "tampered_raw.sqlite"
    tampered_sql_path = tmp_path / "tampered_sql.sqlite"
    key = "audit-secret"

    with SQLiteAuditLog(db_path, strict_lineage=True, signing_key=key) as log:
        for entry in build_demo_pack().entries:
            log.append_entry(
                event_type=entry.event_type,
                timestamp=entry.timestamp,
                actor_id=entry.actor_id,
                payload=entry.payload,
                signer_meaning="review",
            )
        log.create_checkpoint(created_at="2026-01-15T17:05:00Z")

    auditor = ChainAuditor()
    assert auditor.audit_sqlite(db_path, signing_key=key).valid is True

    # Adversarial Case 1: Flip a single byte inside a stored payload string on disk
    raw_bytes = bytearray(db_path.read_bytes())
    target = b"APP-88412"
    pos = raw_bytes.find(target)
    assert pos != -1
    raw_bytes[pos + len(target) - 1] ^= 0x01  # '2' -> '3' (1-bit / 1-byte flip)
    tampered_raw_path.write_bytes(bytes(raw_bytes))

    raw_report = auditor.audit_sqlite(tampered_raw_path, signing_key=key)
    assert raw_report.valid is False
    assert any(f.code in {"HASH_TAMPERED", "SQLITE_INTEGRITY_FAILED"} for f in raw_report.findings)

    # Adversarial Case 2: Attacker drops triggers and mutates a row via SQL
    tampered_sql_path.write_bytes(db_path.read_bytes())
    conn = sqlite3.connect(tampered_sql_path)
    with conn:
        conn.execute("DROP TRIGGER prevent_audit_entries_update")
        conn.execute(
            "UPDATE audit_entries SET actor_id = 'compromised-actor' WHERE sequence = 1"
        )
    conn.close()

    sql_report = auditor.audit_sqlite(tampered_sql_path, signing_key=key)
    assert sql_report.valid is False
    codes = {f.code for f in sql_report.findings}
    assert "APPEND_ONLY_TRIGGERS_MISSING" in codes
    assert "HASH_TAMPERED" in codes


def test_cfr11_export_bundle_deterministic_and_tamper_evident(tmp_path: Path) -> None:
    pack = build_demo_pack()
    key = "cfr11-signing-key"
    sig = ElectronicSignature.create(
        signer_id="qa-001",
        signer_name="Dr. Maya Lin",
        role="Head of Clinical QA",
        signed_at="2026-01-15T17:10:00Z",
        meaning="approval",
        record_digest=pack.pack_digest,
        signing_key=key,
    )

    bundle_a_path = tmp_path / "bundle_a.zip"
    bundle_b_path = tmp_path / "bundle_b.zip"
    bundle_a = CFRPart11Exporter.export_bundle(
        pack,
        exported_at="2026-01-15T17:15:00Z",
        signatures=[sig],
        signing_key=key,
        output_path=bundle_a_path,
    )
    bundle_b = CFRPart11Exporter.export_bundle(
        pack,
        exported_at="2026-01-15T17:15:00Z",
        signatures=[sig],
        signing_key=key,
        output_path=bundle_b_path,
    )

    assert bundle_a.archive_sha256 == bundle_b.archive_sha256
    assert bundle_a.archive_bytes == bundle_b.archive_bytes

    auditor = ChainAuditor()
    valid_report = auditor.audit_cfr11_bundle(bundle_a_path, signing_key=key)
    assert valid_report.valid is True
    assert valid_report.entries_verified == 5

    # Wrong HMAC key must fail verification
    bad_key_report = auditor.audit_cfr11_bundle(bundle_a_path, signing_key="wrong-key")
    assert bad_key_report.valid is False
    assert any(f.code == "MANIFEST_HMAC_INVALID" for f in bad_key_report.findings)

    # Single-byte tamper inside human_readable_report.txt inside the ZIP archive
    tampered_zip = tmp_path / "bundle_tampered.zip"
    with zipfile.ZipFile(bundle_a_path, "r") as zin, zipfile.ZipFile(tampered_zip, "w") as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "human_readable_report.txt":
                mutated = bytearray(data)
                mutated[0] ^= 0x01
                data = bytes(mutated)
            zout.writestr(item, data)

    tampered_report = auditor.audit_cfr11_bundle(tampered_zip, signing_key=key)
    assert tampered_report.valid is False
    assert any(f.code == "BUNDLE_FILE_TAMPERED" for f in tampered_report.findings)


def test_sqlite_reopen_preserves_lineage_and_cfr11_validation_edges(tmp_path: Path) -> None:
    db_path = tmp_path / "reopen.sqlite"
    with SQLiteAuditLog(db_path, strict_lineage=True) as log:
        log.append_entry(
            event_type="model_registration",
            timestamp="2026-04-01T10:00:00Z",
            actor_id="gov",
            payload={
                "model_id": "sepsis-alert",
                "version": "1.0.0",
                "artifact_digest": "sha256:abc",
                "risk_tier": "critical",
                "approved_by": "board",
            },
        )

    # Reopen from disk: lineage & monotonic clock must still be enforced
    with SQLiteAuditLog(db_path, strict_lineage=True) as reopened:
        assert reopened.count == 1
        with pytest.raises(AuditError, match="precedes previous entry timestamp"):
            reopened.append_entry(
                event_type="ai_decision",
                timestamp="2026-04-01T09:59:59Z",
                actor_id="svc",
                payload={
                    "decision_id": "D-1",
                    "model_id": "sepsis-alert",
                    "model_version": "1.0.0",
                },
            )
        reopened.append_entry(
            event_type="ai_decision",
            timestamp="2026-04-01T10:01:00Z",
            actor_id="svc",
            payload={
                "decision_id": "D-1",
                "model_id": "sepsis-alert",
                "model_version": "1.0.0",
                "subject_id": "P-1",
                "outcome": "alert",
                "confidence": 0.91,
                "input_digest": "sha256:in1",
                "policy_version": "pol-1",
            },
        )
        assert reopened.count == 2

    with pytest.raises(AuditError, match="meaning must be one of"):
        ElectronicSignature.create(
            signer_id="u1",
            signer_name="User One",
            role="QA",
            signed_at="2026-04-01T10:02:00Z",
            meaning="casual_nod",
            record_digest="abc",
        )


def test_cli_bench_flag_and_subcommand_receipts(capsys: pytest.CaptureFixture[str]) -> None:
    rc_flag = cli_main(["--bench"])
    assert rc_flag == 0
    receipt_a = json.loads(capsys.readouterr().out)
    assert receipt_a["status"] == "ok"
    assert receipt_a["entries_appended"] == 64
    assert receipt_a["receipts"]["sqlite_audit_valid"] is True
    assert receipt_a["receipts"]["merkle_proof_valid"] is True
    assert receipt_a["receipts"]["single_byte_tamper_detected"] is True
    assert receipt_a["receipts"]["cfr11_bundle_valid"] is True

    rc_sub = cli_main(["bench", "--entries", "64"])
    assert rc_sub == 0
    receipt_b = json.loads(capsys.readouterr().out)
    assert receipt_b["receipts"]["merkle_root"] == receipt_a["receipts"]["merkle_root"]
    assert receipt_b["receipts"]["head_hash"] == receipt_a["receipts"]["head_hash"]
    assert receipt_b["receipts"]["cfr11_archive_sha256"] == receipt_a["receipts"]["cfr11_archive_sha256"]
