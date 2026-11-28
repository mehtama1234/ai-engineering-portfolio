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


def test_wilson_confidence_intervals_and_edge_cases() -> None:
    from eval_gate import (
        compute_slice_confidence_intervals,
        wilson_score_interval,
    )

    # Zero trials returns full [0, 1] uncertainty interval
    zero_ci = wilson_score_interval(0, 0)
    assert zero_ci.rate == 0.0
    assert zero_ci.lower == 0.0
    assert zero_ci.upper == 1.0
    assert zero_ci.sample_size == 0

    # Boundary proportion p = 1.0 with n = 10 has lower < 1.0 and upper == 1.0
    perfect_ci = wilson_score_interval(10, 10)
    assert perfect_ci.rate == 1.0
    assert 0.70 < perfect_ci.lower < 0.75
    assert perfect_ci.upper == 1.0

    # Larger sample size narrows interval width
    small_ci = wilson_score_interval(8, 10)
    large_ci = wilson_score_interval(800, 1000)
    assert large_ci.width < small_ci.width
    assert large_ci.lower < large_ci.rate < large_ci.upper

    # Adversarial / invalid inputs rejected
    with pytest.raises(ValueError):
        wilson_score_interval(-1, 10)
    with pytest.raises(ValueError):
        wilson_score_interval(11, 10)
    with pytest.raises(ValueError):
        wilson_score_interval(5, -2)
    with pytest.raises(ValueError):
        wilson_score_interval(5, 10, z=0.0)
    with pytest.raises(ValueError):
        wilson_score_interval(5, 10, confidence=1.0)

    # Slice-level CI computation
    holdout, candidate, policy, baseline = build_demo_scenario("block")
    report = evaluate_release_gate(holdout, candidate, policy, baseline=baseline)
    slice_cis = compute_slice_confidence_intervals(report.slice_metrics)
    assert set(slice_cis.keys()) == set(report.slice_metrics.keys())
    for name, ci in slice_cis.items():
        assert 0.0 <= ci.lower <= ci.rate <= ci.upper <= 1.0
        assert ci.sample_size == report.slice_metrics[name].sample_count

    with pytest.raises(ValueError):
        compute_slice_confidence_intervals(report.slice_metrics, metric="p95_latency_ms")


def test_multi_baseline_diffing_and_validation() -> None:
    from eval_gate import diff_against_baselines

    holdout, candidate_block, _, baseline_a = build_demo_scenario("block")
    baseline_b = CandidateRun(
        run_id="run-baseline-fast",
        model_version="triage-v1.5-fast",
        predictions=tuple(
            PredictionRecord(
                example_id=p.example_id,
                predicted=p.predicted,
                latency_ms=max(10.0, p.latency_ms - 30.0),
                cost_usd=p.cost_usd * 0.8,
                score=p.score,
                safety_flagged=p.safety_flagged,
            )
            for p in baseline_a.predictions
        ),
    )

    diff = diff_against_baselines(holdout, candidate_block, (baseline_a, baseline_b))
    assert diff.candidate_run_id == candidate_block.run_id
    assert len(diff.comparisons) == 2
    assert diff.comparisons[0].baseline_run_id == baseline_a.run_id
    assert diff.comparisons[1].baseline_run_id == baseline_b.run_id
    assert diff.comparisons[0].regressions_count > 0
    assert diff.comparisons[1].regressions_count >= diff.comparisons[0].regressions_count
    assert len(diff.worst_regressions) > 0

    # Lower-is-better latency regression is tracked properly
    overall_lat = diff.comparisons[1].slice_deltas["__overall__"]["p95_latency_ms"]
    assert overall_lat.delta > 0.0
    assert overall_lat.regressed is True
    assert overall_lat.improved is False

    # JSON serialization roundtrip
    parsed = json.loads(diff.to_json())
    assert parsed["baseline_count"] == 2

    # Validation edge cases
    with pytest.raises(ValueError):
        diff_against_baselines(holdout, candidate_block, ())
    with pytest.raises(ValueError):
        diff_against_baselines(holdout, candidate_block, (baseline_a, baseline_a))
    with pytest.raises(ValueError):
        diff_against_baselines(holdout, candidate_block, (baseline_a,), metrics=("bad_metric",))


def test_junit_xml_and_github_pr_markdown_exporters_handle_adversarial_chars() -> None:
    import xml.etree.ElementTree as ET
    from eval_gate import (
        diff_against_baselines,
        export_github_pr_summary,
        export_junit_xml,
    )

    # Adversarial characters in IDs and slice names must produce valid XML and Markdown tables
    ex1 = HoldoutExample("ex-1", "ok", ("slice|pipe<xml>&1",))
    ex2 = HoldoutExample("ex-2", "ok", ("slice|pipe<xml>&1",))
    unlocked = HoldoutDataset("ds<&>1", "1.0", (ex1, ex2))
    holdout = HoldoutDataset("ds<&>1", "1.0", (ex1, ex2), expected_sha256="0" * 64)

    candidate = CandidateRun(
        run_id="run|<cand>&1",
        model_version="v2<rc>",
        predictions=(PredictionRecord("ex-1", "bad", latency_ms=300.0, safety_flagged=True),),
    )
    baseline = CandidateRun(
        run_id="run|<base>&0",
        model_version="v1<prod>",
        predictions=(
            PredictionRecord("ex-1", "ok", latency_ms=100.0),
            PredictionRecord("ex-2", "ok", latency_ms=110.0),
        ),
    )
    policy = GatePolicy(
        policy_id="pol<&>|1",
        rules=(
            GateRule(
                rule_id="rule<1>|em",
                metric="exact_match_rate",
                operator=ComparisonOp.GTE,
                threshold=0.9,
                severity=Severity.BLOCKER,
                slice_name="slice|pipe<xml>&1",
            ),
        ),
    )
    report = evaluate_release_gate(holdout, candidate, policy, baseline=baseline)
    multi_diff = diff_against_baselines(holdout, candidate, (baseline,))

    xml_str = export_junit_xml(report)
    root = ET.fromstring(xml_str)
    assert root.tag == "testsuite"
    # holdout_lock_verification + prediction_completeness + 1 rule = 3 testcases, all failing
    assert int(root.attrib["tests"]) == 3
    assert int(root.attrib["failures"]) == 3
    failures = root.findall(".//failure")
    assert len(failures) == 3

    md_str = export_github_pr_summary(report, multi_baseline_diff=multi_diff)
    assert "## Eval Gate: `BLOCK` (Deploy: `BLOCKED`)" in md_str
    assert "### Blocking Reasons" in md_str
    assert "### Rule Evaluations" in md_str
    assert "### Slice Metrics" in md_str
    assert "Wilson 95% CI" in md_str
    assert "### Multi-Baseline Diff" in md_str
    assert "\\|" in md_str


def test_cli_bench_and_export_formats(capsys: pytest.CaptureFixture[str]) -> None:
    import xml.etree.ElementTree as ET

    bench_exit = main(["--bench", "--bench-examples", "200", "--bench-baselines", "3"])
    assert bench_exit == 0
    receipt = json.loads(capsys.readouterr().out)
    assert receipt["benchmark"] == "eval_gate_scale_stress"
    assert receipt["num_examples"] == 200
    assert receipt["num_baselines"] == 3
    assert receipt["holdout_lock_verified"] is True
    assert receipt["multi_baseline_comparisons"] == 3
    assert receipt["junit_xml_bytes"] > 0
    assert receipt["markdown_bytes"] > 0
    assert receipt["elapsed_ms"] >= 0.0

    junit_exit = main(["--demo", "--scenario", "block", "--format", "junit"])
    assert junit_exit == 0
    xml_out = capsys.readouterr().out
    root = ET.fromstring(xml_out)
    assert root.tag == "testsuite"
    assert int(root.attrib["failures"]) >= 3

    md_exit = main(["--demo", "--scenario", "pass", "--format", "markdown"])
    assert md_exit == 0
    md_out = capsys.readouterr().out
    assert "## Eval Gate: `PASS` (Deploy: `ALLOWED`)" in md_out
    assert "Wilson 95% CI" in md_out

