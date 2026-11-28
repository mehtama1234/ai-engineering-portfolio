"""Unit tests for edge_thermal_budget."""

from __future__ import annotations

import json
from pathlib import Path
import pytest

from edge_thermal_budget import (
    AcceleratorSpec,
    AmbientSpike,
    DVFSStep,
    RCThermalNetwork,
    ThermalProfile,
    WorkloadStage,
    __version__,
    build_default_rc_scenario,
    build_demo_scenario,
    compute_clock_scale,
    compute_fps_envelope,
    evaluate_ambient_c,
    evaluate_stage,
    recommend_max_hz_scale,
    simulate_rc_network_transient,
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


def test_rc_network_steady_state_and_ambient_spikes() -> None:
    accel, network, stages, dvfs_steps, _ = build_default_rc_scenario()
    # Single unthrottled OPP to verify exact 2-node Cauer steady-state convergence.
    flat_opp = [DVFSStep(name="P0", clock_scale=1.0, trip_temp_c=120.0, hysteresis_c=2.0)]
    res = simulate_rc_network_transient(
        accelerator=accel,
        network=network,
        stages=stages,
        dvfs_steps=flat_opp,
        duration_s=1500.0,
        dt_s=1.0,
        sample_every=300,
    )
    expected_case = network.base_ambient_c + res.average_power_w * network.r_ca_c_per_w
    expected_junction = expected_case + res.average_power_w * network.r_jc_c_per_w
    assert res.final_case_c == pytest.approx(expected_case, abs=0.2)
    assert res.final_junction_c == pytest.approx(expected_junction, abs=0.2)
    assert res.final_junction_c > res.final_case_c > network.base_ambient_c

    # Verify ambient spike profiles evaluate accurately.
    spikes = [
        AmbientSpike(start_s=10.0, duration_s=10.0, delta_c=10.0, profile="step"),
        AmbientSpike(start_s=20.0, duration_s=10.0, delta_c=10.0, profile="trapezoid"),
        AmbientSpike(start_s=30.0, duration_s=10.0, delta_c=10.0, profile="half_sine"),
    ]
    assert evaluate_ambient_c(25.0, 5.0, spikes) == 25.0
    assert evaluate_ambient_c(25.0, 15.0, spikes) == 35.0
    assert evaluate_ambient_c(25.0, 25.0, spikes) == 35.0
    assert evaluate_ambient_c(25.0, 35.0, spikes) == pytest.approx(35.0, abs=1e-6)
    assert evaluate_ambient_c(25.0, 45.0, spikes) == 25.0


def test_rc_network_dvfs_stepping_and_recovery_under_spike() -> None:
    accel, network, stages, dvfs_steps, _ = build_default_rc_scenario()
    severe_spike = [AmbientSpike(start_s=20.0, duration_s=100.0, delta_c=28.0, profile="trapezoid")]
    res = simulate_rc_network_transient(
        accelerator=accel,
        network=network,
        stages=stages,
        dvfs_steps=dvfs_steps,
        ambient_spikes=severe_spike,
        duration_s=450.0,
        dt_s=0.5,
        initial_junction_c=71.0,
        initial_case_c=62.0,
        sample_every=20,
    )
    assert res.peak_ambient_c == pytest.approx(network.base_ambient_c + 28.0, abs=0.1)
    assert res.dvfs_transitions >= 2
    assert res.min_clock_scale < 1.0
    assert sum(res.time_in_dvfs_state_s.values()) == pytest.approx(450.0, abs=0.5)
    # After the spike ends and the heatsink cools, governor recovers back to a higher OPP.
    assert res.trace[-1].clock_scale > res.min_clock_scale


def test_sustained_vs_burst_fps_envelope_monotonic() -> None:
    accel, network, stages, dvfs_steps, _ = build_default_rc_scenario()
    # Constrain cooling resistance so sustained FPS is below peak unthrottled FPS.
    tight_net = RCThermalNetwork(
        r_jc_c_per_w=1.2,
        c_j_j_per_c=4.0,
        r_ca_c_per_w=3.8,
        c_c_j_per_c=55.0,
        base_ambient_c=40.0,
        junction_max_c=95.0,
        case_max_c=78.0,
    )
    report = compute_fps_envelope(
        accelerator=accel,
        network=tight_net,
        stages=stages,
        dvfs_steps=dvfs_steps,
        burst_windows_s=(5.0, 15.0, 30.0, 60.0),
        sustained_horizon_s=400.0,
        dt_s=1.0,
        iterations=12,
    )
    assert report.sustained_fps > 0.0
    assert report.peak_unthrottled_fps >= report.burst_envelopes[0].max_burst_fps
    assert report.burst_envelopes[0].max_burst_fps >= report.sustained_fps
    # Shorter burst windows allow equal or higher FPS than longer burst windows.
    for earlier, later in zip(report.burst_envelopes, report.burst_envelopes[1:]):
        assert earlier.max_burst_fps + 0.05 >= later.max_burst_fps


def test_rc_network_adversarial_validation_and_stiff_stability() -> None:
    accel, network, stages, dvfs_steps, _ = build_default_rc_scenario()
    # Unordered DVFS table must be rejected.
    bad_dvfs = [
        DVFSStep(name="LOW", clock_scale=0.5, trip_temp_c=80.0),
        DVFSStep(name="HIGH", clock_scale=1.0, trip_temp_c=90.0),
    ]
    with pytest.raises(ValueError, match="highest clock_scale to lowest"):
        simulate_rc_network_transient(accel, network, stages, bad_dvfs)

    # Invalid spike profile must be rejected.
    bad_spike = [AmbientSpike(start_s=0.0, duration_s=10.0, delta_c=5.0, profile="sawtooth")]
    with pytest.raises(ValueError, match="AmbientSpike profile"):
        simulate_rc_network_transient(accel, network, stages, dvfs_steps, ambient_spikes=bad_spike)

    # Stiff RC network (tiny junction capacitance = 0.05 J/C, large dt = 2.0 s) must stay stable.
    stiff_net = RCThermalNetwork(
        r_jc_c_per_w=0.8,
        c_j_j_per_c=0.05,
        r_ca_c_per_w=2.5,
        c_c_j_per_c=100.0,
        base_ambient_c=30.0,
        junction_max_c=95.0,
    )
    stiff_res = simulate_rc_network_transient(
        accel, stiff_net, stages, dvfs_steps, duration_s=120.0, dt_s=2.0, sample_every=10
    )
    assert stiff_net.base_ambient_c < stiff_res.peak_junction_c < 200.0
    assert stiff_res.final_junction_c >= stiff_res.final_case_c


def test_cli_bench_emits_fast_json_receipts(capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = main(["--bench"])
    assert exit_code == 0
    receipt = json.loads(capsys.readouterr().out)
    assert receipt["benchmark"] == "edge-thermal-budget-rc-network"
    assert receipt["scenarios_evaluated"] >= 8
    assert receipt["total_rc_steps"] > 2000
    assert receipt["steps_per_second"] > 0.0
    assert receipt["elapsed_ms"] <= 200.0
    assert "fps_envelope" in receipt
    assert len(receipt["fps_envelope"]["burst_envelopes"]) == 4
