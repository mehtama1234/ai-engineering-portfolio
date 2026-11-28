"""Command-line interface for trajectory-scorer."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .core import (
    EndStateSpec,
    ScoringConfig,
    Trajectory,
    build_demo_scenarios,
    score_batch,
    score_trajectory,
)
from .extensions import run_benchmark


def _load_json(path: str) -> Any:
    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(f"Input file not found: {path}")
    return json.loads(file_path.read_text(encoding="utf-8"))


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trajectory-scorer",
        description="Evaluate multi-step agent trajectories on end-state correctness, wasted steps, and recovery behavior.",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run built-in demo scenarios and output structured JSON.",
    )
    parser.add_argument(
        "--bench",
        action="store_true",
        help="Run deterministic scale/stress benchmark across 1,000+ trajectories and print JSON receipts.",
    )
    parser.add_argument(
        "--bench-count",
        type=int,
        default=1050,
        help="Number of trajectories to evaluate in --bench mode (default: 1050).",
    )
    parser.add_argument(
        "--bench-seed",
        type=int,
        default=42,
        help="Deterministic PRNG seed for --bench mode (default: 42).",
    )
    parser.add_argument(
        "--input",
        type=str,
        help="Path to JSON file containing either a single {trajectory, spec} object or a list of them.",
    )
    parser.add_argument(
        "--end-state-weight",
        type=float,
        default=0.50,
        help="Weight for end-state correctness (default: 0.50).",
    )
    parser.add_argument(
        "--efficiency-weight",
        type=float,
        default=0.25,
        help="Weight for step efficiency / waste penalty (default: 0.25).",
    )
    parser.add_argument(
        "--recovery-weight",
        type=float,
        default=0.25,
        help="Weight for error recovery behavior (default: 0.25).",
    )
    parser.add_argument(
        "--repeat-window",
        type=int,
        default=3,
        help="Maximum cycle length for loop detection (default: 3).",
    )
    parser.add_argument(
        "--max-recovery-horizon",
        type=int,
        default=3,
        help="Maximum steps after a failure to count as recovered (default: 3).",
    )
    parser.add_argument(
        "--strict-end-state",
        action="store_true",
        help="Disable partial credit on end-state assertions.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if not args.demo and not args.input and not args.bench:
        parser.error("Specify one of --demo, --bench, or --input <path.json>.")

    try:
        if args.bench:
            result = run_benchmark(num_trajectories=args.bench_count, seed=args.bench_seed)
            print(json.dumps(result, indent=2, sort_keys=True))
            return 0

        config = ScoringConfig(
            end_state_weight=args.end_state_weight,
            efficiency_weight=args.efficiency_weight,
            recovery_weight=args.recovery_weight,
            repeat_window=args.repeat_window,
            max_recovery_horizon=args.max_recovery_horizon,
            partial_end_state_credit=not args.strict_end_state,
        )

        if args.demo:
            scenarios = build_demo_scenarios()
            result = score_batch(scenarios, config=config).to_dict()
        else:
            payload = _load_json(args.input)
            if isinstance(payload, list):
                items = [
                    (Trajectory.from_dict(entry["trajectory"]), EndStateSpec.from_dict(entry["spec"]))
                    for entry in payload
                ]
                result = score_batch(items, config=config).to_dict()
            elif isinstance(payload, dict) and "trajectory" in payload and "spec" in payload:
                traj = Trajectory.from_dict(payload["trajectory"])
                spec = EndStateSpec.from_dict(payload["spec"])
                result = score_trajectory(traj, spec, config=config).to_dict()
            else:
                raise ValueError(
                    "Input JSON must be either {trajectory, spec} or a list of {trajectory, spec} objects."
                )
    except (FileNotFoundError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": str(exc)}, indent=2), file=sys.stderr)
        return 1

    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
