"""Unit tests for edge_thermal_budget."""

from __future__ import annotations

import json
from pathlib import Path
import pytest

from edge_thermal_budget import (
    AcceleratorSpec,
    ThermalProfile,
    WorkloadStage,
    __version__,
    build_demo_scenario,
    compute_clock_scale,
    evaluate_stage,
    recommend_max_hz_scale,
    simulate_thermal_budget,
)
from edge_thermal_budget.cli import main


def test_version_and_clock_scale_curve() -> None:
    assert __version__ == "0.1.0"
    thermal = ThermalProfile(
        ambient_c=25.0,
        throttle_start_c=75.0,
        junction_max_c=95.0,
        thermal_resistance_c_per_w=2.5,
        thermal_capacitance_j_per_c=40.0,
        min_throttle_scale=0.4,
    )
    assert compute_clock_scale(60.0, thermal) == 1.0
    assert compute_clock_scale(75.0, thermal) == 1.0
    assert compute_clock_scale(85.0, thermal) == pytest.approx(0.7, abs=1e-5)
    assert compute_clock_scale(95.0, thermal) == 0.4
    assert compute_clock_scale(105.0, thermal) == 0.4


def test_roofline_stage_evaluation_compute_vs_memory_bound() -> None:
    accel = AcceleratorSpec(
        name="EdgeNPU-20",
        peak_tops=20.0,
        idle_power_w=2.0,
        peak_compute_power_w=10.0,
        memory_bandwidth_gbps=40.0,
        tdp_w=12.0,
    )
    compute_heavy = WorkloadStage(
        name="conv_backbone",
        ops_gops=200.0,
        memory_mb=32.0,
        target_hz=20.0,
        latency_budget_ms=20.0,
        efficiency=0.8,
    )
    memory_heavy = WorkloadStage(
        name="kv_decode",
        ops_gops=5.0,
        memory_mb=512.0,
        target_hz=10.0,
        latency_budget_ms=25.0,
        efficiency=0.8,
    )

    m_comp = evaluate_stage(compute_heavy, accel, clock_scale=1.0)
    m_mem = evaluate_stage(memory_heavy, accel, clock_scale=1.0)

    assert m_comp.bottleneck == "compute"
    assert m_comp.meets_budget is True
    assert m_mem.bottleneck == "memory"
    assert m_mem.latency_ms == m_mem.memory_ms

    # Throttling clock scale increases compute latency inversely with clock_scale.
    m_comp_throttled = evaluate_stage(compute_heavy, accel, clock_scale=0.5)
    assert m_comp_throttled.compute_ms == pytest.approx(m_comp.compute_ms * 2.0, rel=1e-3)


def test_transient_throttling_and_recommendation() -> None:
    accel, thermal, stages = build_demo_scenario()
    # Raise ambient temperature so the demo workload triggers throttling and misses deadlines.
    hot_thermal = ThermalProfile(
        ambient_c=52.0,
        throttle_start_c=thermal.throttle_start_c,
        junction_max_c=thermal.junction_max_c,
        thermal_resistance_c_per_w=4.2,
        thermal_capacitance_j_per_c=30.0,
        min_throttle_scale=thermal.min_throttle_scale,
    )
    res = simulate_thermal_budget(accel, hot_thermal, stages, duration_s=300.0, dt_s=1.0)
    assert res.time_to_throttle_s is not None
    assert res.min_clock_scale < 1.0
    assert res.peak_temp_c > hot_thermal.throttle_start_c
    assert len(res.warnings) >= 1

    rec = recommend_max_hz_scale(accel, hot_thermal, stages, duration_s=300.0, dt_s=1.0)
    assert 0.0 < rec["recommended_hz_scale"] <= 1.0


def test_validation_rejects_invalid_inputs() -> None:
    accel, thermal, stages = build_demo_scenario()
    bad_thermal = ThermalProfile(
        ambient_c=80.0,
        throttle_start_c=75.0,
        junction_max_c=95.0,
        thermal_resistance_c_per_w=2.0,
        thermal_capacitance_j_per_c=30.0,
    )
    with pytest.raises(ValueError, match="ambient_c < throttle_start_c < junction_max_c"):
        simulate_thermal_budget(accel, bad_thermal, stages)

    with pytest.raises(ValueError, match="At least one WorkloadStage"):
        simulate_thermal_budget(accel, thermal, [])

    with pytest.raises(ValueError, match="dt_s must be positive"):
        simulate_thermal_budget(accel, thermal, stages, duration_s=10.0, dt_s=20.0)


def test_cli_demo_and_scenario_file(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    exit_code = main(["--demo", "--duration-s", "120", "--sample-every", "60", "--recommend"])
    assert exit_code == 0
    captured = capsys.readouterr()
    data = json.loads(captured.out)
    assert data["accelerator"] == "Orin-Class-15W-Edge"
    assert "recommendation" in data
    assert len(data["trace"]) == 3

    scenario_file = tmp_path / "scenario.json"
    scenario_file.write_text(
        json.dumps(
            {
                "accelerator": {
                    "name": "Custom-10W",
                    "peak_tops": 16.0,
                    "idle_power_w": 1.5,
                    "peak_compute_power_w": 8.0,
                    "memory_bandwidth_gbps": 48.0,
                    "tdp_w": 10.0,
                },
                "thermal": {
                    "ambient_c": 25.0,
                    "throttle_start_c": 80.0,
                    "junction_max_c": 95.0,
                    "thermal_resistance_c_per_w": 3.0,
                    "thermal_capacitance_j_per_c": 35.0,
                },
                "stages": [
                    {
                        "name": "obstacle_net",
                        "ops_gops": 40.0,
                        "memory_mb": 48.0,
                        "target_hz": 20.0,
                        "latency_budget_ms": 15.0,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    exit_code2 = main(["--scenario", str(scenario_file), "--duration-s", "60", "--sample-every", "30"])
    assert exit_code2 == 0
    data2 = json.loads(capsys.readouterr().out)
    assert data2["accelerator"] == "Custom-10W"
    assert data2["feasible"] is True
