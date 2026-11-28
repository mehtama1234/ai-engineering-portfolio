"""Command-line interface for pref-pair-auditor."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Sequence

from .core import (
    AuditConfig,
    audit_preference_pairs,
    build_demo_dataset,
    load_pairs_from_file,
)
from .extensions import run_benchmark


def build_parser() -> argparse.ArgumentParser:
    """Create the argument parser for pref-pair-auditor."""
    parser = argparse.ArgumentParser(
        prog="pref-pair-auditor",
        description="Audit human and synthetic preference pairs for length bias, label flips, ties, transitivity violations, and annotator disagreement.",
    )
    source_group = parser.add_mutually_exclusive_group(required=True)
    source_group.add_argument(
        "--demo",
        action="store_true",
        help="Run the auditor on a built-in mixed human/synthetic demo dataset.",
    )
    source_group.add_argument(
        "--input",
        type=str,
        help="Path to a .jsonl or .json file of preference pair records.",
    )
    source_group.add_argument(
        "--bench",
        action="store_true",
        help="Run a fast deterministic stress benchmark across auditing, transitivity, confusion matrix, and de-biased sampling.",
    )
    parser.add_argument(
        "--bench-pairs",
        type=int,
        default=1000,
        help="Number of synthetic preference pairs to generate for --bench (default: 1000).",
    )
    parser.add_argument(
        "--bias-threshold",
        type=float,
        default=0.10,
        help="Minimum deviation from 0.50 longer-chosen rate to flag length bias (default: 0.10).",
    )
    parser.add_argument(
        "--alpha",
        type=float,
        default=0.05,
        help="Two-sided p-value threshold for length bias significance (default: 0.05).",
    )
    parser.add_argument(
        "--max-tie-rate",
        type=float,
        default=0.15,
        help="Maximum allowed tie/degenerate pair fraction before flagging (default: 0.15).",
    )
    parser.add_argument(
        "--max-flip-rate",
        type=float,
        default=0.05,
        help="Maximum allowed label flip group fraction before flagging (default: 0.05).",
    )
    parser.add_argument(
        "--min-agreement",
        type=float,
        default=0.70,
        help="Minimum raw inter-annotator agreement rate before flagging (default: 0.70).",
    )
    parser.add_argument(
        "--fail-on-warnings",
        action="store_true",
        help="Exit with code 2 when any audit check is flagged.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point returning process exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.bench:
        try:
            receipt = run_benchmark(num_pairs=args.bench_pairs)
        except ValueError as exc:
            print(json.dumps({"error": str(exc)}, indent=2), file=sys.stderr)
            return 1
        print(json.dumps(receipt, indent=2, sort_keys=True))
        return 0

    try:
        config = AuditConfig(
            length_bias_threshold=args.bias_threshold,
            p_value_alpha=args.alpha,
            max_tie_rate=args.max_tie_rate,
            max_flip_rate=args.max_flip_rate,
            min_agreement_rate=args.min_agreement,
        )
        pairs = build_demo_dataset() if args.demo else load_pairs_from_file(args.input)
        report = audit_preference_pairs(pairs, config=config)
    except (OSError, ValueError) as exc:
        print(json.dumps({"error": str(exc)}, indent=2), file=sys.stderr)
        return 1

    print(json.dumps(report.to_dict(), indent=2, sort_keys=True))
    if args.fail_on_warnings and not report.passed:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
