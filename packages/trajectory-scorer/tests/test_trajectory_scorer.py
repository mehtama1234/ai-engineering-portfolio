"""Unit and CLI tests for trajectory_scorer."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from trajectory_scorer import (
    EndStateSpec,
    ScoringConfig,
    StepStatus,
    Trajectory,
    TrajectoryStep,
    analyze_recovery,
    analyze_waste,
    evaluate_end_state,
    score_batch,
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
