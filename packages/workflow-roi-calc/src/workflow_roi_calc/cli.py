"""Command-line interface for workflow-roi-calc."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from .core import (
    demo_scenario,
    evaluate_workflow_roi,
    run_sensitivity_grid,
    scenario_from_dict,
)
from .extensions import (
    run_benchmark,
    run_monte_carlo_sensitivity,
)


def _parse_float_list(raw: str) -> list[float]:
    values = [part.strip() for part in raw.split(",") if part.strip()]
    if not values:
        raise argparse.ArgumentTypeError("must provide at least one numeric value")
    try:
        return [float(v) for v in values]
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"invalid float list: {raw}") from exc


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="workflow-roi-calc",
        description="Baseline-vs-assisted workflow economics calculator.",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run the built-in claims triage demo scenario and print JSON output.",
    )
    parser.add_argument(
        "--input",
        type=Path,
        help="Path to a JSON file defining a WorkflowScenario.",
    )
    parser.add_argument(
        "--no-schedule",
        action="store_true",
        help="Omit the month-by-month cashflow schedule from JSON output.",
    )
    parser.add_argument(
        "--sensitivity",
        action="store_true",
        help="Include a sensitivity grid over assisted rework rates and target adoption rates.",
    )
    parser.add_argument(
        "--monte-carlo",
        action="store_true",
        help="Include seeded Monte Carlo P10/P50/P90 NPV and payback sensitivity analysis.",
    )
    parser.add_argument(
        "--trials",
        type=int,
        default=1000,
        help="Number of Monte Carlo trials for --monte-carlo or --bench (default: 1000).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Deterministic PRNG seed for --monte-carlo or --bench (default: 42).",
    )
    parser.add_argument(
        "--bench",
        action="store_true",
        help="Run a deterministic multi-scenario Monte Carlo benchmark and print JSON receipts.",
    )
    parser.add_argument(
        "--rework-rates",
        type=_parse_float_list,
        default=[0.10, 0.20, 0.30],
        help="Comma-separated assisted rework rates for sensitivity mode (default: 0.10,0.20,0.30).",
    )
    parser.add_argument(
        "--adoption-targets",
        type=_parse_float_list,
        default=[0.40, 0.65, 0.85],
        help="Comma-separated target adoption rates for sensitivity mode (default: 0.40,0.65,0.85).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.bench:
        try:
            receipt = run_benchmark(trials=args.trials, seed=args.seed)
        except ValueError as exc:
            print(json.dumps({"error": str(exc)}, indent=2), file=sys.stderr)
            return 1
        print(json.dumps(receipt, indent=2))
        return 0

    if not args.demo and args.input is None:
        parser.error("specify --demo, --input <scenario.json>, or --bench")

    try:
        if args.input is not None:
            raw = json.loads(args.input.read_text(encoding="utf-8"))
            scenario = scenario_from_dict(raw)
        else:
            scenario = demo_scenario()

        report = evaluate_workflow_roi(scenario)
        output = report.to_dict(include_schedule=not args.no_schedule)
        if args.sensitivity:
            output["sensitivity_grid"] = run_sensitivity_grid(
                scenario,
                rework_rates=args.rework_rates,
                adoption_targets=args.adoption_targets,
            )
        if args.monte_carlo:
            mc_report = run_monte_carlo_sensitivity(
                scenario,
                trials=args.trials,
                seed=args.seed,
            )
            output["monte_carlo"] = mc_report.to_dict()
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(json.dumps({"error": str(exc)}, indent=2), file=sys.stderr)
        return 1

    print(json.dumps(output, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
