"""Tests for adoption_rework_sim."""

from __future__ import annotations

import json
import pytest

from adoption_rework_sim import (
    MultiStageConfig,
    SimulationConfig,
    StageConfig,
    analyze_fatigue_drift,
    compute_break_even,
    compute_mmc_analytical,
    default_multistage_config,
    detect_explosion_threshold,
    optimize_escalation_routing,
    run_comparison,
    simulate_multistage_mmc,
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


def test_mmc_erlang_c_exact_and_large_server_stability() -> None:
    """Erlang-C matches closed-form M/M/1, handles saturation, and stays overflow-safe for large c."""
    # M/M/1: lambda=3, mu=6 => rho=0.5, P_W=0.5, W_q = 0.5 / (6-3) * 60 = 10.0 min
    mm1 = compute_mmc_analytical(3.0, 6.0, 1)
    assert mm1.utilization == 0.5
    assert mm1.erlang_c_prob == 0.5
    assert mm1.expected_wait_minutes == 10.0
    assert mm1.queue_exploded is False

    # Saturated queue: rho >= 1.0 => queue_exploded True and None wait times (JSON-safe)
    sat = compute_mmc_analytical(12.0, 6.0, 2)
    assert sat.queue_exploded is True
    assert sat.erlang_c_prob == 1.0
    assert sat.expected_wait_minutes is None

    # Large c=250 must not overflow math.factorial
    large = compute_mmc_analytical(1200.0, 6.0, 250)
    assert large.utilization == 0.8
    assert large.queue_exploded is False
    assert 0.0 < large.erlang_c_prob < 1.0
    assert large.expected_wait_minutes is not None and large.expected_wait_minutes > 0.0


def test_multistage_explosion_threshold_identifies_downstream_bottleneck() -> None:
    """Queue explosion detector pinpoints a tight downstream L2 stage and flags explosion above it."""
    cfg = MultiStageConfig(
        stages=(
            StageConfig(
                name="l1_fast",
                num_reviewers=5,
                service_rate_per_hour=8.0,
                base_detection_rate=0.60,
                escalation_prob=0.80,
                fatigue_drift_per_task=0.0,
            ),
            StageConfig(
                name="l2_tight",
                num_reviewers=1,
                service_rate_per_hour=4.0,
                base_detection_rate=0.90,
                escalation_prob=0.0,
                fatigue_drift_per_task=0.0,
            ),
        ),
        arrival_rate_per_hour=4.0,
        horizon_hours=30.0,
        ai_error_rate=0.20,
        seed=17,
    )
    report = detect_explosion_threshold(cfg, search_steps=6)
    assert report.bottleneck_stage == "l2_tight"
    assert report.currently_exploded is False
    assert report.analytical_threshold_per_hour > 4.0

    # Pushing arrival rate above analytical threshold triggers explosion at l2_tight
    overloaded = MultiStageConfig(
        stages=cfg.stages,
        arrival_rate_per_hour=report.analytical_threshold_per_hour * 1.25,
        horizon_hours=30.0,
        ai_error_rate=0.20,
        seed=17,
    )
    res = simulate_multistage_mmc(overloaded)
    assert res.any_stage_exploded is True
    assert res.bottleneck_stage == "l2_tight"


def test_reviewer_fatigue_drift_degrades_detection_and_respects_floor() -> None:
    """Sustained load with fatigue drift increases escaped defects while respecting min_detection_rate."""
    cfg = MultiStageConfig(
        stages=(
            StageConfig(
                name="l1_fatigued",
                num_reviewers=2,
                service_rate_per_hour=8.0,
                base_detection_rate=0.85,
                escalation_prob=0.0,
                fatigue_drift_per_task=0.02,
                fatigue_recovery_per_hour=0.0,
                min_detection_rate=0.30,
            ),
        ),
        arrival_rate_per_hour=12.0,
        horizon_hours=24.0,
        ai_error_rate=0.35,
        seed=29,
    )
    res = simulate_multistage_mmc(cfg)
    stage = res.stages[0]
    assert stage.final_effective_detection_rate >= 0.30
    assert stage.mean_effective_detection_rate < stage.base_detection_rate
    assert stage.fatigue_drift > 0.0

    drift = analyze_fatigue_drift(cfg)
    assert drift.additional_escaped_defects > 0
    assert drift.escape_rate_drift > 0.0
    assert drift.fatigue_severity in {"moderate", "severe"}


def test_optimal_escalation_routing_avoids_downstream_queue_explosion() -> None:
    """Routing optimizer reduces excessive escalation to prevent L2 collapse and cut total cost."""
    cfg = MultiStageConfig(
        stages=(
            StageConfig(
                name="l1_triage",
                num_reviewers=4,
                service_rate_per_hour=8.0,
                base_detection_rate=0.70,
                escalation_prob=0.95,  # Adversarial: floods L2
                fatigue_drift_per_task=0.005,
            ),
            StageConfig(
                name="l2_specialist",
                num_reviewers=1,
                service_rate_per_hour=5.0,
                base_detection_rate=0.92,
                escalation_prob=0.0,
                fatigue_drift_per_task=0.003,
            ),
        ),
        arrival_rate_per_hour=12.0,
        horizon_hours=24.0,
        ai_error_rate=0.25,
        seed=55,
    )
    rec = optimize_escalation_routing(cfg, grid_steps=7)
    assert rec.avoids_queue_explosion is True
    assert rec.optimal_escalation_probs[0] < rec.current_escalation_probs[0]
    assert rec.optimal_total_cost < rec.current_total_cost
    assert rec.cost_reduction_pct > 0.0


def test_extension_validation_and_adversarial_inputs() -> None:
    """Invalid multi-stage configs and routing parameters raise ValueError."""
    with pytest.raises(ValueError, match="at least one"):
        simulate_multistage_mmc(MultiStageConfig(stages=()))
    with pytest.raises(ValueError, match="duplicate stage name"):
        simulate_multistage_mmc(
            MultiStageConfig(stages=(StageConfig(name="dup"), StageConfig(name="dup")))
        )
    with pytest.raises(ValueError, match="min_detection_rate"):
        StageConfig(name="bad", base_detection_rate=0.5, min_detection_rate=0.6).validate()
    with pytest.raises(ValueError, match="grid_steps"):
        optimize_escalation_routing(default_multistage_config(), grid_steps=1)


def test_cli_bench_and_multistage_modes(capsys: pytest.CaptureFixture[str]) -> None:
    """CLI --bench and --multistage exit 0 with valid deterministic JSON receipts."""
    rc_bench = main(["--bench", "--seed", "42"])
    assert rc_bench == 0
    bench_data = json.loads(capsys.readouterr().out)
    assert bench_data["mode"] == "bench"
    assert bench_data["tasks_simulated"] > 1000
    assert bench_data["elapsed_ms"] <= 500.0
    assert "explosion_threshold" in bench_data
    assert "fatigue_drift" in bench_data
    assert "escalation_routing" in bench_data

    rc_ms = main(["--multistage", "--horizon-hours", "16", "--seed", "42"])
    assert rc_ms == 0
    ms_data = json.loads(capsys.readouterr().out)
    assert ms_data["mode"] == "multistage"
    assert len(ms_data["result"]["stages"]) == 3
    assert "explosion_threshold" in ms_data
    assert "fatigue_drift" in ms_data
    assert "escalation_routing" in ms_data
