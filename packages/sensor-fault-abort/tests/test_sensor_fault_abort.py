"""Tests for sensor_fault_abort watchdog and CLI."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from sensor_fault_abort import (
    AbortAction,
    BlackBoxFrame,
    BlackBoxRingBuffer,
    ChannelSample,
    DegradedModeController,
    FaultKind,
    HealthState,
    InnovationResidualMonitor,
    ModePolicy,
    MultiSensorVoter,
    OperatingMode,
    RedundantSafetySupervisor,
    SensorReading,
    SensorSpec,
    SensorWatchdog,
    WatchdogConfig,
    __version__,
)
from sensor_fault_abort.cli import main as cli_main


def _imu_spec(critical: bool = True) -> SensorSpec:
    return SensorSpec(
        sensor_id="imu",
        expected_period_s=0.05,
        max_stale_s=0.15,
        max_dropped_frames=3,
        max_drift_magnitude=1.0,
        max_drift_rate=10.0,
        critical=critical,
    )


def test_nominal_stream_and_degraded_recovery() -> None:
    wd = SensorWatchdog(
        specs=[_imu_spec(critical=False)],
        config=WatchdogConfig(degraded_fault_limit=3, recovery_clean_frames=2),
    )

    d1 = wd.ingest(SensorReading("imu", 0.05, 1, 0.1, reference_value=0.0))
    assert d1.state == HealthState.NOMINAL
    assert d1.action == AbortAction.CONTINUE

    # Drop 1 frame -> DEGRADED warning
    d2 = wd.ingest(SensorReading("imu", 0.15, 3, 0.1, reference_value=0.0))
    assert d2.state == HealthState.DEGRADED
    assert d2.action == AbortAction.HOLD_AND_WARN
    assert any(f.kind == FaultKind.DROPPED_FRAME for f in d2.new_faults)

    # Two consecutive clean frames recover to NOMINAL
    d3 = wd.ingest(SensorReading("imu", 0.20, 4, 0.1, reference_value=0.0))
    assert d3.state == HealthState.DEGRADED
    d4 = wd.ingest(SensorReading("imu", 0.25, 5, 0.1, reference_value=0.0))
    assert d4.state == HealthState.NOMINAL
    assert d4.action == AbortAction.CONTINUE


def test_critical_drift_triggers_latched_safe_stop_and_requires_reset() -> None:
    wd = SensorWatchdog(specs=[_imu_spec(critical=True)])
    wd.ingest(SensorReading("imu", 0.05, 1, 0.7, reference_value=0.0))

    # Residual 1.1 > 1.0 (below 2x abort_multiplier) and rate 8.0/s <= 10.0/s -> SAFE_STOP
    d_stop = wd.ingest(SensorReading("imu", 0.10, 2, 1.1, reference_value=0.0))
    assert d_stop.state == HealthState.SAFE_STOP
    assert d_stop.action == AbortAction.CONTROLLED_STOP
    assert d_stop.latched is True
    assert any(f.kind == FaultKind.DRIFT_EXCEEDED for f in d_stop.new_faults)

    # Clean frame (residual 0.8 <= 1.0, rate 6.0/s <= 10.0/s) cannot clear a latched SAFE_STOP
    d_still = wd.ingest(SensorReading("imu", 0.15, 3, 0.8, reference_value=0.0))
    assert d_still.new_faults == []
    assert d_still.state == HealthState.SAFE_STOP
    assert d_still.latched is True

    # Explicit operator reset clears the latch
    d_reset = wd.acknowledge_and_reset(0.20)
    assert d_reset.state == HealthState.NOMINAL
    assert d_reset.latched is False


def test_stale_telemetry_heartbeat_escalates_to_abort() -> None:
    wd = SensorWatchdog(specs=[_imu_spec(critical=True)])
    wd.ingest(SensorReading("imu", 0.05, 1, 0.0, reference_value=0.0))

    # Age = 0.40s >= 2.0 * 0.15s -> IMMEDIATE_ABORT
    d_abort = wd.check_staleness(0.45)
    assert d_abort.state == HealthState.ABORTED
    assert d_abort.action == AbortAction.IMMEDIATE_ABORT
    assert d_abort.latched is True
    assert d_abort.new_faults[0].kind == FaultKind.STALE_TELEMETRY


def test_invalid_reading_and_non_monotonic_time_abort() -> None:
    wd = SensorWatchdog(specs=[_imu_spec(critical=True)])
    wd.ingest(SensorReading("imu", 0.10, 1, 0.0, reference_value=0.0))

    # Non-monotonic timestamp triggers immediate ABORT on critical sensor
    d_time = wd.ingest(SensorReading("imu", 0.09, 2, 0.0, reference_value=0.0))
    assert d_time.state == HealthState.ABORTED
    assert d_time.new_faults[0].kind == FaultKind.NON_MONOTONIC_TIME

    # Separate watchdog for NaN reading
    wd_nan = SensorWatchdog(specs=[_imu_spec(critical=True)])
    d_nan = wd_nan.ingest(SensorReading("imu", 0.05, 1, math.nan))
    assert d_nan.state == HealthState.ABORTED
    assert d_nan.new_faults[0].kind == FaultKind.INVALID_READING


def test_spec_validation_rejects_bad_parameters() -> None:
    with pytest.raises(ValueError):
        SensorSpec("", 0.05, 0.15, 2, 1.0, 5.0)
    with pytest.raises(ValueError):
        SensorSpec("imu", 0.10, 0.05, 2, 1.0, 5.0)
    with pytest.raises(ValueError):
        SensorWatchdog(specs=[])


def test_cli_demo_and_scenario_file(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    assert __version__ == "0.1.0"

    exit_code = cli_main(["--demo"])
    assert exit_code == 0
    demo_out = json.loads(capsys.readouterr().out)
    assert demo_out["final_snapshot"]["state"] == "ABORTED"
    assert demo_out["final_snapshot"]["latched"] is True
    assert len(demo_out["fault_history"]) >= 3

    scenario_path = tmp_path / "scenario.json"
    scenario_path.write_text(
        json.dumps(
            {
                "specs": [_imu_spec(critical=True).to_dict()],
                "readings": [
                    {"sensor_id": "imu", "timestamp_s": 0.05, "sequence_id": 1, "value": 0.0, "reference_value": 0.0},
                    {"sensor_id": "imu", "timestamp_s": 0.10, "sequence_id": 2, "value": 0.05, "reference_value": 0.0},
                ],
                "check_times": [0.12],
            }
        ),
        encoding="utf-8",
    )

    exit_code_file = cli_main(["--scenario", str(scenario_path)])
    assert exit_code_file == 0
    file_out = json.loads(capsys.readouterr().out)
    assert file_out["final_snapshot"]["state"] == "NOMINAL"
    assert file_out["final_snapshot"]["total_faults"] == 0


def test_multi_sensor_voter_isolates_outliers_stale_and_quorum_loss() -> None:
    voter = MultiSensorVoter(tolerance=0.5, min_quorum=2, max_age_s=0.1, strategy="trimmed_mean")

    # 3 agreeing channels + 1 Byzantine spike + 1 stale channel + 1 NaN channel
    res = voter.vote(
        [
            ChannelSample("s1", 1.00, 10.0),
            ChannelSample("s2", 1.00, 10.1),
            ChannelSample("s3", 1.00, 9.9),
            ChannelSample("s4", 1.00, 25.0),
            ChannelSample("s5", 0.50, 10.0),
            ChannelSample("s6", 1.00, math.nan),
        ],
        now_s=1.00,
    )
    assert res.quorum_met is True
    assert res.consensus_value == pytest.approx(10.0, abs=1e-6)
    assert res.inliers == ("s1", "s2", "s3")
    assert set(res.outliers) == {"s4", "s6"}
    assert res.stale_channels == ("s5",)

    # Adversarial split-brain: all 3 channels diverge beyond tolerance -> quorum lost
    res_split = voter.vote(
        [
            ChannelSample("s1", 1.10, 0.0),
            ChannelSample("s2", 1.10, 5.0),
            ChannelSample("s3", 1.10, 10.0),
        ],
        now_s=1.10,
    )
    assert res_split.quorum_met is False
    assert res_split.consensus_value is None


def test_innovation_monitor_detects_spike_and_slow_cusum_bias() -> None:
    monitor = InnovationResidualMonitor(
        innovation_variance=0.25,  # std = 0.5
        nis_threshold=9.0,  # |r| > 1.5 triggers NIS
        cusum_drift=0.25,
        cusum_threshold=2.5,
    )

    # Subtle persistent bias (+0.6 -> normalized +1.2, below NIS=9.0) caught by CUSUM
    alarms = []
    for k in range(1, 6):
        st = monitor.update("gyro", k * 0.05, measured=0.6, predicted=0.0)
        alarms.append(st.alarm)
    assert alarms[0] is False
    assert alarms[-1] is True

    # Instant large spike triggers NIS immediately on a clean channel
    st_spike = monitor.update("accel", 0.10, measured=2.5, predicted=0.0)
    assert st_spike.alarm is True
    assert st_spike.nis > 9.0

    # Adversarial NaN input raises alarm without crashing
    st_nan = monitor.update("accel", 0.15, measured=math.nan, predicted=0.0)
    assert st_nan.alarm is True
    assert math.isinf(st_nan.nis)


def test_degraded_mode_transitions_and_black_box_freeze_on_safe_stop() -> None:
    voter = MultiSensorVoter(tolerance=0.4, min_quorum=2)
    monitor = InnovationResidualMonitor(innovation_variance=0.04, nis_threshold=9.0, cusum_threshold=5.0)
    controller = DegradedModeController(
        ModePolicy(
            nominal_speed_scale=1.0,
            slow_speed_scale=0.35,
            safe_stop_speed_scale=0.0,
            slow_entry_faults=1,
            safe_stop_faults=4,
            recovery_clean_ticks=2,
        )
    )
    black_box = BlackBoxRingBuffer(capacity=4, post_trigger_frames=1)
    supervisor = RedundantSafetySupervisor(
        voter=voter,
        innovation_monitor=monitor,
        mode_controller=controller,
        black_box=black_box,
        freeze_on_safe_stop=True,
    )

    # 1. Nominal tick
    s1 = supervisor.step(
        [ChannelSample("a", 0.1, 1.0), ChannelSample("b", 0.1, 1.02), ChannelSample("c", 0.1, 0.99)],
        predicted_value=1.0,
    )
    assert s1.mode == OperatingMode.NOMINAL
    assert s1.speed_scale == pytest.approx(1.0)

    # 2. Single outlier -> NOMINAL -> SLOW
    s2 = supervisor.step(
        [ChannelSample("a", 0.2, 1.0), ChannelSample("b", 0.2, 1.01), ChannelSample("c", 0.2, 3.0)],
        predicted_value=1.0,
    )
    assert s2.mode == OperatingMode.SLOW
    assert s2.speed_scale == pytest.approx(0.35)
    assert s2.transition is not None
    assert s2.transition.from_mode == OperatingMode.NOMINAL
    assert s2.transition.to_mode == OperatingMode.SLOW

    # 3. Two clean ticks recover SLOW -> NOMINAL
    supervisor.step(
        [ChannelSample("a", 0.3, 1.0), ChannelSample("b", 0.3, 1.0), ChannelSample("c", 0.3, 1.0)],
        predicted_value=1.0,
    )
    s4 = supervisor.step(
        [ChannelSample("a", 0.4, 1.0), ChannelSample("b", 0.4, 1.0), ChannelSample("c", 0.4, 1.0)],
        predicted_value=1.0,
    )
    assert s4.mode == OperatingMode.NOMINAL

    # 4. Quorum loss -> latched SAFE_STOP; black box captures 1 post-trigger frame then freezes
    s5 = supervisor.step(
        [ChannelSample("a", 0.5, 0.0), ChannelSample("b", 0.5, 4.0), ChannelSample("c", 0.5, 8.0)],
        predicted_value=1.0,
    )
    assert s5.mode == OperatingMode.SAFE_STOP
    assert s5.speed_scale == pytest.approx(0.0)
    assert controller.is_latched is True
    assert black_box.is_frozen is False  # 1 post-trigger frame remaining

    s6 = supervisor.step(
        [ChannelSample("a", 0.6, 1.0), ChannelSample("b", 0.6, 1.0), ChannelSample("c", 0.6, 1.0)],
        predicted_value=1.0,
    )
    assert s6.mode == OperatingMode.SAFE_STOP  # Remains latched despite clean sensors
    assert s6.recorded_in_black_box is True
    assert black_box.is_frozen is True

    # Further ticks are dropped by frozen black box to preserve incident window
    s7 = supervisor.step(
        [ChannelSample("a", 0.7, 1.0), ChannelSample("b", 0.7, 1.0), ChannelSample("c", 0.7, 1.0)],
        predicted_value=1.0,
    )
    assert s7.recorded_in_black_box is False
    assert black_box.dropped_when_frozen == 1
    assert len(black_box) == 4
    exported = json.loads(black_box.export_json())
    assert exported["summary"]["frozen"] is True
    assert len(exported["frames"]) == 4


def test_cli_bench_outputs_deterministic_json_receipts(capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = cli_main(["--bench"])
    assert exit_code == 0
    bench_out = json.loads(capsys.readouterr().out)
    assert bench_out["benchmark"] == "sensor_fault_abort_redundant_supervisor"
    assert bench_out["ticks"] == 1000
    assert bench_out["channels"] == 5
    assert bench_out["final_mode"] == "SAFE_STOP"
    assert bench_out["black_box"]["frozen"] is True
    assert bench_out["outliers_detected"] >= 1
    assert bench_out["innovation_alarms"] >= 1
    assert bench_out["elapsed_ms"] <= 200.0
    assert bench_out["within_200ms_budget"] is True
    modes_visited = [t["to_mode"] for t in bench_out["mode_transitions"]]
    assert modes_visited == ["SLOW", "NOMINAL", "SAFE_STOP"]
