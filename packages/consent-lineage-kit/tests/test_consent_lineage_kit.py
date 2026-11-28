"""Tests for consent_lineage_kit."""

from __future__ import annotations

import json
from pathlib import Path
import pytest

from consent_lineage_kit import (
    ConsentGrant,
    ConsentLineageLedger,
    LineageNode,
    build_demo_ledger,
    load_ledger_from_dict,
)
from consent_lineage_kit.cli import main as cli_main


def test_compliant_ledger_passes_audit_and_verifies_hash_chain() -> None:
    ledger = ConsentLineageLedger()
    ledger.register_grant(
        ConsentGrant(
            grant_id="G-1",
            patient_id="P-1",
            purposes=("clinical_care", "quality_audit"),
            granted_at="2026-01-01T00:00:00Z",
            retention_days=60,
        )
    )
    ledger.register_node(
        LineageNode(
            node_id="raw_1",
            node_type="raw_record",
            purpose="clinical_care",
            created_at="2026-01-02T00:00:00Z",
            retention_until="2026-02-28T00:00:00Z",
            patient_ids=("P-1",),
        )
    )
    ledger.register_node(
        LineageNode(
            node_id="audit_table",
            node_type="cohort_extract",
            purpose="quality_audit",
            created_at="2026-01-05T00:00:00Z",
            retention_until="2026-02-28T00:00:00Z",
            parent_ids=("raw_1",),
        )
    )

    report = ledger.audit(as_of="2026-02-01T00:00:00Z")
    assert report.compliant is True
    assert report.ledger_integrity_ok is True
    assert report.violations == []
    assert len(report.ledger_hash) == 64


def test_revocation_propagation_and_sla_overdue_detection() -> None:
    ledger = ConsentLineageLedger()
    ledger.register_grant(
        ConsentGrant(
            grant_id="G-10",
            patient_id="P-10",
            purposes=("outcomes_research",),
            granted_at="2026-01-01T00:00:00Z",
            retention_days=120,
        )
    )
    ledger.register_node(
        LineageNode(
            node_id="raw_10",
            node_type="raw_record",
            purpose="outcomes_research",
            created_at="2026-01-02T00:00:00Z",
            retention_until="2026-04-01T00:00:00Z",
            patient_ids=("P-10",),
        )
    )
    ledger.register_node(
        LineageNode(
            node_id="features_10",
            node_type="feature_store",
            purpose="outcomes_research",
            created_at="2026-01-05T00:00:00Z",
            retention_until="2026-04-01T00:00:00Z",
            parent_ids=("raw_10",),
        )
    )
    ledger.register_node(
        LineageNode(
            node_id="model_10",
            node_type="model_artifact",
            purpose="outcomes_research",
            created_at="2026-01-08T00:00:00Z",
            retention_until="2026-04-01T00:00:00Z",
            parent_ids=("features_10",),
        )
    )

    ledger.revoke_grant("G-10", "2026-02-01T00:00:00Z", reason="withdrawal")
    ledger.mark_node_purged("raw_10", "2026-02-01T12:00:00Z")

    report = ledger.audit(as_of="2026-02-05T00:00:00Z", revocation_sla_hours=72)
    assert report.compliant is False
    codes = {v.code for v in report.violations}
    assert codes == {"REVOCATION_NOT_PROPAGATED"}
    offending_nodes = {v.node_id for v in report.violations}
    assert offending_nodes == {"features_10", "model_10"}

    plan = report.revocation_plans["P-10"]
    by_node = {item.node_id: item for item in plan}
    assert by_node["raw_10"].action == "ALREADY_PURGED"
    assert by_node["raw_10"].overdue is False
    assert by_node["features_10"].action == "REBUILD_EXTRACT"
    assert by_node["features_10"].overdue is True
    assert by_node["model_10"].action == "RETRAIN_OR_UNLEARN_MODEL"
    assert by_node["model_10"].lineage_path == ("raw_10", "features_10", "model_10")


def test_purpose_limitation_retention_and_derived_artifact_violations() -> None:
    ledger = ConsentLineageLedger()
    ledger.register_grant(
        ConsentGrant(
            grant_id="G-20",
            patient_id="P-20",
            purposes=("clinical_care",),
            granted_at="2026-01-01T00:00:00Z",
            retention_days=30,
            allow_derived_artifacts=False,
        )
    )
    ledger.register_node(
        LineageNode(
            node_id="raw_20",
            node_type="raw_record",
            purpose="clinical_care",
            created_at="2026-01-02T00:00:00Z",
            retention_until="2026-03-01T00:00:00Z",  # exceeds 30-day retention ceiling
            patient_ids=("P-20",),
        )
    )
    ledger.register_node(
        LineageNode(
            node_id="derived_care",
            node_type="cohort_extract",
            purpose="clinical_care",
            created_at="2026-01-05T00:00:00Z",
            retention_until="2026-01-20T00:00:00Z",
            parent_ids=("raw_20",),
        )
    )
    ledger.register_node(
        LineageNode(
            node_id="model_training_set",
            node_type="feature_store",
            purpose="model_training",
            created_at="2026-01-06T00:00:00Z",
            retention_until="2026-01-20T00:00:00Z",
            parent_ids=("raw_20",),
        )
    )

    report = ledger.audit(as_of="2026-01-15T00:00:00Z")
    assert report.compliant is False
    assert report.summary_by_code["RETENTION_WINDOW_EXCEEDED"] == 1
    assert report.summary_by_code["DERIVED_ARTIFACT_DISALLOWED"] == 1
    assert report.summary_by_code["PURPOSE_EXCEEDED"] == 1


def test_edge_case_validation_rejects_invalid_inputs() -> None:
    # Naive timestamp without timezone
    with pytest.raises(ValueError, match="timezone"):
        ConsentGrant(
            grant_id="G-bad",
            patient_id="P-bad",
            purposes=("clinical_care",),
            granted_at="2026-01-01T00:00:00",
            retention_days=30,
        )

    # Non-positive retention window
    with pytest.raises(ValueError, match="retention_days"):
        ConsentGrant(
            grant_id="G-bad2",
            patient_id="P-bad",
            purposes=("clinical_care",),
            granted_at="2026-01-01T00:00:00Z",
            retention_days=0,
        )

    # Missing parent node
    ledger = ConsentLineageLedger()
    with pytest.raises(ValueError, match="Parent node"):
        ledger.register_node(
            LineageNode(
                node_id="orphan",
                node_type="cohort_extract",
                purpose="clinical_care",
                created_at="2026-01-05T00:00:00Z",
                retention_until="2026-02-05T00:00:00Z",
                parent_ids=("does_not_exist",),
            )
        )

    # Child created before parent
    ledger.register_node(
        LineageNode(
            node_id="parent_node",
            node_type="raw_record",
            purpose="clinical_care",
            created_at="2026-01-10T00:00:00Z",
            retention_until="2026-02-10T00:00:00Z",
            patient_ids=("P-1",),
        )
    )
    with pytest.raises(ValueError, match="precedes"):
        ledger.register_node(
            LineageNode(
                node_id="early_child",
                node_type="cohort_extract",
                purpose="clinical_care",
                created_at="2026-01-09T00:00:00Z",
                retention_until="2026-02-10T00:00:00Z",
                parent_ids=("parent_node",),
            )
        )


def test_cli_demo_and_file_input(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    exit_code = cli_main(["--demo"])
    assert exit_code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["compliant"] is False
    assert payload["ledger_integrity_ok"] is True
    assert "REVOCATION_NOT_PROPAGATED" in payload["summary_by_code"]

    # Also test --input + --plan-patient
    ledger_json = {
        "grants": [
            {
                "grant_id": "G-99",
                "patient_id": "P-99",
                "purposes": ["clinical_care"],
                "granted_at": "2026-01-01T00:00:00Z",
                "retention_days": 60,
            }
        ],
        "nodes": [
            {
                "node_id": "ehr_99",
                "node_type": "raw_record",
                "purpose": "clinical_care",
                "created_at": "2026-01-02T00:00:00Z",
                "retention_until": "2026-02-20T00:00:00Z",
                "patient_ids": ["P-99"],
            }
        ],
        "revocations": [
            {
                "grant_id": "G-99",
                "revoked_at": "2026-01-10T00:00:00Z",
                "reason": "patient_withdrawal",
            }
        ],
    }
    input_file = tmp_path / "ledger.json"
    input_file.write_text(json.dumps(ledger_json), encoding="utf-8")

    # Verify load_ledger_from_dict roundtrip
    loaded = load_ledger_from_dict(ledger_json)
    assert loaded.verify_ledger_integrity() is True

    rc = cli_main(
        [
            "--input",
            str(input_file),
            "--as-of",
            "2026-01-15T00:00:00Z",
            "--plan-patient",
            "P-99",
        ]
    )
    assert rc == 0
    plan_out = json.loads(capsys.readouterr().out)
    assert plan_out["patient_id"] == "P-99"
    assert plan_out["steps"][0]["action"] == "DELETE_RECORD"
    assert plan_out["steps"][0]["overdue"] is True

    # Verify --fail-on-violation returns exit code 2
    rc_fail = cli_main(
        ["--input", str(input_file), "--as-of", "2026-01-15T00:00:00Z", "--fail-on-violation"]
    )
    assert rc_fail == 2
    capsys.readouterr()

    # Verify demo helper directly
    demo_ledger, demo_as_of = build_demo_ledger()
    assert demo_ledger.audit(demo_as_of).total_nodes == 3
