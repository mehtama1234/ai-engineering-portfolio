"""Unit and CLI tests for trajectory_scorer."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from trajectory_scorer import (
    CostModel,
    EndStateSpec,
    ScoringConfig,
    StepStatus,
    Trajectory,
    TrajectoryStep,
    analyze_recovery,
    analyze_waste,
    cluster_failure_modes,
    detect_oscillations,
    evaluate_end_state,
    generate_synthetic_corpus,
    hash_tool_call,
    score_batch,
    score_cost_weighted_efficiency,
    score_trajectory,
)
from trajectory_scorer.cli import main


def test_clean_trajectory_scores_perfect() -> None:
    spec = EndStateSpec(
        expected_state={"compiled": True, "tests_passed": True},
        required_keys=("compiled", "tests_passed"),
    )
    traj = Trajectory(
        trajectory_id="clean-1",
        initial_state={"compiled": False, "tests_passed": False},
        optimal_steps=2,
        steps=[
            TrajectoryStep(0, "build", "app", StepStatus.OK, state_diff={"compiled": True}, tokens_used=100, latency_ms=50.0),
            TrajectoryStep(1, "test", "app", StepStatus.OK, state_diff={"tests_passed": True}, tokens_used=120, latency_ms=80.0),
        ],
    )

    result = score_trajectory(traj, spec)
    assert result.end_state.passed is True
    assert result.end_state.score == 1.0
    assert result.waste.wasted_steps == 0
    assert result.waste.efficiency_score == 1.0
    assert result.recovery.recovery_score == 1.0
    assert result.overall_score == 1.0
    assert result.grade == "A"
    assert result.total_tokens == 220


def test_waste_detects_noop_redundant_reverted_and_loops() -> None:
    traj = Trajectory(
        trajectory_id="wasteful-1",
        initial_state={"flag": "a"},
        steps=[
            TrajectoryStep(0, "read", "cfg.yaml", StepStatus.OK),
            TrajectoryStep(1, "read", "cfg.yaml", StepStatus.OK),  # redundant
            TrajectoryStep(2, "wait", "", StepStatus.NOOP),  # noop
            TrajectoryStep(3, "edit", "cfg.yaml", StepStatus.OK, state_diff={"flag": "b"}),
            TrajectoryStep(4, "edit", "cfg.yaml", StepStatus.OK, state_diff={"flag": "a"}),  # reverts step 3
            TrajectoryStep(5, "check", "x", StepStatus.OK),
            TrajectoryStep(6, "lint", "y", StepStatus.OK),
            TrajectoryStep(7, "check", "x", StepStatus.OK),  # loop cycle [7, 8]
            TrajectoryStep(8, "lint", "y", StepStatus.OK),
        ],
    )

    report = analyze_waste(traj)
    assert 1 in report.redundant_step_indices
    assert 2 in report.noop_step_indices
    assert 3 in report.reverted_step_indices
    assert [7, 8] in report.loop_cycles
    assert report.wasted_steps >= 5
    assert report.efficiency_score < 0.5


def test_recovery_distinguishes_fast_strategy_change_vs_blind_cascade() -> None:
    fast_recovery = Trajectory(
        trajectory_id="fast-rec",
        steps=[
            TrajectoryStep(0, "apply_patch", "a.py", StepStatus.ERROR, error_code="CONFLICT"),
            TrajectoryStep(1, "rewrite_file", "a.py", StepStatus.OK, state_diff={"patched": True}),
        ],
    )
    fast_report = analyze_recovery(fast_recovery)
    assert fast_report.total_failures == 1
    assert fast_report.recovered_failures == 1
    assert fast_report.recovery_rate == 1.0
    assert fast_report.recovery_score == 1.0
    assert fast_report.events[0]["strategy_changed"] is True

    blind_cascade = Trajectory(
        trajectory_id="blind-rec",
        steps=[
            TrajectoryStep(0, "run_sql", "db", StepStatus.ERROR, error_code="SYNTAX_ERR"),
            TrajectoryStep(1, "run_sql", "db", StepStatus.ERROR, error_code="SYNTAX_ERR"),
            TrajectoryStep(2, "run_sql", "db", StepStatus.ERROR, error_code="SYNTAX_ERR"),
        ],
    )
    blind_report = analyze_recovery(blind_cascade)
    assert blind_report.total_failures == 3
    assert blind_report.unrecovered_failures == 3
    assert blind_report.cascading_failures == 2
    assert blind_report.recovery_score == 0.0


def test_end_state_forbidden_violation_and_strict_mode() -> None:
    spec = EndStateSpec(
        expected_state={"deployed": True, "healthy": True},
        forbidden_state={"leaked_key": True},
    )
    partial_report = evaluate_end_state(
        {"deployed": True, "healthy": False, "leaked_key": True},
        spec,
        partial_credit=True,
    )
    assert partial_report.passed is False
    assert partial_report.forbidden_violations == ["leaked_key"]
    assert partial_report.score == 0.25  # 0.5 partial credit * 0.5 forbidden penalty

    strict_report = evaluate_end_state(
        {"deployed": True, "healthy": False},
        spec,
        partial_credit=False,
    )
    assert strict_report.passed is False
    assert strict_report.score == 0.0


def test_validation_and_empty_edge_cases() -> None:
    with pytest.raises(ValueError):
        TrajectoryStep(step_index=-1, action="read")
    with pytest.raises(ValueError):
        ScoringConfig(end_state_weight=0.0, efficiency_weight=0.0, recovery_weight=0.0)
    with pytest.raises(ValueError):
        Trajectory(trajectory_id="", steps=[])

    empty_batch = score_batch([])
    assert empty_batch.count == 0
    assert empty_batch.pass_rate == 0.0


def test_cli_demo_and_file_input(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = main(["--demo"])
    assert exit_code == 0
    demo_out = json.loads(capsys.readouterr().out)
    assert demo_out["count"] == 3
    assert len(demo_out["scores"]) == 3

    payload_file = tmp_path / "run.json"
    payload = {
        "trajectory": {
            "trajectory_id": "file-run-1",
            "initial_state": {"done": False},
            "steps": [
                {"step_index": 0, "action": "finish", "target": "job", "status": "ok", "state_diff": {"done": True}}
            ],
        },
        "spec": {"expected_state": {"done": True}},
    }
    payload_file.write_text(json.dumps(payload), encoding="utf-8")

    exit_code = main(["--input", str(payload_file)])
    assert exit_code == 0
    file_out = json.loads(capsys.readouterr().out)
    assert file_out["trajectory_id"] == "file-run-1"
    assert file_out["end_state"]["passed"] is True
    assert file_out["overall_score"] == 1.0


def test_oscillation_detector_tool_arg_hashing_stutter_oscillation_and_revisit() -> None:
    # Canonical hashing is invariant to dict key order and sensitive to arg values.
    step = TrajectoryStep(0, "Query_DB", "users", StepStatus.OK)
    h1 = hash_tool_call(step, {"limit": 10, "filter": {"role": "admin", "active": True}})
    h2 = hash_tool_call(step, {"filter": {"active": True, "role": "admin"}, "limit": 10})
    h3 = hash_tool_call(step, {"limit": 20, "filter": {"role": "admin", "active": True}})
    assert h1 == h2
    assert h1 != h3

    # Combined stutter (steps 0..2), period-2 oscillation (steps 3..8), and non-adjacent revisit (steps 9, 11, 13)
    steps = [
        TrajectoryStep(0, "search", "idx", StepStatus.OK),
        TrajectoryStep(1, "search", "idx", StepStatus.OK),
        TrajectoryStep(2, "search", "idx", StepStatus.OK),
        TrajectoryStep(3, "read", "a.py", StepStatus.OK),
        TrajectoryStep(4, "test", "a.py", StepStatus.ERROR, error_code="FAIL"),
        TrajectoryStep(5, "read", "a.py", StepStatus.OK),
        TrajectoryStep(6, "test", "a.py", StepStatus.ERROR, error_code="FAIL"),
        TrajectoryStep(7, "read", "a.py", StepStatus.OK),
        TrajectoryStep(8, "test", "a.py", StepStatus.ERROR, error_code="FAIL"),
        TrajectoryStep(9, "inspect", "cfg", StepStatus.OK),
        TrajectoryStep(10, "edit", "x.py", StepStatus.OK),
        TrajectoryStep(11, "inspect", "cfg", StepStatus.OK),
        TrajectoryStep(12, "edit", "y.py", StepStatus.OK),
        TrajectoryStep(13, "inspect", "cfg", StepStatus.OK),
    ]
    tool_args = {
        0: {"q": "auth", "page": 1},
        1: {"page": 1, "q": "auth"},
        2: {"q": "auth", "page": 1},
        9: {"path": "cfg.toml"},
        11: {"path": "cfg.toml"},
        13: {"path": "cfg.toml"},
    }
    report = detect_oscillations(Trajectory("osc-1", steps=steps), tool_args=tool_args)
    kinds = {s.kind for s in report.spans}
    assert kinds == {"stutter", "oscillation", "revisit"}
    assert report.max_period_detected == 2
    assert report.oscillation_ratio > 0.8

    # Edge cases: empty trajectory & invalid thresholds
    empty_report = detect_oscillations(Trajectory("empty", steps=[]))
    assert empty_report.total_steps == 0
    assert empty_report.spans == []
    with pytest.raises(ValueError):
        detect_oscillations(Trajectory("bad", steps=[]), max_period=0)
    with pytest.raises(ValueError):
        detect_oscillations(Trajectory("bad", steps=[]), min_repeats=1)


def test_cost_weighted_efficiency_penalizes_expensive_waste_and_budget_overrun() -> None:
    cheap_waste = Trajectory(
        trajectory_id="cheap-waste",
        optimal_steps=2,
        steps=[
            TrajectoryStep(0, "edit", "a.py", StepStatus.OK, state_diff={"done": True}, tokens_used=2000, latency_ms=200.0),
            TrajectoryStep(1, "wait", "", StepStatus.NOOP, tokens_used=50, latency_ms=10.0),
        ],
    )
    expensive_waste = Trajectory(
        trajectory_id="expensive-waste",
        optimal_steps=2,
        steps=[
            TrajectoryStep(0, "edit", "a.py", StepStatus.OK, state_diff={"done": True}, tokens_used=50, latency_ms=10.0),
            TrajectoryStep(1, "wait", "", StepStatus.NOOP, tokens_used=2000, latency_ms=200.0),
        ],
    )

    model = CostModel(cost_per_1k_tokens=0.01, cost_per_second_latency=0.001)
    cheap_rep = score_cost_weighted_efficiency(cheap_waste, cost_model=model)
    exp_rep = score_cost_weighted_efficiency(expensive_waste, cost_model=model)

    assert cheap_rep.total_cost_usd == exp_rep.total_cost_usd
    assert exp_rep.cost_waste_ratio > 0.9
    assert cheap_rep.cost_waste_ratio < 0.05
    assert cheap_rep.cost_weighted_efficiency > exp_rep.cost_weighted_efficiency + 0.5

    # Tight budget overrun lowers cost-weighted efficiency
    tight_model = CostModel(cost_per_1k_tokens=0.01, budget_usd=0.005)
    overrun_rep = score_cost_weighted_efficiency(cheap_waste, cost_model=tight_model)
    assert overrun_rep.budget_utilization is not None and overrun_rep.budget_utilization > 1.0
    assert overrun_rep.cost_weighted_efficiency < cheap_rep.cost_weighted_efficiency

    with pytest.raises(ValueError):
        CostModel(budget_usd=0.0)
    with pytest.raises(ValueError):
        CostModel(token_weight=0.0, latency_weight=0.0, step_weight=0.0)


def test_failure_mode_clustering_across_1000_plus_trajectories() -> None:
    corpus = generate_synthetic_corpus(num_trajectories=1100, seed=7)
    report = cluster_failure_modes(corpus)

    assert report.total_trajectories == 1100
    assert report.failing_trajectories > 0
    assert report.cluster_count >= 5
    assert sum(c.count for c in report.clusters) == report.failing_trajectories

    categories = {c.category for c in report.clusters}
    assert {
        "forbidden_violation",
        "cascading_error",
        "oscillation_loop",
        "timeout_stall",
        "incomplete_end_state",
    }.issubset(categories)

    # Clusters are sorted by descending count
    counts = [c.count for c in report.clusters]
    assert counts == sorted(counts, reverse=True)

    # Empty corpus & validation edge cases
    empty = cluster_failure_modes([])
    assert empty.total_trajectories == 0
    assert empty.clusters == []
    with pytest.raises(ValueError):
        cluster_failure_modes(corpus[:5], precomputed_scores=[])


def test_cli_bench_flag_prints_deterministic_json_receipts(capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = main(["--bench"])
    assert exit_code == 0
    out1 = json.loads(capsys.readouterr().out)

    assert out1["benchmark"] == "trajectory-scorer"
    assert out1["num_trajectories"] >= 1000
    assert out1["elapsed_ms"] > 0
    assert out1["oscillation_detected_count"] > 0
    assert out1["failure_clusters"]["cluster_count"] >= 5

    # Re-running with same seed produces identical deterministic counts & cluster receipts
    exit_code2 = main(["--bench", "--bench-count", "1050", "--bench-seed", "42"])
    assert exit_code2 == 0
    out2 = json.loads(capsys.readouterr().out)
    assert out2["failure_clusters"] == out1["failure_clusters"]
    assert out2["mean_cost_weighted_efficiency"] == out1["mean_cost_weighted_efficiency"]
    assert out2["oscillation_detected_count"] == out1["oscillation_detected_count"]
