"""Command-line interface for adoption-rework-sim."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Sequence

from .core import SimulationConfig, run_comparison, sweep_error_rates
from .extensions import (
    analyze_fatigue_drift,
    default_multistage_config,
    detect_explosion_threshold,
    optimize_escalation_routing,
    run_benchmark,
    simulate_multistage_mmc,
)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="adoption-rework-sim",
        description=(
            "Discrete-event queueing and human-review simulator showing when "
            "AI errors create more review work than they save."
        ),
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run a default comparison and error-rate sweep demonstrating the rework trap.",
    )
    parser.add_argument(
        "--bench",
        action="store_true",
        help="Run a fast deterministic scale/stress benchmark (<= 200ms) and print JSON receipts.",
    )
    parser.add_argument(
        "--multistage",
        action="store_true",
        help="Run the 3-stage M/M/c review pipeline with explosion threshold, fatigue drift, and routing.",
    )
    parser.add_argument(
        "--sweep",
        type=str,
        default="",
        help="Comma-separated AI error rates to sweep (e.g. '0.05,0.15,0.30,0.45,0.60').",
    )
    parser.add_argument("--arrival-rate", type=float, default=12.0, help="Tasks per hour.")
    parser.add_argument("--horizon-hours", type=float, default=40.0, help="Simulation horizon in hours.")
    parser.add_argument("--num-humans", type=int, default=4, help="Number of human staff/reviewers.")
    parser.add_argument("--human-exec", type=float, default=18.0, help="Baseline human execution minutes.")
    parser.add_argument("--ai-adoption", type=float, default=0.80, help="Fraction of tasks routed to AI [0,1].")
    parser.add_argument("--ai-review", type=float, default=6.0, help="Human review minutes per AI task.")
    parser.add_argument("--ai-error-rate", type=float, default=0.25, help="AI error probability [0,1].")
    parser.add_argument(
        "--error-detection-rate",
        type=float,
        default=0.85,
        help="Probability a human reviewer catches an AI error [0,1].",
    )
    parser.add_argument("--ai-rework", type=float, default=24.0, help="Human rework minutes for caught AI error.")
    parser.add_argument(
        "--escaped-defect",
        type=float,
        default=45.0,
        help="Downstream remediation minutes for uncaught AI error.",
    )
    parser.add_argument(
        "--induced-demand",
        type=float,
        default=1.0,
        help="Arrival volume multiplier under AI adoption.",
    )
    parser.add_argument("--seed", type=int, default=42, help="Deterministic RNG seed.")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        if args.bench:
            payload = run_benchmark(seed=args.seed)
        elif args.multistage:
            ms_cfg = default_multistage_config(
                arrival_rate_per_hour=args.arrival_rate,
                horizon_hours=args.horizon_hours,
                ai_error_rate=args.ai_error_rate,
                seed=args.seed,
            )
            ms_res = simulate_multistage_mmc(ms_cfg)
            threshold = detect_explosion_threshold(ms_cfg)
            fatigue = analyze_fatigue_drift(ms_cfg)
            routing = optimize_escalation_routing(ms_cfg)
            payload = {
                "mode": "multistage",
                "config": ms_cfg.to_dict(),
                "result": ms_res.to_dict(),
                "explosion_threshold": threshold.to_dict(),
                "fatigue_drift": fatigue.to_dict(),
                "escalation_routing": routing.to_dict(),
            }
        else:
            config = SimulationConfig(
                arrival_rate_per_hour=args.arrival_rate,
                horizon_hours=args.horizon_hours,
                num_humans=args.num_humans,
                human_exec_minutes=args.human_exec,
                ai_adoption_rate=args.ai_adoption,
                ai_review_minutes=args.ai_review,
                ai_error_rate=args.ai_error_rate,
                error_detection_rate=args.error_detection_rate,
                ai_rework_minutes=args.ai_rework,
                escaped_defect_minutes=args.escaped_defect,
                induced_demand_multiplier=args.induced_demand,
                seed=args.seed,
            )
            if args.demo:
                comparison = run_comparison(config)
                sweep = sweep_error_rates(config, [0.05, 0.20, 0.35, 0.50, 0.65])
                payload = {
                    "mode": "demo",
                    "comparison": comparison.to_dict(),
                    "error_rate_sweep": [pt.to_dict() for pt in sweep],
                }
            elif args.sweep:
                rates = [float(item.strip()) for item in args.sweep.split(",") if item.strip()]
                sweep = sweep_error_rates(config, rates)
                payload = {
                    "mode": "sweep",
                    "config": config.to_dict(),
                    "error_rate_sweep": [pt.to_dict() for pt in sweep],
                }
            else:
                comparison = run_comparison(config)
                payload = {
                    "mode": "comparison",
                    "comparison": comparison.to_dict(),
                }
    except ValueError as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2

    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
