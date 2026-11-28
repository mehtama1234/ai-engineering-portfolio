"""Unit and CLI tests for workflow_roi_calc."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest

from workflow_roi_calc import (
    AdoptionCurve,
    InvestmentProfile,
    UncertaintySpec,
    WorkflowScenario,
    WorkflowState,
    compute_unit_economics,
    demo_scenario,
    evaluate_workflow_roi,
    run_benchmark,
    run_monte_carlo_sensitivity,
    run_sensitivity_grid,
    scenario_from_dict,
)
from workflow_roi_calc.cli import main


def test_unit_economics_geometric_vs_single_pass_rework() -> None:
    state = WorkflowState(
        handle_time_minutes=20.0,
        rework_rate=0.25,
        rework_time_multiplier=0.5,
        qa_review_minutes=3.0,
        hourly_labor_cost=60.0,
        variable_tool_cost_per_unit=0.50,
    )
    geo = compute_unit_economics(state, rework_model="geometric")
    single = compute_unit_economics(state, rework_model="single_pass")

    # Geometric expected rework passes = 0.25 / 0.75 = 1/3
    assert geo.expected_rework_passes == pytest.approx(1.0 / 3.0)
    assert geo.effective_minutes_per_unit == pytest.approx(20.0 + (1.0 / 3.0) * 10.0 + 3.0)
    assert geo.total_cost_per_unit == pytest.approx(geo.effective_minutes_per_unit + 0.50)

    # Single-pass expected rework passes = 0.25
    assert single.expected_rework_passes == pytest.approx(0.25)
    assert single.effective_minutes_per_unit == pytest.approx(20.0 + 2.5 + 3.0)
    assert geo.total_cost_per_unit > single.total_cost_per_unit


def test_evaluate_demo_scenario_payback_and_npv() -> None:
    report = evaluate_workflow_roi(demo_scenario())

    assert report.minutes_saved_per_assisted_unit > 0
    assert report.cost_saved_per_assisted_unit > 0
    assert report.steady_state_monthly_net_savings > 0
    assert report.net_present_value > 0
    assert report.roi_percent is not None and report.roi_percent > 0
    assert report.payback_month is not None
    assert 1.0 < report.payback_month < report.horizon_months
    assert report.breakeven_adoption_rate is not None
    assert 0.0 < report.breakeven_adoption_rate < 0.80
    assert len(report.monthly_schedule) == 24
    assert report.warnings == []

    # Verify JSON serializability
    serialized = json.dumps(report.to_dict())
    parsed = json.loads(serialized)
    assert parsed["scenario_name"] == "Claims Triage & Response Drafting"


def test_high_rework_erodes_gains_and_triggers_warnings() -> None:
    base = demo_scenario()
    degraded = replace(
        base,
        assisted=replace(
            base.assisted,
            rework_rate=0.65,
            qa_review_minutes=8.0,
        ),
    )
    report = evaluate_workflow_roi(degraded)

    assert report.minutes_saved_per_assisted_unit < 0
    assert report.cost_saved_per_assisted_unit < 0
    assert report.payback_month is None
    assert report.breakeven_adoption_rate is None
    assert len(report.warnings) >= 3


def test_validation_rejects_invalid_inputs() -> None:
    with pytest.raises(ValueError, match="rework_rate"):
        compute_unit_economics(WorkflowState(handle_time_minutes=10.0, rework_rate=1.0))

    with pytest.raises(ValueError, match="handle_time_minutes"):
        compute_unit_economics(WorkflowState(handle_time_minutes=0.0))

    bad_adoption = AdoptionCurve(start_rate=0.2, target_rate=1.2, ramp_months=3)
    with pytest.raises(ValueError, match="target_rate"):
        bad_adoption.validate()

    with pytest.raises(ValueError, match="Invalid scenario payload"):
        scenario_from_dict({"name": "incomplete"})


def test_sensitivity_grid_monotonic_in_adoption() -> None:
    scenario = demo_scenario()
    grid = run_sensitivity_grid(
        scenario,
        rework_rates=[0.10, 0.25],
        adoption_targets=[0.30, 0.60, 0.90],
    )
    assert len(grid) == 6
    low_rework_rows = [r for r in grid if r["assisted_rework_rate"] == 0.1]
    npvs = [r["net_present_value"] for r in low_rework_rows]
    assert npvs == sorted(npvs)


def test_cli_demo_and_input_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    exit_code = main(["--demo", "--no-schedule", "--sensitivity"])
    assert exit_code == 0
    out = json.loads(capsys.readouterr().out)
    assert out["scenario_name"] == "Claims Triage & Response Drafting"
    assert "monthly_schedule" not in out
    assert len(out["sensitivity_grid"]) == 9

    scenario_file = tmp_path / "scenario.json"
    scenario_file.write_text(
        json.dumps(
            {
                "name": "Support Ticket Summaries",
                "monthly_volume": 1000,
                "baseline": {"handle_time_minutes": 12.0, "rework_rate": 0.1, "hourly_labor_cost": 50.0},
                "assisted": {
                    "handle_time_minutes": 6.0,
                    "rework_rate": 0.15,
                    "qa_review_minutes": 1.5,
                    "hourly_labor_cost": 50.0,
                    "variable_tool_cost_per_unit": 0.10,
                },
                "adoption": {"start_rate": 0.3, "target_rate": 0.8, "ramp_months": 4, "curve_type": "linear"},
                "investment": {"upfront_implementation_cost": 15000.0, "monthly_fixed_cost": 1200.0},
                "horizon_months": 12,
            }
        ),
        encoding="utf-8",
    )
    exit_code_file = main(["--input", str(scenario_file)])
    assert exit_code_file == 0
    file_out = json.loads(capsys.readouterr().out)
    assert file_out["scenario_name"] == "Support Ticket Summaries"
    assert len(file_out["monthly_schedule"]) == 12


def test_monte_carlo_seeded_determinism_and_distributions() -> None:
    scenario = demo_scenario()
    r1 = run_monte_carlo_sensitivity(scenario, trials=1000, seed=123)
    r2 = run_monte_carlo_sensitivity(scenario, trials=1000, seed=123)

    assert r1.to_dict() == r2.to_dict()
    assert r1.trials == 1000
    assert r1.npv.p10 < r1.npv.p50 < r1.npv.p90
    assert r1.payback_months is not None
    assert r1.payback_months.p10 < r1.payback_months.p50 < r1.payback_months.p90
    assert 0.0 < r1.probability_positive_npv <= 1.0
    assert 0.0 < r1.probability_of_payback <= 1.0

    # Higher adoption increases NPV; higher handle time and rework rate decrease NPV.
    assert r1.driver_correlations["adoption_target"] > 0.0
    assert r1.driver_correlations["assisted_handle_time"] < 0.0
    assert r1.driver_correlations["assisted_rework_rate"] < 0.0


def test_monte_carlo_point_mass_matches_deterministic_evaluator() -> None:
    scenario = demo_scenario()
    deterministic = evaluate_workflow_roi(scenario)
    point_spec = UncertaintySpec(
        trials=25,
        seed=7,
        adoption_target_range=(scenario.adoption.target_rate, scenario.adoption.target_rate),
        assisted_handle_time_range=(
            scenario.assisted.handle_time_minutes,
            scenario.assisted.handle_time_minutes,
        ),
        assisted_rework_rate_range=(
            scenario.assisted.rework_rate,
            scenario.assisted.rework_rate,
        ),
    )
    mc = run_monte_carlo_sensitivity(scenario, config=point_spec)

    assert mc.npv.p10 == pytest.approx(deterministic.net_present_value)
    assert mc.npv.p50 == pytest.approx(deterministic.net_present_value)
    assert mc.npv.p90 == pytest.approx(deterministic.net_present_value)
    assert mc.npv.std_dev == pytest.approx(0.0, abs=1e-9)
    assert mc.payback_months is not None
    assert deterministic.payback_month is not None
    assert mc.payback_months.p50 == pytest.approx(deterministic.payback_month)
    assert all(v == 0.0 for v in mc.driver_correlations.values())


def test_monte_carlo_adversarial_no_payback_and_validation() -> None:
    base = demo_scenario()
    unprofitable = replace(
        base,
        assisted=replace(base.assisted, handle_time_minutes=22.0, rework_rate=0.55),
    )
    mc = run_monte_carlo_sensitivity(
        unprofitable,
        config=UncertaintySpec(
            trials=200,
            seed=99,
            assisted_handle_time_range=(20.0, 26.0),
            assisted_rework_rate_range=(0.45, 0.70),
        ),
    )
    assert mc.payback_months is None
    assert mc.payback_achieved_trials == 0
    assert mc.probability_of_payback == 0.0
    assert mc.probability_positive_npv == 0.0
    assert mc.npv.p90 < 0.0

    with pytest.raises(ValueError, match="trials"):
        run_monte_carlo_sensitivity(base, trials=0)

    with pytest.raises(ValueError, match="assisted_rework_rate_range"):
        run_monte_carlo_sensitivity(
            base, config=UncertaintySpec(assisted_rework_rate_range=(0.1, 1.0))
        )

    with pytest.raises(ValueError, match="adoption_target_range"):
        run_monte_carlo_sensitivity(
            base, config=UncertaintySpec(adoption_target_range=(0.8, 0.4))
        )

    with pytest.raises(ValueError, match="assisted_handle_time_range"):
        run_monte_carlo_sensitivity(
            base, config=UncertaintySpec(assisted_handle_time_range=(0.0, 5.0))
        )


def test_cli_monte_carlo_and_bench(capsys: pytest.CaptureFixture[str]) -> None:
    exit_mc = main(["--demo", "--no-schedule", "--monte-carlo", "--trials", "1000", "--seed", "42"])
    assert exit_mc == 0
    mc_out = json.loads(capsys.readouterr().out)
    assert "monte_carlo" in mc_out
    assert mc_out["monte_carlo"]["trials"] == 1000
    assert mc_out["monte_carlo"]["npv"]["p10"] < mc_out["monte_carlo"]["npv"]["p90"]

    exit_bench = main(["--bench", "--trials", "1000", "--seed", "42"])
    assert exit_bench == 0
    bench_out = json.loads(capsys.readouterr().out)
    assert bench_out["benchmark"] == "workflow_roi_calc_monte_carlo"
    assert bench_out["total_trials"] == 3000
    assert bench_out["elapsed_ms"] < 200.0
    assert len(bench_out["receipts"]) == 3
    assert bench_out["receipts"][0]["npv_p50"] == mc_out["monte_carlo"]["npv"]["p50"]

    # Invalid trials in --bench returns exit code 1 with JSON error on stderr
    exit_err = main(["--bench", "--trials", "0"])
    assert exit_err == 1
    err_out = json.loads(capsys.readouterr().err)
    assert "error" in err_out

