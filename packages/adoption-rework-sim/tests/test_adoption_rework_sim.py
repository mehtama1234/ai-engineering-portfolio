"""Tests for adoption_rework_sim."""

from __future__ import annotations

import json
import pytest

from adoption_rework_sim import (
    SimulationConfig,
    compute_break_even,
    run_comparison,
    simulate_queue,
    sweep_error_rates,
)
from adoption_rework_sim.cli import main


def test_break_even_threshold_accuracy() -> None:
    """Verify closed-form break-even AI error rate matches exact algebra."""
    cfg = SimulationConfig(
        human_exec_minutes=20.0,
        baseline_review_minutes=0.0,
        human_error_rate=0.0,
        human_rework_minutes=0.0,
        human_prompt_minutes=2.0,
        ai_review_minutes=6.0,
        ai_error_rate=0.25,
        error_detection_rate=1.0,
        ai_rework_minutes=20.0,
        re_review_minutes=4.0,
        escaped_defect_minutes=40.0,
    )
    # t_base = 20.0; fixed_ai = 8.0; penalty = 24.0 => break_even = (20 - 8) / 24 = 0.5
    analysis = compute_break_even(cfg)
    assert analysis.expected_human_minutes_baseline == 20.0
    assert analysis.expected_human_minutes_ai_task == 14.0
    assert analysis.break_even_ai_error_rate == 0.5
    assert analysis.creates_net_extra_work is False

    # Above 0.5 error rate, AI creates more human work than it saves
    high_err_cfg = SimulationConfig(**{**cfg.to_dict(), "ai_error_rate": 0.60})
    high_err_analysis = compute_break_even(high_err_cfg)
    assert high_err_analysis.expected_human_minutes_ai_task == 22.4
    assert high_err_analysis.creates_net_extra_work is True


def test_low_error_saves_work_high_error_causes_rework_trap_or_collapse() -> None:
    """Low AI error rate yields net savings; high AI error rate triggers rework trap or collapse."""
    low_cfg = SimulationConfig(
        arrival_rate_per_hour=10.0,
        horizon_hours=40.0,
        num_humans=4,
        ai_error_rate=0.08,
        seed=7,
    )
    low_res = run_comparison(low_cfg)
    assert low_res.verdict == "net_savings"
    assert low_res.net_human_hours_saved > 0
    assert low_res.ai_assisted.utilization < low_res.baseline.utilization

    high_cfg = SimulationConfig(
        arrival_rate_per_hour=10.0,
        horizon_hours=40.0,
        num_humans=4,
        ai_error_rate=0.65,
        seed=7,
    )
    high_res = run_comparison(high_cfg)
    assert high_res.verdict in {"rework_trap", "queue_collapse"}
    assert high_res.net_human_hours_saved < 0
    assert high_res.ai_assisted.mean_wait_minutes > low_res.ai_assisted.mean_wait_minutes


def test_deterministic_reproducibility() -> None:
    """Identical seeds produce byte-for-byte identical simulation outputs."""
    cfg = SimulationConfig(arrival_rate_per_hour=14.0, horizon_hours=24.0, seed=123)
    run_a = run_comparison(cfg).to_dict()
    run_b = run_comparison(cfg).to_dict()
    assert run_a == run_b


def test_induced_demand_can_saturate_queue_even_with_per_task_savings() -> None:
    """Increased task volume under AI can overload reviewers even if each task takes less time."""
    cfg = SimulationConfig(
        arrival_rate_per_hour=12.0,
        horizon_hours=40.0,
        num_humans=4,
        ai_error_rate=0.20,
        induced_demand_multiplier=1.8,
        seed=99,
    )
    res = run_comparison(cfg)
    assert res.break_even.net_minutes_saved_per_ai_task > 0
    assert res.break_even.creates_net_extra_work is True
    assert res.ai_assisted.tasks_arrived > res.baseline.tasks_arrived
    assert res.verdict in {"rework_trap", "queue_collapse"}


def test_sweep_monotonic_workload_degradation() -> None:
    """Increasing AI error rates steadily reduces net hours saved."""
    cfg = SimulationConfig(arrival_rate_per_hour=10.0, horizon_hours=30.0, num_humans=4, seed=11)
    points = sweep_error_rates(cfg, [0.05, 0.25, 0.50, 0.75])
    assert len(points) == 4
    saved = [p.net_human_hours_saved for p in points]
    assert saved[0] > saved[1] > saved[2] > saved[3]
    assert points[0].verdict == "net_savings"
    assert points[-1].verdict in {"rework_trap", "queue_collapse"}


def test_validation_errors() -> None:
    """Invalid parameters raise ValueError."""
    with pytest.raises(ValueError, match="num_humans"):
        simulate_queue(SimulationConfig(num_humans=0), use_ai=True)
    with pytest.raises(ValueError, match="ai_error_rate"):
        compute_break_even(SimulationConfig(ai_error_rate=1.2))
    with pytest.raises(ValueError, match="error_rates"):
        sweep_error_rates(SimulationConfig(), [])


def test_cli_demo_and_sweep_output_valid_json(capsys: pytest.CaptureFixture[str]) -> None:
    """CLI --demo and --sweep return exit code 0 and valid structured JSON."""
    rc_demo = main(["--demo"])
    assert rc_demo == 0
    demo_data = json.loads(capsys.readouterr().out)
    assert demo_data["mode"] == "demo"
    assert "comparison" in demo_data
    assert len(demo_data["error_rate_sweep"]) == 5

    rc_sweep = main(["--sweep", "0.1,0.4,0.7", "--horizon-hours", "20"])
    assert rc_sweep == 0
    sweep_data = json.loads(capsys.readouterr().out)
    assert sweep_data["mode"] == "sweep"
    assert len(sweep_data["error_rate_sweep"]) == 3

    rc_err = main(["--ai-error-rate", "1.5"])
    assert rc_err == 2
    err_data = json.loads(capsys.readouterr().err)
    assert "error" in err_data
