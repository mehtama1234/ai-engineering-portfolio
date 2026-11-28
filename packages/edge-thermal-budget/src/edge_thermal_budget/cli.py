"""Command-line interface for edge-thermal-budget."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

from .core import (
    AcceleratorSpec,
    ThermalProfile,
    WorkloadStage,
    build_demo_scenario,
    recommend_max_hz_scale,
    simulate_thermal_budget,
)
from .extensions import run_benchmark


def _load_scenario_json(path: Path) -> tuple[AcceleratorSpec, ThermalProfile, list[WorkloadStage]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    accelerator = AcceleratorSpec(**data["accelerator"])
    thermal = ThermalProfile(**data["thermal"])
    stages = [WorkloadStage(**item) for item in data["stages"]]
    return accelerator, thermal, stages


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="edge-thermal-budget",
        description="Edge-AI power, thermal throttling, and latency budget planner.",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run the built-in autonomous mobile robot edge-AI thermal budget scenario.",
    )
    parser.add_argument(
        "--bench",
        action="store_true",
        help="Run the deterministic RC thermal-network and FPS-envelope benchmark and emit JSON receipts.",
    )
    parser.add_argument(
        "--scenario",
        type=Path,
        default=None,
        help="Path to a JSON file defining accelerator, thermal, and stages.",
    )
    parser.add_argument(
        "--duration-s",
        type=float,
        default=300.0,
        help="Simulation duration in seconds (default: 300.0).",
    )
    parser.add_argument(
        "--dt-s",
        type=float,
        default=1.0,
        help="Simulation time step in seconds (default: 1.0).",
    )
    parser.add_argument(
        "--sample-every",
        type=int,
        default=30,
        help="Trace sampling interval in steps (default: 30).",
    )
    parser.add_argument(
        "--ambient-c",
        type=float,
        default=None,
        help="Optional override for ambient temperature in Celsius.",
    )
    parser.add_argument(
        "--recommend",
        action="store_true",
        help="Include binary-search recommendation for maximum feasible workload frequency scale.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.bench:
        receipt = run_benchmark()
        print(json.dumps(receipt, indent=2))
        return 0

    if args.scenario is not None:
        accelerator, thermal, stages = _load_scenario_json(args.scenario)
    else:
        accelerator, thermal, stages = build_demo_scenario()

    if args.ambient_c is not None:
        thermal = ThermalProfile(
            ambient_c=args.ambient_c,
            throttle_start_c=thermal.throttle_start_c,
            junction_max_c=thermal.junction_max_c,
            thermal_resistance_c_per_w=thermal.thermal_resistance_c_per_w,
            thermal_capacitance_j_per_c=thermal.thermal_capacitance_j_per_c,
            min_throttle_scale=thermal.min_throttle_scale,
        )

    result = simulate_thermal_budget(
        accelerator=accelerator,
        thermal=thermal,
        stages=stages,
        duration_s=args.duration_s,
        dt_s=args.dt_s,
        sample_every=args.sample_every,
    )

    payload: dict[str, Any] = result.to_dict()
    if args.recommend:
        payload["recommendation"] = recommend_max_hz_scale(
            accelerator=accelerator,
            thermal=thermal,
            stages=stages,
            duration_s=args.duration_s,
            dt_s=args.dt_s,
        )

    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
