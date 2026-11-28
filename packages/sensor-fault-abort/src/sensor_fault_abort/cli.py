"""Command-line interface for sensor-fault-abort."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .core import SensorReading, SensorSpec, WatchdogConfig, run_simulation
from .extensions import run_benchmark


def _demo_scenario() -> dict[str, Any]:
    """Run a built-in multi-sensor scenario showing dropped frames, drift, and stale abort."""
    specs = [
        SensorSpec(
            sensor_id="imu_pitch",
            expected_period_s=0.05,
            max_stale_s=0.15,
            max_dropped_frames=3,
            max_drift_magnitude=1.5,
            max_drift_rate=10.0,
            critical=True,
        ),
        SensorSpec(
            sensor_id="aux_temp",
            expected_period_s=0.10,
            max_stale_s=0.35,
            max_dropped_frames=2,
            max_drift_magnitude=5.0,
            max_drift_rate=20.0,
            critical=False,
        ),
    ]
    readings = [
        SensorReading("imu_pitch", 0.05, 1, 0.10, reference_value=0.0),
        SensorReading("aux_temp", 0.10, 1, 25.0, reference_value=25.0),
        SensorReading("imu_pitch", 0.10, 2, 0.15, reference_value=0.0),
        # Single dropped frame on aux_temp -> DEGRADED warning
        SensorReading("aux_temp", 0.30, 3, 25.4, reference_value=25.0),
        # Drift spike on critical imu_pitch -> SAFE_STOP
        SensorReading("imu_pitch", 0.15, 3, 2.10, reference_value=0.0),
    ]
    # Periodic check at t=0.50s detects severe staleness on imu_pitch -> ABORTED
    return run_simulation(
        specs=specs,
        readings=readings,
        config=WatchdogConfig(degraded_fault_limit=2, recovery_clean_frames=3),
        check_times=[0.50],
        start_time_s=0.0,
    )


def _load_scenario_file(path: Path) -> dict[str, Any]:
    """Load a JSON scenario file containing specs, readings, and optional check_times."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    specs = [SensorSpec(**item) for item in raw["specs"]]
    readings = [SensorReading(**item) for item in raw["readings"]]
    config = WatchdogConfig(**raw["config"]) if "config" in raw else None
    check_times = raw.get("check_times", [])
    start_time_s = raw.get("start_time_s", 0.0)
    return run_simulation(
        specs=specs,
        readings=readings,
        config=config,
        check_times=check_times,
        start_time_s=start_time_s,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sensor-fault-abort",
        description="Real-time sensor-health watchdog and safe-abort state machine.",
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--demo",
        action="store_true",
        help="Run the built-in multi-sensor fault and safe-abort demonstration.",
    )
    group.add_argument(
        "--scenario",
        type=Path,
        help="Path to a JSON scenario file with specs, readings, and optional check_times.",
    )
    group.add_argument(
        "--bench",
        action="store_true",
        help="Run a deterministic multi-sensor voting, degraded-mode, and black-box benchmark.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.demo:
        result = _demo_scenario()
    elif args.bench:
        result = run_benchmark()
    else:
        result = _load_scenario_file(args.scenario)

    sys.stdout.write(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
