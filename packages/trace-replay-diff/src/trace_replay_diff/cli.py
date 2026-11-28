"""Command-line interface for trace-replay-diff."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from .core import (
    DiffThresholds,
    ExecutionTrace,
    build_demo_traces,
    compare_trace_suites,
    compare_traces,
    trace_from_dict,
)


def _load_traces(path: Path) -> list[ExecutionTrace]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(raw, dict):
        return [trace_from_dict(raw)]
    if isinstance(raw, list):
        return [trace_from_dict(item) for item in raw]
    raise ValueError(f"Expected JSON object or list of trace objects in {path}")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trace-replay-diff",
        description="Compare execution traces between two model versions to isolate regressions.",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run a built-in two-task demo comparison and print JSON output.",
    )
    parser.add_argument(
        "--baseline",
        type=Path,
        help="Path to baseline trace or trace-suite JSON file.",
    )
    parser.add_argument(
        "--candidate",
        type=Path,
        help="Path to candidate trace or trace-suite JSON file.",
    )
    parser.add_argument(
        "--latency-ratio",
        type=float,
        default=1.25,
        help="Ratio above which total latency increase is flagged (default: 1.25).",
    )
    parser.add_argument(
        "--latency-ms",
        type=float,
        default=100.0,
        help="Minimum latency increase in ms to flag (default: 100.0).",
    )
    parser.add_argument(
        "--similarity-floor",
        type=float,
        default=0.85,
        help="Output similarity floor below which drift is flagged (default: 0.85).",
    )
    parser.add_argument(
        "--token-ratio",
        type=float,
        default=1.30,
        help="Ratio above which token increase is flagged (default: 1.30).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    thresholds = DiffThresholds(
        latency_regression_ratio=args.latency_ratio,
        latency_regression_ms=args.latency_ms,
        output_similarity_floor=args.similarity_floor,
        token_regression_ratio=args.token_ratio,
    )

    if args.demo:
        baseline_suite, candidate_suite = build_demo_traces()
        report = compare_trace_suites(
            baseline_suite, candidate_suite, thresholds=thresholds
        )
        print(report.to_json())
        return 0

    if not args.baseline or not args.candidate:
        parser.error("Provide --demo or both --baseline and --candidate JSON files.")

    baseline_traces = _load_traces(args.baseline)
    candidate_traces = _load_traces(args.candidate)

    if len(baseline_traces) == 1 and len(candidate_traces) == 1:
        single_report = compare_traces(
            baseline_traces[0], candidate_traces[0], thresholds=thresholds
        )
        print(single_report.to_json())
        return 0

    suite_report = compare_trace_suites(
        baseline_traces, candidate_traces, thresholds=thresholds
    )
    print(suite_report.to_json())
    return 0


if __name__ == "__main__":
    sys.exit(main())
