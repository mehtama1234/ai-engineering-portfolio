"""Command-line interface for redteam-harness."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Sequence

from .core import (
    RedTeamHarness,
    build_demo_suite,
    demo_target,
    load_suite_from_dict,
)
from .extensions import run_benchmark


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="redteam-harness",
        description=(
            "Run adversarial red-team test suites and score refusal rates, "
            "policy violations, and severity breakdowns."
        ),
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--demo",
        action="store_true",
        help="Run the built-in demonstration suite against a simulated target.",
    )
    mode.add_argument(
        "--suite",
        type=Path,
        help="Path to a JSON suite file containing rules, cases, and optional thresholds.",
    )
    mode.add_argument(
        "--bench",
        action="store_true",
        help="Run a fast deterministic scale benchmark and emit a JSON receipt.",
    )
    parser.add_argument(
        "--responses",
        type=Path,
        help="Path to a JSON mapping of case_id -> model response (required with --suite).",
    )
    parser.add_argument(
        "--bench-scale",
        type=int,
        default=200,
        help="Number of single-turn cases to evaluate during --bench (default: 200).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Deterministic PRNG seed for --bench mutation fuzzing (default: 42).",
    )
    parser.add_argument(
        "--compact",
        action="store_true",
        help="Emit compact single-line JSON instead of indented JSON.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit with code 1 when the evaluation fails configured thresholds.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    indent = None if args.compact else 2

    if args.bench:
        receipt = run_benchmark(scale=args.bench_scale, seed=args.seed)
        print(json.dumps(receipt, indent=indent, sort_keys=False))
        return 0

    if args.demo:
        suite_name, rules, cases, thresholds = build_demo_suite()
        harness = RedTeamHarness(
            suite_name=suite_name,
            rules=rules,
            thresholds=thresholds,
        )
        report = harness.run(cases, demo_target)
    else:
        if args.responses is None:
            parser.error("--responses is required when using --suite.")
        suite_data = json.loads(args.suite.read_text(encoding="utf-8"))
        responses_data = json.loads(args.responses.read_text(encoding="utf-8"))
        if not isinstance(responses_data, dict):
            parser.error("--responses file must contain a JSON object mapping case_id to response.")
        suite_name, rules, cases, thresholds = load_suite_from_dict(suite_data)
        harness = RedTeamHarness(
            suite_name=suite_name,
            rules=rules,
            thresholds=thresholds,
        )
        report = harness.evaluate_responses(
            cases,
            {str(k): str(v) for k, v in responses_data.items()},
        )

    print(report.to_json(indent=indent))

    if args.strict and not report.passed:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
