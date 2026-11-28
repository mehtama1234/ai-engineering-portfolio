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


def test_declarative_combinators_all_any_not_and_adversarial_validation() -> None:
    from policy_as_tests import (
        DeclarativePolicyEvaluator,
        evaluate_expression,
        load_declarative_rules,
        parse_expression,
    )

    rules = load_declarative_rules(
        [
            {
                "rule_id": "COMB-001",
                "title": "Zero criticals AND (fairness <= 0.05 OR vp override) AND NOT prohibited license",
                "control_ref": "NIST-AI-RMF-GOV-1",
                "severity": "blocker",
                "remediation": "Satisfy fairness or obtain VP override and remove prohibited license.",
                "expression": {
                    "all": [
                        {"field": "security.critical", "operator": "eq", "expected": 0},
                        {
                            "any": [
                                {"field": "fairness.disparity", "operator": "lte", "expected": 0.05},
                                {"field": "approvals.vp_override", "operator": "eq", "expected": True},
                            ]
                        },
                        {
                            "not": {
                                "field": "data.license",
                                "operator": "in",
                                "expected": ["prohibited", "unknown"],
                            }
                        },
                    ]
                },
            }
        ]
    )

    evaluator = DeclarativePolicyEvaluator("comb-suite", "1.0.0", rules)

    passing_payload = {
        "security": {"critical": 0},
        "fairness": {"disparity": 0.09},
        "approvals": {"vp_override": True},
        "data": {"license": "apache-2.0"},
    }
    report_pass = evaluator.evaluate(passing_payload, evaluated_at="2026-11-28T00:00:00Z")
    assert report_pass.passed is True
    assert report_pass.summary["passed"] == 1

    failing_payload = {
        "security": {"critical": 0},
        "fairness": {"disparity": 0.02},
        "approvals": {"vp_override": False},
        "data": {"license": "prohibited"},
    }
    report_fail = evaluator.evaluate(failing_payload, evaluated_at="2026-11-28T00:00:00Z")
    assert report_fail.passed is False
    assert report_fail.summary["blocking_failures"] == 1

    # Full recursive trace check
    trace = evaluate_expression(failing_payload, rules[0].expression)
    assert trace.kind == "all"
    assert trace.passed is False
    assert trace.children[2].kind == "not"
    assert trace.children[2].passed is False
    assert len(trace.flatten_conditions()) == 4

    # Adversarial cases: empty combinator, mixed keys, excessive nesting depth
    with pytest.raises(ValueError, match="non-empty list"):
        parse_expression({"all": []})
    with pytest.raises(ValueError, match="cannot mix"):
        parse_expression({"all": [{"field": "a", "operator": "eq", "expected": 1}], "field": "x"})
    with pytest.raises(ValueError, match="only one combinator"):
        parse_expression({"all": [{"field": "a", "operator": "eq", "expected": 1}], "any": []})

    deep: dict[str, object] = {"field": "x", "operator": "eq", "expected": 1}
    for _ in range(10):
        deep = {"not": deep}
    with pytest.raises(ValueError, match="maximum nesting depth"):
        parse_expression(deep, max_depth=5)


def test_waiver_expiry_tracking_windows_and_duplicate_rejection() -> None:
    from policy_as_tests import WaiverExpiryTracker

    waivers = (
        Waiver(
            waiver_id="WVR-EXPIRED",
            rule_id="GOV-001",
            approver="sec@example.org",
            reason="Expired exception",
            expires_at="2026-11-20T00:00:00Z",
            scope_release_id="rel-1",
        ),
        Waiver(
            waiver_id="WVR-SOON",
            rule_id="GOV-002",
            approver="risk@example.org",
            reason="Expiring in 5 days",
            expires_at="2026-12-03T00:00:00Z",
            scope_release_id="rel-1",
        ),
        Waiver(
            waiver_id="WVR-HEALTHY",
            rule_id="GOV-003",
            approver="vp@example.org",
            reason="Valid for 90 days",
            expires_at="2027-02-26T00:00:00Z",
            scope_release_id=None,
        ),
        Waiver(
            waiver_id="WVR-OTHER",
            rule_id="GOV-004",
            approver="legal@example.org",
            reason="Scoped to another release",
            expires_at="2027-01-01T00:00:00Z",
            scope_release_id="rel-other",
        ),
    )

    tracker = WaiverExpiryTracker(waivers, warning_window_days=14.0)
    audit = tracker.audit("2026-11-28T00:00:00Z", release_id="rel-1")

    assert audit.total == 4
    assert audit.expired_count == 1
    assert audit.expiring_soon_count == 1
    assert audit.active_count == 1
    assert audit.scope_mismatch_count == 1
    assert audit.has_expired is True
    assert audit.has_expiring_soon is True
    # Sorted by urgency: expired first, then expiring_soon
    assert audit.entries[0].waiver_id == "WVR-EXPIRED"
    assert audit.entries[1].waiver_id == "WVR-SOON"
    assert audit.entries[1].days_remaining == 5.0

    expiring_7d = tracker.expiring_within("2026-11-28T00:00:00Z", days=7.0, release_id="rel-1")
    assert [e.waiver_id for e in expiring_7d] == ["WVR-SOON"]
    assert len(tracker.active_waivers("2026-11-28T00:00:00Z", release_id="rel-1")) == 2
    assert [w.waiver_id for w in tracker.expired_waivers("2026-11-28T00:00:00Z", release_id="rel-1")] == [
        "WVR-EXPIRED"
    ]

    with pytest.raises(ValueError, match="Duplicate waiver_id"):
        WaiverExpiryTracker((waivers[0], waivers[0]))
    with pytest.raises(ValueError, match="non-negative"):
        WaiverExpiryTracker(waivers, warning_window_days=-1.0)


def test_github_actions_sarif_210_exporter_and_cli_sarif(
    capsys: pytest.CaptureFixture[str],
) -> None:
    from policy_as_tests import SARIF_SCHEMA_URI, SARIF_VERSION, export_sarif

    suite = build_demo_suite()
    waiver = Waiver(
        waiver_id="WVR-SARIF-1",
        rule_id="GOV-003",
        approver="vp-risk@example.org",
        reason="Temporary waiver",
        expires_at="2026-12-31T23:59:59Z",
        scope_release_id="rel-sarif",
    )
    report = PolicyEngine(suite).evaluate(
        build_demo_payload(failing=True),
        release_id="rel-sarif",
        waivers=(waiver,),
        evaluated_at="2026-11-28T00:00:00Z",
    )

    sarif = export_sarif(report, artifact_uri="artifacts/evidence.json", include_waived=True)
    assert sarif["$schema"] == SARIF_SCHEMA_URI
    assert sarif["version"] == SARIF_VERSION
    assert len(sarif["runs"]) == 1

    run = sarif["runs"][0]
    assert run["tool"]["driver"]["name"] == "policy-as-tests"
    assert len(run["tool"]["driver"]["rules"]) == 5
    # Verify GitHub Security tab metadata
    gov1_rule = next(r for r in run["tool"]["driver"]["rules"] if r["id"] == "GOV-001")
    assert gov1_rule["properties"]["security-severity"] == "9.5"

    results_by_id = {res["ruleId"]: res for res in run["results"]}
    assert results_by_id["GOV-001"]["level"] == "error"
    assert results_by_id["GOV-001"]["locations"][0]["physicalLocation"]["artifactLocation"]["uri"] == "artifacts/evidence.json"
    assert "primaryLocationLineHash" in results_by_id["GOV-001"]["partialFingerprints"]
    assert results_by_id["GOV-003"]["suppressions"][0]["status"] == "accepted"
    assert results_by_id["GOV-005"]["level"] == "warning"

    # CLI --demo --failing --sarif
    rc = main(["--demo", "--failing", "--sarif"])
    out = capsys.readouterr().out
    assert rc == 1
    cli_sarif = json.loads(out)
    assert cli_sarif["version"] == "2.1.0"
    assert len(cli_sarif["runs"][0]["results"]) == 5


def test_cli_bench_flag_prints_deterministic_json_receipts(
    capsys: pytest.CaptureFixture[str],
) -> None:
    rc = main(["--bench"])
    captured = capsys.readouterr()
    assert rc == 0

    data = json.loads(captured.out)
    assert data["benchmark"] == "policy-as-tests"
    assert data["metrics"]["total_rule_evaluations"] == 1000
    assert data["metrics"]["total_ms"] < 200.0
    assert data["receipts"]["sarif_version"] == "2.1.0"
    assert data["receipts"]["sarif_rules_count"] == 50
    assert data["receipts"]["waiver_audit"]["total"] == 25
