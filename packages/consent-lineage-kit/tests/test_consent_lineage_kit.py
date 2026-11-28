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


def test_cascading_rtbf_propagation_datasets_chunks_checkpoints_and_waves() -> None:
    from consent_lineage_kit import (
        RTBFArtifact,
        RTBFPropagationPlanner,
        RevocationOrder,
    )

    planner = RTBFPropagationPlanner()
    planner.register_artifact(
        RTBFArtifact(
            artifact_id="ds_clinical",
            artifact_kind="dataset",
            created_at="2026-01-01T00:00:00Z",
            subject_ids=("U-1", "U-2"),
            purpose="fine_tuning",
        )
    )
    planner.register_artifact(
        RTBFArtifact(
            artifact_id="ds_public",
            artifact_kind="dataset",
            created_at="2026-01-01T00:00:00Z",
            subject_ids=("U-9",),
            purpose="fine_tuning",
        )
    )
    # Diamond merge chunk combining tainted and untainted datasets
    planner.register_artifact(
        RTBFArtifact(
            artifact_id="chunk_rag_01",
            artifact_kind="chunk",
            created_at="2026-01-03T00:00:00Z",
            parent_ids=("ds_clinical", "ds_public"),
            purpose="fine_tuning",
        )
    )
    planner.register_artifact(
        RTBFArtifact(
            artifact_id="chunk_clean_02",
            artifact_kind="chunk",
            created_at="2026-01-03T00:00:00Z",
            parent_ids=("ds_public",),
            purpose="fine_tuning",
        )
    )
    planner.register_artifact(
        RTBFArtifact(
            artifact_id="ckpt_sft_v1",
            artifact_kind="fine_tuned_checkpoint",
            created_at="2026-01-06T00:00:00Z",
            parent_ids=("chunk_rag_01", "chunk_clean_02"),
            purpose="fine_tuning",
        )
    )
    planner.register_artifact(
        RTBFArtifact(
            artifact_id="ckpt_lora_v2",
            artifact_kind="lora_adapter",
            created_at="2026-01-09T00:00:00Z",
            parent_ids=("ckpt_sft_v1",),
            purpose="fine_tuning",
        )
    )

    planner.record_revocation(
        RevocationOrder(
            order_id="RTBF-1",
            subject_id="U-1",
            revoked_at="2026-02-01T00:00:00Z",
        )
    )

    plan = planner.plan_propagation(as_of="2026-02-05T00:00:00Z", sla_hours=72)
    assert plan.revoked_subjects == ("U-1",)
    assert plan.tainted_datasets == ("ds_clinical",)
    assert plan.tainted_chunks == ("chunk_rag_01",)
    assert plan.tainted_checkpoints == ("ckpt_lora_v2", "ckpt_sft_v1")
    assert plan.total_tainted == 4
    assert plan.active_tainted == 4
    assert plan.overdue_count == 4
    assert len(plan.plan_digest) == 64

    # Clean artifacts are untouched
    tainted_ids = {item.artifact_id for item in plan.tainted_artifacts}
    assert "ds_public" not in tainted_ids
    assert "chunk_clean_02" not in tainted_ids

    # Topological execution waves strictly order dataset -> chunk -> sft -> lora
    assert [w.artifact_ids for w in plan.execution_waves] == [
        ("ds_clinical",),
        ("chunk_rag_01",),
        ("ckpt_sft_v1",),
        ("ckpt_lora_v2",),
    ]
    assert plan.execution_waves[0].depends_on_waves == ()
    assert plan.execution_waves[3].depends_on_waves == (2,)
    assert planner.verify_erasure_complete(as_of="2026-02-05T00:00:00Z") is False

    # Mark all tainted artifacts purged and verify completeness
    for aid in ("ds_clinical", "chunk_rag_01", "ckpt_sft_v1", "ckpt_lora_v2"):
        planner.mark_purged(aid, "2026-02-04T00:00:00Z")
    assert planner.verify_erasure_complete(as_of="2026-02-05T00:00:00Z") is True


def test_rtbf_temporal_causality_purpose_scope_and_validation() -> None:
    from consent_lineage_kit import (
        RTBFArtifact,
        RTBFPropagationPlanner,
        RevocationOrder,
    )

    planner = RTBFPropagationPlanner()
    planner.register_artifact(
        RTBFArtifact(
            artifact_id="ds_root",
            artifact_kind="dataset",
            created_at="2026-01-01T00:00:00Z",
            subject_ids=("U-7",),
            purpose="research",
        )
    )
    # Chunk created BEFORE ds_root was purged -> MUST remain tainted
    planner.register_artifact(
        RTBFArtifact(
            artifact_id="chunk_pre_purge",
            artifact_kind="chunk",
            created_at="2026-01-05T00:00:00Z",
            parent_ids=("ds_root",),
            purpose="research",
        )
    )
    planner.mark_purged("ds_root", "2026-01-10T00:00:00Z")

    # Clean chunk rebuilt AFTER ds_root was purged -> MUST NOT be tainted
    planner.register_artifact(
        RTBFArtifact(
            artifact_id="chunk_post_purge_clean",
            artifact_kind="chunk",
            created_at="2026-01-12T00:00:00Z",
            parent_ids=("ds_root",),
            purpose="research",
        )
    )
    # Dataset with a different purpose (clinical_care)
    planner.register_artifact(
        RTBFArtifact(
            artifact_id="ds_clinical_only",
            artifact_kind="dataset",
            created_at="2026-01-01T00:00:00Z",
            subject_ids=("U-7",),
            purpose="clinical_care",
        )
    )

    # Purpose-scoped revocation for "research" only, effective Feb 1
    planner.record_revocation(
        RevocationOrder(
            order_id="RTBF-scoped",
            subject_id="U-7",
            revoked_at="2026-02-01T00:00:00Z",
            purposes=("research",),
        )
    )

    # Before revocation timestamp, nothing is tainted
    early_plan = planner.plan_propagation(as_of="2026-01-20T00:00:00Z")
    assert early_plan.total_tainted == 0

    # After revocation: ds_root (already purged) + chunk_pre_purge (active) are tainted;
    # chunk_post_purge_clean and ds_clinical_only are NOT tainted.
    plan = planner.plan_propagation(as_of="2026-02-02T00:00:00Z")
    assert plan.tainted_datasets == ("ds_root",)
    assert plan.tainted_chunks == ("chunk_pre_purge",)
    assert plan.active_tainted == 1
    assert plan.already_purged_count == 1
    assert plan.execution_waves[0].artifact_ids == ("chunk_pre_purge",)

    # Adversarial / invalid inputs
    with pytest.raises(ValueError, match="artifact_kind"):
        RTBFArtifact(
            artifact_id="bad_kind",
            artifact_kind="unknown_blob",
            created_at="2026-01-01T00:00:00Z",
        )
    with pytest.raises(ValueError, match="remediation_cost"):
        RTBFArtifact(
            artifact_id="bad_cost",
            artifact_kind="dataset",
            created_at="2026-01-01T00:00:00Z",
            remediation_cost=-5.0,
        )
    with pytest.raises(ValueError, match="sla_hours"):
        planner.plan_propagation(as_of="2026-02-02T00:00:00Z", sla_hours=0)


def test_rtbf_planner_from_demo_ledger_integration() -> None:
    from consent_lineage_kit import RTBFPropagationPlanner

    ledger, as_of = build_demo_ledger()
    planner = RTBFPropagationPlanner.from_ledger(ledger)
    plan = planner.plan_propagation(as_of=as_of, sla_hours=72)

    assert plan.revoked_subjects == ("P-101",)
    assert plan.tainted_datasets == ("cohort_readmission_v1", "raw_ehr_2026q1")
    assert plan.tainted_checkpoints == ("risk_model_v2",)
    assert plan.already_purged_count == 1
    assert plan.active_tainted == 2

    # Deterministic JSON roundtrip
    decoded = json.loads(plan.to_json())
    assert decoded["plan_digest"] == plan.plan_digest
    assert decoded["active_tainted"] == 2


def test_cli_bench_outputs_fast_deterministic_json_receipt(
    capsys: pytest.CaptureFixture[str],
) -> None:
    rc1 = cli_main(["--bench"])
    assert rc1 == 0
    receipt1 = json.loads(capsys.readouterr().out)

    rc2 = cli_main(["--bench"])
    assert rc2 == 0
    receipt2 = json.loads(capsys.readouterr().out)

    assert receipt1["benchmark"] == "cascading_rtbf_propagation"
    assert receipt1["deterministic"] is True
    assert receipt1["plan_digest"] == receipt2["plan_digest"]
    assert receipt1["results"] == receipt2["results"]
    assert receipt1["results"]["tainted_datasets"] > 0
    assert receipt1["results"]["tainted_chunks"] > 0
    assert receipt1["results"]["tainted_checkpoints"] > 0
    assert receipt1["results"]["execution_waves"] >= 3
    assert receipt1["performance"]["total_ms"] < 200.0

