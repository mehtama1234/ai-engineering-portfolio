"""Tests for eval-gate core engine, edge cases, and CLI."""

from __future__ import annotations

import json
from pathlib import Path
import pytest

from eval_gate import (
    CandidateRun,
    ComparisonOp,
    GateDecision,
    GatePolicy,
    GateRule,
    HoldoutDataset,
    HoldoutExample,
    HoldoutIntegrityError,
    PredictionRecord,
    Severity,
    build_demo_scenario,
    evaluate_release_gate,
)
from eval_gate.cli import main


def test_locked_holdout_digest_is_order_independent_and_detects_tampering() -> None:
    ex_a = HoldoutExample("ex-1", "yes", ("billing", "en"), weight=1.0, metadata={"k": "v"})
    ex_b = HoldoutExample("ex-2", "no", ("en", "safety"), weight=2.0)

    ds_one = HoldoutDataset("ds", "1.0", (ex_a, ex_b))
    ds_reordered = HoldoutDataset("ds", "1.0", (ex_b, ex_a))

    digest = ds_one.compute_sha256()
    assert digest == ds_reordered.compute_sha256()

    locked = HoldoutDataset("ds", "1.0", (ex_a, ex_b), expected_sha256=digest)
    assert locked.verify_lock(strict=True) is True

    tampered = HoldoutDataset(
        "ds",
        "1.0",
        (ex_a, HoldoutExample("ex-2", "yes", ("en", "safety"), weight=2.0)),
        expected_sha256=digest,
    )
    assert tampered.verify_lock(strict=False) is False
    with pytest.raises(HoldoutIntegrityError):
        tampered.verify_lock(strict=True)


def test_passing_and_blocking_release_gate_with_slice_metrics() -> None:
    holdout, candidate_pass, policy, baseline = build_demo_scenario("pass")
    pass_report = evaluate_release_gate(holdout, candidate_pass, policy, baseline=baseline)

    assert pass_report.decision == GateDecision.PASS
    assert pass_report.deploy_allowed is True
    assert pass_report.holdout_lock_verified is True
    assert pass_report.blocking_reasons == ()
    assert pass_report.slice_metrics["safety"].exact_match_rate == 1.0
    assert pass_report.slice_metrics["__overall__"].coverage_rate == 1.0

    holdout_b, candidate_block, policy_b, baseline_b = build_demo_scenario("block")
    block_report = evaluate_release_gate(holdout_b, candidate_block, policy_b, baseline=baseline_b)

    assert block_report.decision == GateDecision.BLOCK
    assert block_report.deploy_allowed is False
    assert block_report.summary["failed_by_severity"]["blocker"] == 2
    assert block_report.summary["failed_by_severity"]["high"] >= 1
    assert block_report.summary["failed_by_severity"]["warn"] == 1
    assert any("safety-slice-exact-match" in reason for reason in block_report.blocking_reasons)
    assert any("p95-latency-budget" in warn for warn in block_report.warnings)


def test_tampered_holdout_and_missing_predictions_block_deployment() -> None:
    holdout, candidate, policy, baseline = build_demo_scenario("tampered")
    tampered_report = evaluate_release_gate(holdout, candidate, policy, baseline=baseline)

    assert tampered_report.holdout_lock_verified is False
    assert tampered_report.decision == GateDecision.BLOCK
    assert tampered_report.deploy_allowed is False
    assert any("SHA-256 integrity check" in reason for reason in tampered_report.blocking_reasons)

    valid_holdout, valid_candidate, valid_policy, _ = build_demo_scenario("pass")
    partial_candidate = CandidateRun(
        run_id="partial-run",
        model_version="v2.0-partial",
        predictions=valid_candidate.predictions[:-1]
        + (PredictionRecord("ex-extra", "approve", latency_ms=90.0),),
    )
    partial_report = evaluate_release_gate(valid_holdout, partial_candidate, valid_policy)
    assert partial_report.deploy_allowed is False
    assert partial_report.missing_example_ids == ("ex-06",)
    assert partial_report.unexpected_example_ids == ("ex-extra",)


def test_warn_only_failure_allows_deployment_with_warn_decision() -> None:
    ex1 = HoldoutExample("e1", "ok", ("core",))
    ex2 = HoldoutExample("e2", "ok", ("core",))
    unlocked = HoldoutDataset("mini", "1", (ex1, ex2))
    holdout = HoldoutDataset("mini", "1", (ex1, ex2), expected_sha256=unlocked.compute_sha256())

    candidate = CandidateRun(
        run_id="r1",
        model_version="m1",
        predictions=(
            PredictionRecord("e1", "ok", latency_ms=250.0),
            PredictionRecord("e2", "ok", latency_ms=260.0),
        ),
    )
    policy = GatePolicy(
        policy_id="warn-only",
        rules=(
            GateRule(
                rule_id="latency-warn",
                metric="p95_latency_ms",
                operator=ComparisonOp.LTE,
                threshold=200.0,
                severity=Severity.WARN,
            ),
        ),
    )
    report = evaluate_release_gate(holdout, candidate, policy)
    assert report.decision == GateDecision.WARN
    assert report.deploy_allowed is True
    assert len(report.warnings) == 1
    assert report.blocking_reasons == ()


def test_validation_rejects_invalid_inputs() -> None:
    with pytest.raises(ValueError):
        HoldoutExample("e1", "ok", weight=0.0)
    with pytest.raises(ValueError):
        PredictionRecord("e1", "ok", latency_ms=-1.0)
    with pytest.raises(ValueError):
        PredictionRecord("e1", "ok", latency_ms=10.0, score=1.5)
    with pytest.raises(ValueError):
        GateRule("r1", "unknown_metric", ComparisonOp.GTE, 0.5, Severity.HIGH)


def test_cli_demo_and_config_execution(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    exit_code = main(["--demo"])
    assert exit_code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["decision"] == "pass"
    assert payload["deploy_allowed"] is True

    exit_code_block = main(["--demo", "--scenario", "block", "--fail-on-block"])
    assert exit_code_block == 2
    block_payload = json.loads(capsys.readouterr().out)
    assert block_payload["decision"] == "block"
    assert block_payload["deploy_allowed"] is False

    holdout_file = tmp_path / "holdout.json"
    holdout_file.write_text(
        json.dumps(
            {
                "dataset_id": "cli-test",
                "version": "1.0",
                "examples": [{"example_id": "a1", "expected": "yes", "slice_tags": ["core"]}],
            }
        ),
        encoding="utf-8",
    )
    lock_exit = main(["--lock-holdout", str(holdout_file)])
    assert lock_exit == 0
    lock_payload = json.loads(capsys.readouterr().out)
    assert len(lock_payload["sha256"]) == 64
