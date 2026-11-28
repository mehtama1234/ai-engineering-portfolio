"""Tests for safety_case_builder."""

from __future__ import annotations

import json
from pathlib import Path
import pytest

from safety_case_builder import (
    EvidenceStatus,
    GSNLink,
    GSNNode,
    Hazard,
    HazardRiskAssessment,
    HazardSeverity,
    ISO14971RiskMatrix,
    ISO14971Severity,
    LinkType,
    Mitigation,
    NodeType,
    OccurrenceProbability,
    OrphanClaimReason,
    RiskAcceptability,
    SafetyCase,
    Severity,
    build_demo_safety_case,
    detect_orphan_claims,
    export_mermaid_gsn,
    validate_safety_case,
)
from safety_case_builder.cli import main


def test_demo_safety_case_is_valid_and_fully_grounded() -> None:
    case = build_demo_safety_case()
    report = validate_safety_case(case)

    assert report.valid is True
    assert report.root_goal_ids == ("G1",)
    assert report.grounded_ratio == 1.0
    assert report.ungrounded_goals == ()
    assert report.issues == ()
    assert len(report.hazard_traces) == 2
    assert all(trace.fully_verified for trace in report.hazard_traces)

    # Round-trip JSON serialization must remain deterministic
    reloaded = SafetyCase.from_dict(case.to_dict())
    reloaded_report = validate_safety_case(reloaded)
    assert reloaded_report.to_dict() == report.to_dict()


def test_detects_gsn_grammar_violations_and_cycles() -> None:
    case = SafetyCase(case_id="SC-BAD-01", title="Broken GSN Graph")
    case.add_node(GSNNode("G1", NodeType.GOAL, "Top goal"))
    case.add_node(GSNNode("G2", NodeType.GOAL, "Sub goal"))
    case.add_node(GSNNode("C1", NodeType.CONTEXT, "Context"))
    case.add_node(
        GSNNode(
            "Sn1",
            NodeType.SOLUTION,
            "Evidence",
            artifact_ref="report.pdf",
            evidence_status=EvidenceStatus.VERIFIED,
        )
    )

    # Cycle G1 -> G2 -> G1
    case.add_link(GSNLink("G1", "G2", LinkType.SUPPORTED_BY))
    case.add_link(GSNLink("G2", "G1", LinkType.SUPPORTED_BY))
    # Invalid GSN grammar: SUPPORTED_BY pointing to CONTEXT, and SOLUTION supporting GOAL
    case.add_link(GSNLink("G1", "C1", LinkType.SUPPORTED_BY))
    case.add_link(GSNLink("Sn1", "G2", LinkType.SUPPORTED_BY))

    report = validate_safety_case(case)
    codes = {issue.code for issue in report.issues}

    assert report.valid is False
    assert "CIRCULAR_ARGUMENT" in codes
    assert "INVALID_GSN_LINK" in codes
    assert "NO_ROOT_GOAL" in codes
    assert report.grounded_ratio == 0.0


def test_detects_expired_evidence_and_unverified_hazard() -> None:
    case = build_demo_safety_case()
    # Evaluate after Sn1 expires (2027-03-15)
    report = validate_safety_case(case, reference_date="2027-04-01")

    codes = {issue.code for issue in report.issues}
    assert report.valid is False
    assert "EVIDENCE_EXPIRED" in codes
    assert "UNVERIFIED_HAZARD_MITIGATION" in codes
    assert "G2" in report.ungrounded_goals
    assert "G1" in report.ungrounded_goals
    assert "G3" in report.grounded_goals

    traces = {t.hazard_id: t for t in report.hazard_traces}
    assert traces["H1"].fully_verified is False
    assert traces["H2"].fully_verified is True


def test_detects_unmitigated_hazard_and_unlinked_mitigation() -> None:
    case = build_demo_safety_case()
    case.add_hazard(
        Hazard(
            hazard_id="H3",
            description="Loss of power to braking ECU.",
            severity=HazardSeverity.CATASTROPHIC,
            mitigation_ids=(),
        )
    )
    case.add_mitigation(
        Mitigation(
            mitigation_id="M3",
            description="Dual power bus without linked goal.",
            goal_ids=(),
        )
    )

    report = validate_safety_case(case)
    codes = {issue.code for issue in report.issues}
    assert report.valid is False
    assert "UNMITIGATED_HAZARD" in codes
    assert "UNLINKED_MITIGATION" in codes
    assert any(
        i.subject_id == "H3" and i.severity == Severity.ERROR for i in report.issues
    )


def test_cli_demo_export_and_strict_validation(
    tmp_path: Path, capsys: object
) -> None:
    # 1. --demo mode
    rc = main(["--demo"])
    assert rc == 0
    captured = capsys.readouterr()  # type: ignore[attr-defined]
    payload = json.loads(captured.out)
    assert payload["case_id"] == "SC-AEB-001"
    assert payload["valid"] is True

    # 2. Export demo and validate via --input with expired reference date + --strict
    exported = tmp_path / "demo_case.json"
    rc_export = main(["--export-demo", str(exported)])
    assert rc_export == 0
    assert exported.exists()
    capsys.readouterr()  # type: ignore[attr-defined]

    rc_strict = main(
        ["--input", str(exported), "--reference-date", "2028-01-01", "--strict"]
    )
    assert rc_strict == 1
    strict_out = json.loads(capsys.readouterr().out)  # type: ignore[attr-defined]
    assert strict_out["valid"] is False
    assert strict_out["summary"]["error_count"] >= 1


def test_iso14971_risk_matrix_enforces_verified_mitigations() -> None:
    matrix = ISO14971RiskMatrix()
    assert (
        matrix.classify(ISO14971Severity.CATASTROPHIC, OccurrenceProbability.OCCASIONAL)
        == RiskAcceptability.UNACCEPTABLE
    )
    assert (
        matrix.classify(ISO14971Severity.CATASTROPHIC, OccurrenceProbability.IMPROBABLE)
        == RiskAcceptability.ALARP
    )
    assert (
        matrix.classify(ISO14971Severity.NEGLIGIBLE, OccurrenceProbability.REMOTE)
        == RiskAcceptability.ACCEPTABLE
    )
    assert matrix.score(ISO14971Severity.CRITICAL, OccurrenceProbability.PROBABLE) == 16

    case = build_demo_safety_case()
    assessments = [
        HazardRiskAssessment.from_dict(
            {
                "hazard_id": "H1",
                "severity": "CATASTROPHIC",
                "initial_probability": "OCCASIONAL",
                "residual_probability": "IMPROBABLE",
            }
        ),
        HazardRiskAssessment(
            hazard_id="H2",
            severity=ISO14971Severity.CRITICAL,
            initial_probability=OccurrenceProbability.OCCASIONAL,
            residual_probability=OccurrenceProbability.IMPROBABLE,
        ),
    ]

    # With valid, non-expired evidence, both hazards reduce to ALARP (overall acceptable)
    valid_report = matrix.evaluate(assessments, case=case, reference_date="2026-06-01")
    assert valid_report.overall_acceptable is True
    assert valid_report.unacceptable_hazard_ids == ()
    assert set(valid_report.alarp_hazard_ids) == {"H1", "H2"}
    by_id = {ev.hazard_id: ev for ev in valid_report.evaluations}
    assert by_id["H1"].risk_reduced is True
    assert by_id["H1"].mitigation_verified is True

    # Adversarial case: after Sn1 expires, H1 cannot claim residual risk reduction
    expired_report = matrix.evaluate(
        assessments, case=case, reference_date="2027-04-01"
    )
    assert expired_report.overall_acceptable is False
    assert expired_report.unacceptable_hazard_ids == ("H1",)
    expired_by_id = {ev.hazard_id: ev for ev in expired_report.evaluations}
    assert expired_by_id["H1"].mitigation_verified is False
    assert expired_by_id["H1"].residual_probability == OccurrenceProbability.OCCASIONAL
    assert expired_by_id["H1"].residual_acceptability == RiskAcceptability.UNACCEPTABLE
    assert expired_by_id["H1"].requires_further_mitigation is True
    assert expired_by_id["H2"].mitigation_verified is True


def test_orphan_claim_detector_identifies_all_gap_modes() -> None:
    # 1. Demo case has zero orphan claims
    demo_report = detect_orphan_claims(build_demo_safety_case())
    assert demo_report.orphan_claim_count == 0
    assert demo_report.evidence_coverage_ratio == 1.0

    # 2. Adversarial graph with multiple distinct orphan-claim failure modes
    case = SafetyCase(
        case_id="SC-ORPHAN-01",
        title="Adversarial Orphan Claims",
        reference_date="2026-06-01",
    )
    case.add_node(GSNNode("G_ROOT", NodeType.GOAL, "Top claim with partial evidence"))
    case.add_node(GSNNode("G_OK", NodeType.GOAL, "Verified branch"))
    case.add_node(GSNNode("G_EMPTY", NodeType.GOAL, "Leaf goal with no support"))
    case.add_node(
        GSNNode("G_UNDEV", NodeType.GOAL, "Undeveloped goal", undeveloped=True)
    )
    case.add_node(GSNNode("G_PENDING", NodeType.GOAL, "Goal with pending solution"))
    case.add_node(GSNNode("G_CYC_A", NodeType.GOAL, "Cycle node A"))
    case.add_node(GSNNode("G_CYC_B", NodeType.GOAL, "Cycle node B"))
    case.add_node(
        GSNNode(
            "Sn_OK",
            NodeType.SOLUTION,
            "Verified evidence",
            artifact_ref="ok.pdf",
            evidence_status=EvidenceStatus.VERIFIED,
            expires_at="2027-01-01",
        )
    )
    case.add_node(
        GSNNode(
            "Sn_PEND",
            NodeType.SOLUTION,
            "Pending evidence",
            artifact_ref="pend.pdf",
            evidence_status=EvidenceStatus.PENDING,
        )
    )

    case.add_link(GSNLink("G_ROOT", "G_OK", LinkType.SUPPORTED_BY))
    case.add_link(GSNLink("G_ROOT", "G_EMPTY", LinkType.SUPPORTED_BY))
    case.add_link(GSNLink("G_OK", "Sn_OK", LinkType.SUPPORTED_BY))
    case.add_link(GSNLink("G_PENDING", "Sn_PEND", LinkType.SUPPORTED_BY))
    case.add_link(GSNLink("G_CYC_A", "G_CYC_B", LinkType.SUPPORTED_BY))
    case.add_link(GSNLink("G_CYC_B", "G_CYC_A", LinkType.SUPPORTED_BY))

    report = detect_orphan_claims(case)
    assert report.total_goals == 7
    assert report.evidenced_goal_count == 1
    assert report.orphan_claim_count == 6

    orphans = {c.goal_id: c for c in report.orphan_claims}
    assert "G_OK" not in orphans
    assert OrphanClaimReason.PARTIAL_EVIDENCE_GAP in orphans["G_ROOT"].reasons
    assert orphans["G_ROOT"].missing_support_leaves == ("G_EMPTY",)
    assert OrphanClaimReason.NO_SUPPORT in orphans["G_EMPTY"].reasons
    assert OrphanClaimReason.UNDEVELOPED in orphans["G_UNDEV"].reasons
    assert OrphanClaimReason.NO_VERIFIED_EVIDENCE in orphans["G_PENDING"].reasons
    assert orphans["G_PENDING"].missing_support_leaves == ("Sn_PEND",)
    assert OrphanClaimReason.CIRCULAR_DEPENDENCY in orphans["G_CYC_A"].reasons
    assert OrphanClaimReason.NO_REACHABLE_SOLUTION in orphans["G_CYC_A"].reasons


def test_mermaid_gsn_exporter_shapes_sanitization_and_hazards() -> None:
    case = build_demo_safety_case()
    diagram = export_mermaid_gsn(
        case,
        direction="LR",
        include_status_classes=True,
        include_hazards=True,
    )
    assert diagram.startswith("flowchart LR\n")
    assert 'G1["G1:' in diagram
    assert 'S1[/"S1:' in diagram
    assert 'Sn1(("Sn1:' in diagram
    assert 'C1("C1:' in diagram
    assert 'A1(["A1:' in diagram
    assert "G1 --> S1" in diagram
    assert "G1 -.-> C1" in diagram
    assert "subgraph Hazards_and_Mitigations" in diagram
    assert "HZ_H1 ==> MIT_M1" in diagram
    assert "class G1,G2,G3 grounded;" in diagram

    # Adversarial characters in IDs and statements + invalid direction guard
    tricky = SafetyCase(case_id="SC-TRICKY", title="Sanitization Test")
    tricky.add_node(
        GSNNode(
            "1-goal.alpha",
            NodeType.GOAL,
            'Claim with "quotes" and [brackets]\nand a very long statement that exceeds truncation limits cleanly.',
        )
    )
    tricky_diagram = export_mermaid_gsn(tricky, max_label_length=32)
    assert 'n_1_goal_alpha["1-goal.alpha:' in tricky_diagram
    assert '""' not in tricky_diagram
    assert "..." in tricky_diagram

    with pytest.raises(ValueError, match="Unsupported Mermaid direction"):
        export_mermaid_gsn(case, direction="DIAGONAL")


def test_cli_bench_mermaid_risk_matrix_and_orphan_claims(capsys: object) -> None:
    # 1. --bench exits 0, returns JSON receipt, and stays fast (<= 200ms)
    rc_bench = main(["--bench"])
    assert rc_bench == 0
    receipt = json.loads(capsys.readouterr().out)  # type: ignore[attr-defined]
    assert receipt["benchmark"] == "safety-case-builder"
    assert receipt["scale"]["hazard_count"] == 120
    assert receipt["scale"]["node_count"] == 363
    assert receipt["timings_ms"]["total_ms"] <= 200.0
    assert receipt["results"]["orphan_claim_count"] > 0
    assert receipt["results"]["mermaid_lines"] > 300

    # 2. --mermaid prints Mermaid flowchart
    rc_mermaid = main(["--demo", "--mermaid"])
    assert rc_mermaid == 0
    mermaid_out = capsys.readouterr().out  # type: ignore[attr-defined]
    assert mermaid_out.startswith("flowchart TD\n")

    # 3. --risk-matrix prints ISO 14971 report and enforces --strict on expired evidence
    rc_rm = main(["--demo", "--risk-matrix", "--reference-date", "2027-04-01", "--strict"])
    assert rc_rm == 1
    rm_out = json.loads(capsys.readouterr().out)  # type: ignore[attr-defined]
    assert rm_out["overall_acceptable"] is False
    assert rm_out["unacceptable_hazard_ids"] == ["H1"]

    # 4. --orphan-claims prints orphan claim report
    rc_oc = main(["--demo", "--orphan-claims", "--strict"])
    assert rc_oc == 0
    oc_out = json.loads(capsys.readouterr().out)  # type: ignore[attr-defined]
    assert oc_out["orphan_claim_count"] == 0
