"""Unit and CLI tests for workflow_roi_calc."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest

from workflow_roi_calc import (
    AdoptionCurve,
    InvestmentProfile,
    WorkflowScenario,
    WorkflowState,
    compute_unit_economics,
    demo_scenario,
    evaluate_workflow_roi,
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
