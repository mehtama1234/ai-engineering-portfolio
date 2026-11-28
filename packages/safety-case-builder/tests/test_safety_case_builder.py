"""Tests for safety_case_builder."""

from __future__ import annotations

import json
from pathlib import Path

from safety_case_builder import (
    EvidenceStatus,
    GSNLink,
    GSNNode,
    Hazard,
    HazardSeverity,
    LinkType,
    Mitigation,
    NodeType,
    SafetyCase,
    Severity,
    build_demo_safety_case,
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
