"""Tests for sensor_fault_abort watchdog and CLI."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from sensor_fault_abort import (
    AbortAction,
    FaultKind,
    HealthState,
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
