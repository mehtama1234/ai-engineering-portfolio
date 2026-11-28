"""Unit and integration tests for grid_forecast_dispatch."""

from __future__ import annotations

import json
from pathlib import Path
import pytest

from grid_forecast_dispatch import (
    BatterySpec,
    CycleDegradationModel,
    ForecastInput,
    GridConstraints,
    HistoricalInterval,
    ProbabilisticLoadForecaster,
    ProbabilisticLoadPoint,
    RecedingHorizonConfig,
    build_synthetic_history,
    compare_horizons,
    optimize_dispatch,
    run_demo_scenario,
    schedule_receding_horizon,
)
from grid_forecast_dispatch.cli import main as cli_main


def test_forecaster_produces_ordered_calibrated_quantiles() -> None:
    history = build_synthetic_history(days=7)
    forecaster = ProbabilisticLoadForecaster().fit(history)
    assert forecaster.is_fitted

    horizon = [
        ForecastInput(step=h, hour_of_day=h, temperature_c=22.0 + 0.3 * h, price_per_mwh=50.0)
        for h in range(24)
    ]
    forecast = forecaster.predict(horizon)
    assert len(forecast) == 24
    for pt in forecast:
        assert 0.0 <= pt.p10_mw <= pt.p50_mw <= pt.p90_mw
        assert pt.sigma_mw > 0.0
        assert pt.p90_mw > pt.p50_mw


def test_dispatch_enforces_physical_ramp_and_soc_bounds() -> None:
    forecast = [
        ProbabilisticLoadPoint(
            step=t,
            hour_of_day=t % 24,
            p10_mw=30.0,
            p50_mw=35.0 if t < 4 else 55.0,
            p90_mw=38.0 if t < 4 else 59.0,
            sigma_mw=2.5,
            price_per_mwh=25.0 if t < 4 else 160.0,
        )
        for t in range(8)
    ]
    battery = BatterySpec(
        capacity_mwh=30.0,
        max_charge_mw=10.0,
        max_discharge_mw=10.0,
        max_ramp_mw_per_step=5.0,
        round_trip_efficiency=0.90,
        min_soc_fraction=0.15,
        max_soc_fraction=0.90,
        initial_soc_fraction=0.50,
        initial_power_mw=0.0,
    )
    grid = GridConstraints(
        max_grid_import_mw=65.0,
        thermal_ramp_mw_per_step=18.0,
        initial_grid_import_mw=35.0,
        spinning_reserve_fraction=0.08,
    )

    plan = optimize_dispatch(forecast, battery, grid)
    assert plan.feasible
    assert plan.savings_usd > 0.0
    assert plan.peak_grid_import_mw <= grid.max_grid_import_mw + 1e-6

    prev_batt = battery.initial_power_mw
    prev_grid = grid.initial_grid_import_mw
    for step in plan.steps:
        assert battery.min_soc_mwh - 1e-6 <= step.soc_mwh <= battery.max_soc_mwh + 1e-6
        assert abs(step.battery_power_mw - prev_batt) <= battery.max_ramp_mw_per_step + 1e-6
        assert abs(step.grid_import_mw - prev_grid) <= grid.thermal_ramp_mw_per_step + 1e-6
        assert step.reserve_shortfall_mw <= 1e-6
        assert step.unserved_load_mw <= 1e-6
        prev_batt = step.battery_power_mw
        prev_grid = step.grid_import_mw


def test_dispatch_flags_infeasible_when_feeder_limit_is_exceeded() -> None:
    forecast = [
        ProbabilisticLoadPoint(
            step=t,
            hour_of_day=t,
            p10_mw=85.0,
            p50_mw=90.0,
            p90_mw=95.0,
            sigma_mw=3.5,
            price_per_mwh=100.0,
        )
        for t in range(4)
    ]
    battery = BatterySpec(
        capacity_mwh=10.0,
        max_charge_mw=5.0,
        max_discharge_mw=5.0,
        max_ramp_mw_per_step=5.0,
        initial_soc_fraction=0.50,
    )
    grid = GridConstraints(
        max_grid_import_mw=60.0,
        thermal_ramp_mw_per_step=20.0,
        initial_grid_import_mw=60.0,
        spinning_reserve_fraction=0.10,
    )
    plan = optimize_dispatch(forecast, battery, grid)
    assert not plan.feasible
    assert plan.total_unserved_load_mwh > 0.0
    assert plan.total_reserve_shortfall_mwh > 0.0


def test_validation_rejects_invalid_inputs() -> None:
    forecaster = ProbabilisticLoadForecaster()
    with pytest.raises(RuntimeError):
        forecaster.predict([ForecastInput(step=0, hour_of_day=0, temperature_c=20.0, price_per_mwh=40.0)])

    with pytest.raises(ValueError):
        forecaster.fit([HistoricalInterval(hour_of_day=0, load_mw=20.0, temperature_c=20.0)])

    with pytest.raises(ValueError):
        BatterySpec(
            capacity_mwh=20.0,
            max_charge_mw=5.0,
            max_discharge_mw=5.0,
            max_ramp_mw_per_step=2.0,
            min_soc_fraction=0.8,
            max_soc_fraction=0.2,
        )

    with pytest.raises(ValueError):
        GridConstraints(max_grid_import_mw=50.0, thermal_ramp_mw_per_step=10.0, initial_grid_import_mw=60.0)


def test_cli_demo_and_input_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    rc = cli_main(["--demo", "--compact"])
    assert rc == 0
    demo_out = json.loads(capsys.readouterr().out)
    assert demo_out["scenario"] == "24h_peak_shaving_and_reserve_dispatch"
    assert demo_out["dispatch_plan"]["feasible"] is True
    assert len(demo_out["dispatch_plan"]["steps"]) == 24

    # Also test --input JSON workflow.
    history = build_synthetic_history(days=2)
    payload = {
        "history": [
            {
                "hour_of_day": h.hour_of_day,
                "load_mw": h.load_mw,
                "temperature_c": h.temperature_c,
                "is_weekend": h.is_weekend,
            }
            for h in history
        ],
        "horizon": [
            {"step": i, "hour_of_day": i, "temperature_c": 23.0, "price_per_mwh": 40.0 + 10.0 * i}
            for i in range(6)
        ],
        "battery": {
            "capacity_mwh": 20.0,
            "max_charge_mw": 8.0,
            "max_discharge_mw": 8.0,
            "max_ramp_mw_per_step": 4.0,
        },
        "grid": {
            "max_grid_import_mw": 70.0,
            "thermal_ramp_mw_per_step": 20.0,
            "initial_grid_import_mw": 35.0,
        },
    }
    input_file = tmp_path / "scenario.json"
    input_file.write_text(json.dumps(payload), encoding="utf-8")

    rc2 = cli_main(["--input", str(input_file)])
    assert rc2 == 0
    custom_out = json.loads(capsys.readouterr().out)
    assert len(custom_out["forecast"]) == 6
    assert len(custom_out["dispatch_plan"]["steps"]) == 6
    assert custom_out["dispatch_plan"]["feasible"] is True


def test_demo_scenario_beats_no_battery_baseline() -> None:
    demo = run_demo_scenario()
    plan = demo["dispatch_plan"]
    assert isinstance(plan, dict)
    assert plan["feasible"] is True
    assert plan["savings_usd"] > 0.0
    assert plan["peak_grid_import_mw"] <= plan["baseline_peak_import_mw"]


def test_receding_horizon_scheduler_enforces_invariants_and_beats_counterfactuals() -> None:
    import math

    history = build_synthetic_history(days=7)
    forecaster = ProbabilisticLoadForecaster().fit(history)
    horizon_inputs = [
        ForecastInput(
            step=t,
            hour_of_day=t % 24,
            temperature_c=24.0 + 7.5 * math.sin(2.0 * math.pi * ((t % 24) - 9) / 24.0),
            price_per_mwh=160.0 if 17 <= (t % 24) <= 21 else (30.0 if 10 <= (t % 24) <= 15 else 48.0),
        )
        for t in range(24)
    ]
    forecast = forecaster.predict(horizon_inputs)
    battery = BatterySpec(
        capacity_mwh=48.0,
        max_charge_mw=12.0,
        max_discharge_mw=12.0,
        max_ramp_mw_per_step=6.0,
        initial_soc_fraction=0.50,
    )
    grid = GridConstraints(
        max_grid_import_mw=62.5,
        thermal_ramp_mw_per_step=18.0,
        initial_grid_import_mw=35.0,
        spinning_reserve_fraction=0.08,
    )
    cfg = RecedingHorizonConfig(
        lookahead_steps=12,
        commit_steps=2,
        soc_grid_points=13,
        power_grid_points=7,
    )

    plan = schedule_receding_horizon(forecast, battery, grid, config=cfg)
    assert len(plan.steps) == 24
    assert plan.windows_solved == 12
    assert plan.feasible
    assert plan.counterfactuals.savings_vs_no_battery_usd > 0.0
    assert plan.counterfactuals.savings_vs_myopic_usd > 0.0

    prev_p = battery.initial_power_mw
    prev_grid = grid.initial_grid_import_mw
    for step in plan.steps:
        assert battery.min_soc_mwh - 1e-6 <= step.soc_mwh <= battery.max_soc_mwh + 1e-6
        assert abs(step.battery_power_mw - prev_p) <= battery.max_ramp_mw_per_step + 1e-6
        assert abs(step.grid_import_mw - prev_grid) <= grid.thermal_ramp_mw_per_step + 1e-6
        prev_p = step.battery_power_mw
        prev_grid = step.grid_import_mw

    sweep = compare_horizons(forecast, battery, grid, lookahead_horizons=[2, 10], base_config=cfg)
    assert len(sweep) == 2
    assert sweep[1].total_cost_usd <= sweep[0].total_cost_usd + 1e-6


def test_cycle_degradation_model_penalizes_deep_dod_and_reversals() -> None:
    deg = CycleDegradationModel(
        base_cost_per_mwh=5.0,
        dod_stress_weight=2.0,
        dod_exponent=2.0,
        reversal_penalty_usd=10.0,
        max_equivalent_cycles_budget=0.5,
        excess_cycle_penalty_usd=200.0,
    )
    shallow_cost = deg.step_cost(0.0, 5.0, 38.0, 33.0, capacity_mwh=40.0, step_hours=1.0)
    deep_cost = deg.step_cost(0.0, 5.0, 12.0, 7.0, capacity_mwh=40.0, step_hours=1.0)
    assert deep_cost > shallow_cost

    no_rev_cost = deg.step_cost(5.0, 5.0, 25.0, 20.0, capacity_mwh=40.0, step_hours=1.0)
    rev_cost = deg.step_cost(-5.0, 5.0, 25.0, 20.0, capacity_mwh=40.0, step_hours=1.0)
    assert abs((rev_cost - no_rev_cost) - 10.0) < 1e-9

    assert deg.estimate_equivalent_cycles(80.0, capacity_mwh=40.0) == pytest.approx(1.0)
    assert deg.budget_overage_penalty(1.0) == pytest.approx(100.0)

    # High degradation cost should discourage arbitrage throughput compared to zero degradation.
    forecast = [
        ProbabilisticLoadPoint(
            step=t,
            hour_of_day=t % 24,
            p10_mw=28.0,
            p50_mw=30.0,
            p90_mw=32.0,
            sigma_mw=1.5,
            price_per_mwh=40.0 if t < 4 else 55.0,
        )
        for t in range(8)
    ]
    battery = BatterySpec(
        capacity_mwh=20.0,
        max_charge_mw=8.0,
        max_discharge_mw=8.0,
        max_ramp_mw_per_step=4.0,
    )
    grid = GridConstraints(
        max_grid_import_mw=60.0,
        thermal_ramp_mw_per_step=20.0,
        initial_grid_import_mw=30.0,
    )
    low_deg_plan = schedule_receding_horizon(
        forecast,
        battery,
        grid,
        config=RecedingHorizonConfig(
            lookahead_steps=8,
            degradation_model=CycleDegradationModel(base_cost_per_mwh=0.0, reversal_penalty_usd=0.0),
        ),
    )
    high_deg_plan = schedule_receding_horizon(
        forecast,
        battery,
        grid,
        config=RecedingHorizonConfig(
            lookahead_steps=8,
            degradation_model=CycleDegradationModel(base_cost_per_mwh=40.0, reversal_penalty_usd=25.0),
        ),
    )
    assert high_deg_plan.battery_throughput_mwh <= low_deg_plan.battery_throughput_mwh


def test_adversarial_load_spike_and_escalated_reserve_penalties() -> None:
    forecast = [
        ProbabilisticLoadPoint(
            step=t,
            hour_of_day=t,
            p10_mw=50.0,
            p50_mw=55.0,
            p90_mw=62.0,
            sigma_mw=5.0,
            price_per_mwh=120.0,
        )
        for t in range(6)
    ]
    # Adversarial realized load spikes well above feeder + battery capacity.
    realized = [55.0, 58.0, 82.0, 85.0, 60.0, 55.0]
    battery = BatterySpec(
        capacity_mwh=16.0,
        max_charge_mw=6.0,
        max_discharge_mw=6.0,
        max_ramp_mw_per_step=3.0,
        initial_soc_fraction=0.10,  # Starts right at min_soc boundary
        initial_power_mw=6.0,       # Ramp-trapped adversarial initial state
    )
    grid = GridConstraints(
        max_grid_import_mw=60.0,
        thermal_ramp_mw_per_step=15.0,
        initial_grid_import_mw=55.0,
        spinning_reserve_fraction=0.10,
        reserve_shortfall_penalty_per_mwh=300.0,
    )
    base_plan = schedule_receding_horizon(
        forecast,
        battery,
        grid,
        config=RecedingHorizonConfig(lookahead_steps=4, reserve_shortfall_escalation=0.0),
        realized_loads_mw=realized,
    )
    escalated_plan = schedule_receding_horizon(
        forecast,
        battery,
        grid,
        config=RecedingHorizonConfig(lookahead_steps=4, reserve_shortfall_escalation=40.0),
        realized_loads_mw=realized,
    )
    assert not base_plan.feasible
    assert base_plan.total_unserved_load_mwh > 0.0
    assert base_plan.total_reserve_shortfall_mwh > 0.0
    assert escalated_plan.reserve_penalty_usd > base_plan.reserve_penalty_usd


def test_receding_horizon_validation_rejects_invalid_configs() -> None:
    with pytest.raises(ValueError):
        RecedingHorizonConfig(lookahead_steps=4, commit_steps=5)
    with pytest.raises(ValueError):
        CycleDegradationModel(dod_exponent=0.5)
    with pytest.raises(ValueError):
        CycleDegradationModel(max_equivalent_cycles_budget=0.0)

    pt = ProbabilisticLoadPoint(
        step=0, hour_of_day=0, p10_mw=20.0, p50_mw=25.0, p90_mw=30.0, sigma_mw=3.0, price_per_mwh=40.0
    )
    battery = BatterySpec(capacity_mwh=20.0, max_charge_mw=5.0, max_discharge_mw=5.0, max_ramp_mw_per_step=2.5)
    grid = GridConstraints(max_grid_import_mw=50.0, thermal_ramp_mw_per_step=10.0, initial_grid_import_mw=25.0)
    with pytest.raises(ValueError):
        schedule_receding_horizon([pt], battery, grid, realized_loads_mw=[25.0, 26.0])
    with pytest.raises(ValueError):
        schedule_receding_horizon([pt], battery, grid, realized_loads_mw=[-1.0])


def test_cli_bench_emits_fast_deterministic_json_receipt(capsys: pytest.CaptureFixture[str]) -> None:
    rc = cli_main(["--bench", "--compact"])
    assert rc == 0
    receipt = json.loads(capsys.readouterr().out)
    assert receipt["benchmark"] == "multi_horizon_receding_battery_dispatch"
    assert receipt["horizon_hours"] == 48
    assert receipt["elapsed_ms"] < 500.0
    assert receipt["primary_schedule"]["feasible"] is True
    assert receipt["primary_schedule"]["counterfactuals"]["savings_vs_no_battery_usd"] > 0.0
    assert receipt["primary_schedule"]["counterfactuals"]["savings_vs_myopic_usd"] > 0.0
    assert len(receipt["horizon_sweep"]) == 3
