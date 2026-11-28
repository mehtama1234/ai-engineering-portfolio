"""Command-line interface for triage-abstention-lab."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Sequence

from .core import (
    AbstentionCostConfig,
    TriageCase,
    evaluate_policy,
    generate_demo_dataset,
    optimize_thresholds,
)
from .extensions import run_benchmark


def _load_cases_from_json(path: Path) -> list[TriageCase]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError("Input JSON must be a list of case objects.")
    cases: list[TriageCase] = []
    for item in raw:
        if not isinstance(item, dict):
            raise ValueError("Each case entry must be a JSON object.")
        cases.append(
            TriageCase(
                case_id=str(item["case_id"]),
                score=float(item["score"]),
                label=int(item["label"]),
                fn_weight=float(item.get("fn_weight", 1.0)),
                fp_weight=float(item.get("fp_weight", 1.0)),
            )
        )
    return cases


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="triage-abstention-lab",
        description=(
            "Optimize selective-prediction abstention thresholds trading automated "
            "coverage against false-negative risk."
        ),
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run optimization on a deterministic synthetic triage dataset.",
    )
    parser.add_argument(
        "--bench",
        action="store_true",
        help="Run a fast deterministic scale benchmark (risk-coverage, calibration, fairness, optimization).",
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=None,
        help="Path to a JSON file containing a list of {case_id, score, label} records.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed when generating synthetic datasets (default: 42).",
    )
    parser.add_argument(
        "--n-cases",
        type=int,
        default=None,
        help="Number of synthetic cases (default: 160 for --demo, 1000 for --bench).",
    )
    parser.add_argument(
        "--max-fn-rate",
        type=float,
        default=0.05,
        help="Maximum allowed missed-positive rate (default: 0.05).",
    )
    parser.add_argument(
        "--max-fp-rate",
        type=float,
        default=None,
        help="Optional maximum allowed selective false-positive rate.",
    )
    parser.add_argument(
        "--min-coverage",
        type=float,
        default=0.0,
        help="Minimum required automated coverage in [0.0, 1.0] (default: 0.0).",
    )
    parser.add_argument(
        "--objective",
        choices=("max_coverage", "min_cost"),
        default="max_coverage",
        help="Optimization objective (default: max_coverage).",
    )
    parser.add_argument(
        "--fn-cost",
        type=float,
        default=10.0,
        help="Cost penalty per false negative (default: 10.0).",
    )
    parser.add_argument(
        "--fp-cost",
        type=float,
        default=1.5,
        help="Cost penalty per false positive (default: 1.5).",
    )
    parser.add_argument(
        "--abstention-cost",
        type=float,
        default=1.0,
        help="Cost per abstained case routed to human review (default: 1.0).",
    )
    parser.add_argument(
        "--use-upper-bound",
        action="store_true",
        help="Enforce the Wilson upper confidence bound on missed-positive rate.",
    )
    parser.add_argument(
        "--confidence",
        type=float,
        default=0.95,
        help="Confidence level for Wilson upper bound (default: 0.95).",
    )
    parser.add_argument(
        "--evaluate",
        nargs=2,
        type=float,
        metavar=("LOW", "HIGH"),
        default=None,
        help="Evaluate a specific (low_threshold, high_threshold) pair instead of optimizing.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if not args.bench and not args.demo and args.input is None:
        parser.error("Provide --bench, --demo, or --input <path.json>.")

    try:
        if args.bench:
            bench_cases = 1000 if args.n_cases is None else args.n_cases
            payload = run_benchmark(n_cases=bench_cases, seed=args.seed)
            print(json.dumps(payload, indent=2, sort_keys=True))
            return 0

        demo_cases = 160 if args.n_cases is None else args.n_cases
        cases = (
            generate_demo_dataset(seed=args.seed, n_cases=demo_cases)
            if args.demo
            else _load_cases_from_json(args.input)
        )
        cost_config = AbstentionCostConfig(
            fn_cost=args.fn_cost,
            fp_cost=args.fp_cost,
            abstention_cost=args.abstention_cost,
        )

        if args.evaluate is not None:
            low_t, high_t = args.evaluate
            metrics = evaluate_policy(
                cases,
                low_threshold=low_t,
                high_threshold=high_t,
                cost_config=cost_config,
                confidence=args.confidence,
            )
            payload = {"mode": "evaluate", "metrics": metrics.to_dict()}
        else:
            result = optimize_thresholds(
                cases,
                max_missed_positive_rate=args.max_fn_rate,
                max_fp_rate=args.max_fp_rate,
                min_coverage=args.min_coverage,
                objective=args.objective,
                cost_config=cost_config,
                confidence=args.confidence,
                use_upper_bound=args.use_upper_bound,
            )
            payload = {"mode": "optimize", "result": result.to_dict()}

        print(json.dumps(payload, indent=2, sort_keys=True))
        return 0
    except (ValueError, KeyError, OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
