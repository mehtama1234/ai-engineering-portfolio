"""Unit and integration tests for grid_forecast_dispatch."""

from __future__ import annotations

import json
from pathlib import Path
import pytest

from grid_forecast_dispatch import (
    BatterySpec,
    ForecastInput,
    GridConstraints,
    HistoricalInterval,
    ProbabilisticLoadForecaster,
    ProbabilisticLoadPoint,
    build_synthetic_history,
    optimize_dispatch,
    run_demo_scenario,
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
