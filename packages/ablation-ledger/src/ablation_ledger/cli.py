"""Command-line interface for ablation-ledger."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from .core import AblationLedger, BudgetSpec, RunRecord
from .extensions import apply_holm_bonferroni, render_ablation_table, run_benchmark


def build_demo_ledger() -> AblationLedger:
    """Build a deterministic demonstration ledger showcasing promote, budget-fail, and seed-fail cases."""
    ledger = AblationLedger(
        experiment_id="demo-kv-cache-ablation",
        baseline="baseline",
        metric_name="exact_match",
        higher_is_better=True,
        alpha=0.05,
        budget_tolerance=0.05,
        min_seeds=4,
        bootstrap_samples=1000,
        bootstrap_seed=42,
    )

    seeds = [101, 202, 303, 404]
    baseline_scores = [0.710, 0.715, 0.708, 0.712]
    for seed, score in zip(seeds, baseline_scores):
        ledger.record(
            RunRecord(
                variant="baseline",
                seed=seed,
                metric=score,
                budget=BudgetSpec(compute_units=100.0, wall_clock_seconds=600.0, token_budget=500_000),
                config_hash="base-v1",
            )
        )

    # Variant 1: genuine matched-budget gain -> PROMOTE
    matched_scores = [0.736, 0.742, 0.733, 0.739]
    for seed, score in zip(seeds, matched_scores):
        ledger.record(
            RunRecord(
                variant="pruned-kv-matched",
                seed=seed,
                metric=score,
                budget=BudgetSpec(compute_units=102.0, wall_clock_seconds=610.0, token_budget=500_000),
                config_hash="pruned-v1",
            )
        )

    # Variant 2: higher score but 25% extra compute -> REJECT_BUDGET
    overbudget_scores = [0.750, 0.755, 0.749, 0.753]
    for seed, score in zip(seeds, overbudget_scores):
        ledger.record(
            RunRecord(
                variant="overbudget-wide",
                seed=seed,
                metric=score,
                budget=BudgetSpec(compute_units=125.0, wall_clock_seconds=740.0, token_budget=500_000),
                config_hash="wide-v1",
            )
        )

    # Variant 3: missing seed 404 -> REJECT_SEEDS
    for seed, score in zip(seeds[:3], [0.730, 0.732, 0.728]):
        ledger.record(
            RunRecord(
                variant="incomplete-seeds",
                seed=seed,
                metric=score,
                budget=BudgetSpec(compute_units=100.0, wall_clock_seconds=600.0, token_budget=500_000),
                config_hash="inc-v1",
            )
        )

    return ledger


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ablation-ledger",
        description="Audit ablation experiments for budget parity, paired seeds, and statistical significance.",
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--demo",
        action="store_true",
        help="Run a built-in deterministic ablation audit and emit JSON.",
    )
    group.add_argument(
        "--input",
        type=Path,
        help="Path to a JSON ledger file to audit.",
    )
    group.add_argument(
        "--bench",
        action="store_true",
        help="Run a fast deterministic scale benchmark and emit JSON receipts.",
    )
    parser.add_argument(
        "--format",
        choices=("json", "markdown", "latex"),
        default="json",
        help="Output format for --demo/--input reports (default: json).",
    )
    parser.add_argument(
        "--holm",
        action="store_true",
        help="Apply Holm-Bonferroni multiple-comparison correction to --demo/--input reports.",
    )
    parser.add_argument(
        "--indent",
        type=int,
        default=2,
        help="JSON indentation level (default: 2).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.bench:
        receipt = run_benchmark()
        print(json.dumps(receipt, indent=args.indent, allow_nan=False))
        return 0

    if args.demo:
        ledger = build_demo_ledger()
    else:
        raw = json.loads(args.input.read_text(encoding="utf-8"))
        ledger = AblationLedger.from_dict(raw)

    report = ledger.evaluate()
    holm = apply_holm_bonferroni(report) if args.holm else None

    if args.format == "json":
        payload = report.to_dict()
        if holm is not None:
            payload["holm_bonferroni"] = holm.to_dict()
        print(json.dumps(payload, indent=args.indent, allow_nan=False))
    else:
        print(render_ablation_table(report, fmt=args.format, holm=holm))
    return 0


if __name__ == "__main__":
    sys.exit(main())
