"""Tests for policy_as_tests governance rule engine and CLI."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from policy_as_tests import (
    Condition,
    Operator,
    PolicyEngine,
    PolicyRule,
    PolicySuite,
    Severity,
    Waiver,
    build_demo_payload,
    build_demo_suite,
    evaluate_condition,
    load_suite_from_dict,
    resolve_field,
)
from policy_as_tests.cli import main


def test_demo_suite_passes_compliant_payload() -> None:
    suite = build_demo_suite()
    engine = PolicyEngine(suite)
    report = engine.evaluate(
        build_demo_payload(failing=False),
        release_id="rel-2026.11.28",
        evaluated_at="2026-11-28T08:00:00Z",
    )

    assert report.passed is True
    assert report.exit_code == 0
    assert report.summary["total"] == 5
    assert report.summary["passed"] == 5
    assert report.summary["failed"] == 0
    assert report.summary["blocking_failures"] == 0
    parsed = json.loads(report.to_json())
    assert parsed["suite_id"] == "ai-release-governance-v1"
    assert parsed["passed"] is True


def test_failing_payload_blocks_release_and_waiver_handling() -> None:
    suite = build_demo_suite()
    engine = PolicyEngine(suite)
    failing_payload = build_demo_payload(failing=True)

    # Active waiver for GOV-003, expired waiver for GOV-001, wrong-scope waiver for GOV-004.
    waivers = (
        Waiver(
            waiver_id="WVR-ACTIVE",
            rule_id="GOV-003",
            approver="vp-risk@example.org",
            reason="Shadow calibration period",
            expires_at="2026-12-31T23:59:59Z",
            scope_release_id="rel-2026.11.28",
        ),
        Waiver(
            waiver_id="WVR-EXPIRED",
            rule_id="GOV-001",
            approver="sec-lead@example.org",
            reason="Old exception",
            expires_at="2026-01-15",
            scope_release_id="rel-2026.11.28",
        ),
        Waiver(
            waiver_id="WVR-OTHER-RELEASE",
            rule_id="GOV-004",
            approver="legal@example.org",
            reason="Only for previous release",
            expires_at="2026-12-31",
            scope_release_id="rel-2026.10.01",
        ),
    )

    report = engine.evaluate(
        failing_payload,
        release_id="rel-2026.11.28",
        waivers=waivers,
        evaluated_at="2026-11-28T08:00:00Z",
    )

    assert report.passed is False
    assert report.exit_code == 1
    assert report.summary["waived"] == 1
    assert report.summary["failed"] == 4
    # GOV-001 (blocker), GOV-002 (high), GOV-004 (blocker) block; GOV-005 (medium) is non-blocking.
    assert report.summary["blocking_failures"] == 3
    assert report.active_waivers == ("WVR-ACTIVE",)
    assert report.expired_waivers == ("WVR-EXPIRED",)

    by_id = {r.rule_id: r for r in report.results}
    assert by_id["GOV-003"].status == "waived"
    assert by_id["GOV-003"].blocking is False
    assert by_id["GOV-005"].status == "fail"
    assert by_id["GOV-005"].blocking is False
    assert by_id["GOV-001"].blocking is True


def test_operators_nested_list_indexing_and_edge_cases() -> None:
    payload = {
        "approvals": [{"role": "security"}, {"role": "privacy"}],
        "metrics": {"latency_ms": 42.5, "enabled": True},
        "tags": ["pii-checked", "eu-ready"],
        "notes": None,
    }

    assert resolve_field(payload, "approvals.1.role") == (True, "privacy")
    assert resolve_field(payload, "approvals.5.role") == (False, None)
    assert resolve_field(payload, "approvals.bad_index.role") == (False, None)

    # Bool must not satisfy numeric comparisons or integer equality.
    bool_as_num = evaluate_condition(
        payload, Condition(field="metrics.enabled", operator=Operator.GTE.value, expected=1)
    )
    assert bool_as_num.passed is False

    bool_eq_int = evaluate_condition(
        payload, Condition(field="metrics.enabled", operator=Operator.EQ.value, expected=1)
    )
    assert bool_eq_int.passed is False

    # Exists with expected=False passes when value is None or missing.
    none_not_exists = evaluate_condition(
        payload, Condition(field="notes", operator=Operator.EXISTS.value, expected=False)
    )
    assert none_not_exists.passed is True

    contains_tag = evaluate_condition(
        payload, Condition(field="tags", operator=Operator.CONTAINS.value, expected="eu-ready")
    )
    assert contains_tag.passed is True


def test_match_mode_any_and_disabled_rules() -> None:
    suite = load_suite_from_dict(
        {
            "suite_id": "custom-suite",
            "version": "0.2.0",
            "rules": [
                {
                    "rule_id": "ANY-001",
                    "title": "Either manual signoff or automated attestation",
                    "severity": Severity.HIGH.value,
                    "match_mode": "any",
                    "conditions": [
                        {"field": "manual_signoff", "operator": "eq", "expected": True},
                        {"field": "auto_attestation", "operator": "eq", "expected": True},
                    ],
                },
                {
                    "rule_id": "SKIP-001",
                    "title": "Disabled rule",
                    "severity": Severity.BLOCKER.value,
                    "enabled": False,
                    "conditions": [
                        {"field": "never_present", "operator": "exists", "expected": True}
                    ],
                },
            ],
        }
    )

    report = PolicyEngine(suite).evaluate(
        {"manual_signoff": False, "auto_attestation": True},
        evaluated_at="2026-11-28T00:00:00Z",
    )
    assert report.passed is True
    assert report.summary["passed"] == 1
    assert report.summary["skipped"] == 1


def test_validation_errors_rejected() -> None:
    with pytest.raises(ValueError, match="Unsupported operator"):
        Condition(field="a.b", operator="invalid_op", expected=1)

    with pytest.raises(ValueError, match="Invalid regex"):
        Condition(field="a.b", operator="matches", expected="[unclosed")

    with pytest.raises(ValueError, match="Duplicate rule_id"):
        rule = PolicyRule(
            rule_id="DUP-1",
            title="Duplicate",
            control_ref="CTRL-1",
            severity="high",
            conditions=(Condition(field="x", operator="eq", expected=1),),
        )
        PolicySuite(suite_id="bad", version="1.0", rules=(rule, rule))


def test_cli_demo_and_evaluate_subcommand(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rc_pass = main(["--demo", "--release-id", "rel-ci-1"])
    captured = capsys.readouterr()
    assert rc_pass == 0
    demo_json = json.loads(captured.out)
    assert demo_json["passed"] is True
    assert demo_json["release_id"] == "rel-ci-1"

    rc_fail = main(["--demo", "--failing"])
    captured_fail = capsys.readouterr()
    assert rc_fail == 1
    fail_json = json.loads(captured_fail.out)
    assert fail_json["passed"] is False
    assert fail_json["summary"]["blocking_failures"] > 0

    policy_file = tmp_path / "policy.json"
    input_file = tmp_path / "evidence.json"
    policy_file.write_text(
        json.dumps(
            {
                "suite_id": "file-gate",
                "version": "1.0.0",
                "rules": [
                    {
                        "rule_id": "R-1",
                        "title": "Coverage threshold",
                        "control_ref": "ENG-1",
                        "severity": "blocker",
                        "conditions": [
                            {"field": "tests.coverage", "operator": "gte", "expected": 80}
                        ],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    input_file.write_text(json.dumps({"tests": {"coverage": 92.5}}), encoding="utf-8")

    rc_eval = main(
        [
            "evaluate",
            "--policy",
            str(policy_file),
            "--input",
            str(input_file),
            "--release-id",
            "rel-file-9",
            "--evaluated-at",
            "2026-11-28T00:00:00Z",
        ]
    )
    captured_eval = capsys.readouterr()
    assert rc_eval == 0
    eval_json = json.loads(captured_eval.out)
    assert eval_json["passed"] is True
    assert eval_json["suite_id"] == "file-gate"
