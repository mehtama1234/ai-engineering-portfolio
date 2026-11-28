"""Command-line interface for routing-fallback-sim."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Sequence

from routing_fallback_sim.core import (
    VALID_STRATEGIES,
    ModelRouterSimulator,
    build_demo_scenario,
)
from routing_fallback_sim.extensions import run_benchmark


def build_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="routing-fallback-sim",
        description=(
            "Simulate a multi-tier model router with circuit breakers, "
            "latency SLOs, and cost-aware fallback cascades."
        ),
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run the built-in 3-tier routing demo with mid-run fault injection.",
    )
    parser.add_argument(
        "--bench",
        action="store_true",
        help="Run a fast deterministic scale benchmark comparing baseline vs resilient routing.",
    )
    parser.add_argument(
        "--strategy",
        choices=VALID_STRATEGIES,
        default="slo_balanced",
        help="Routing strategy to evaluate (default: slo_balanced).",
    )
    parser.add_argument(
        "--requests",
        type=int,
        default=60,
        help="Number of requests to simulate in demo mode (default: 60).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Deterministic PRNG seed (default: 42).",
    )
    parser.add_argument(
        "--compare-strategies",
        action="store_true",
        help="Run all routing strategies on the same workload and print a side-by-side JSON report.",
    )
    parser.add_argument(
        "--include-outcomes",
        action="store_true",
        help="Include per-request routing outcomes in JSON output.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point for the routing-fallback-sim CLI."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.requests < 1:
        parser.error("--requests must be >= 1")

    if args.bench:
        bench_requests = args.requests if args.requests != 60 else 800
        receipt = run_benchmark(num_requests=bench_requests, seed=args.seed)
        print(json.dumps(receipt, indent=2))
        return 0

    if args.compare_strategies:
        comparison = {}
        for strategy in VALID_STRATEGIES:
            tiers, policy, faults, requests = build_demo_scenario(
                num_requests=args.requests,
                strategy=strategy,
                seed=args.seed,
            )
            sim = ModelRouterSimulator(
                tiers=tiers,
                policy=policy,
                fault_windows=faults,
                seed=args.seed,
            )
            summary = sim.run(requests)
            comparison[strategy] = summary.to_dict(include_outcomes=args.include_outcomes)
        print(json.dumps({"comparison": comparison}, indent=2))
        return 0

    if not args.demo:
        # Default to demo when no subcommand/flag is given so invocation stays ergonomic.
        args.demo = True

    tiers, policy, faults, requests = build_demo_scenario(
        num_requests=args.requests,
        strategy=args.strategy,
        seed=args.seed,
    )
    sim = ModelRouterSimulator(
        tiers=tiers,
        policy=policy,
        fault_windows=faults,
        seed=args.seed,
    )
    summary = sim.run(requests)
    print(json.dumps(summary.to_dict(include_outcomes=args.include_outcomes), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
