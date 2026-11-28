"""Command-line interface for serving-cost-model."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Sequence

from serving_cost_model.core import (
    GpuClusterSpec,
    PricingComparison,
    TrafficProfile,
    calculate_unit_economics,
    default_demo_scenario,
    sweep_traffic_levels,
)
from serving_cost_model.extensions import (
    analyze_prefix_cache_sensitivity,
    compute_break_even_frontier,
    run_benchmark,
    simulate_diurnal_24h,
)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="serving-cost-model",
        description=(
            "Unit-economics calculator for GPU utilization, $/1M tokens, "
            "autoscaling headroom, and break-even traffic."
        ),
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run the built-in 4x H100-80GB inference serving demo scenario.",
    )
    parser.add_argument("--gpu-type", default="H100-80GB", help="GPU model label.")
    parser.add_argument("--gpus-per-replica", type=int, default=4, help="GPUs per model replica.")
    parser.add_argument(
        "--hourly-gpu-cost", type=float, default=3.20, help="Cost per GPU-hour in USD."
    )
    parser.add_argument(
        "--decode-tps",
        type=float,
        default=1800.0,
        help="Sustained decode tokens/sec per replica.",
    )
    parser.add_argument(
        "--prefill-tps",
        type=float,
        default=14000.0,
        help="Sustained prefill tokens/sec per replica.",
    )
    parser.add_argument(
        "--fixed-overhead-hourly",
        type=float,
        default=1.50,
        help="Fixed hourly non-GPU infrastructure overhead in USD.",
    )
    parser.add_argument(
        "--cold-start-sec",
        type=float,
        default=90.0,
        help="Replica cold-start duration in seconds.",
    )
    parser.add_argument("--avg-rps", type=float, default=12.0, help="Average requests per second.")
    parser.add_argument(
        "--peak-to-avg", type=float, default=2.5, help="Peak-to-average traffic ratio (>= 1.0)."
    )
    parser.add_argument(
        "--input-tokens", type=float, default=1200.0, help="Average input tokens per request."
    )
    parser.add_argument(
        "--output-tokens", type=float, default=300.0, help="Average output tokens per request."
    )
    parser.add_argument(
        "--target-utilization",
        type=float,
        default=0.70,
        help="Target GPU utilization ceiling before scaling (0, 1].",
    )
    parser.add_argument(
        "--min-replicas", type=int, default=2, help="Minimum warm replicas for availability."
    )
    parser.add_argument(
        "--headroom-buffer",
        type=float,
        default=0.15,
        help="Extra headroom buffer ratio above SLO capacity.",
    )
    parser.add_argument(
        "--autoscale-efficiency",
        type=float,
        default=0.65,
        help="How closely autoscaling tracks diurnal troughs [0, 1].",
    )
    parser.add_argument(
        "--api-input-per-1m",
        type=float,
        default=1.50,
        help="External API price per 1M input tokens in USD.",
    )
    parser.add_argument(
        "--api-output-per-1m",
        type=float,
        default=4.50,
        help="External API price per 1M output tokens in USD.",
    )
    parser.add_argument(
        "--selling-price-per-1m",
        type=float,
        default=None,
        help="Optional blended selling price per 1M tokens in USD for gross margin.",
    )
    parser.add_argument(
        "--sweep",
        type=str,
        default=None,
        help="Comma-separated list of average RPS values to sweep (e.g. '2,5,12,25').",
    )
    parser.add_argument(
        "--diurnal",
        action="store_true",
        help="Run the 24-hour diurnal traffic simulation and print hourly + summary JSON.",
    )
    parser.add_argument(
        "--scale-down-lag",
        type=int,
        default=1,
        help="Scale-down stabilization lag in hours for --diurnal (0..23).",
    )
    parser.add_argument(
        "--frontier",
        action="store_true",
        help="Compute reserved vs spot vs serverless break-even frontier JSON.",
    )
    parser.add_argument(
        "--prefix-cache",
        action="store_true",
        help="Run prefix-cache hit-rate sensitivity sweep on $/1M tokens.",
    )
    parser.add_argument(
        "--bench",
        action="store_true",
        help="Run deterministic scale/stress benchmark (<= 200ms) and print JSON receipts.",
    )
    parser.add_argument(
        "--bench-scenarios",
        type=int,
        default=40,
        help="Number of scenarios to execute in --bench mode.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        if args.bench:
            payload: object = run_benchmark(scenarios=args.bench_scenarios)
            print(json.dumps(payload, indent=2, sort_keys=True))
            return 0

        if args.demo:
            cluster, traffic, pricing = default_demo_scenario()
        else:
            cluster = GpuClusterSpec(
                gpu_type=args.gpu_type,
                gpus_per_replica=args.gpus_per_replica,
                hourly_gpu_cost_usd=args.hourly_gpu_cost,
                decode_tokens_per_sec_per_replica=args.decode_tps,
                prefill_tokens_per_sec_per_replica=args.prefill_tps,
                fixed_overhead_usd_per_hour=args.fixed_overhead_hourly,
                cold_start_seconds=args.cold_start_sec,
            )
            traffic = TrafficProfile(
                avg_requests_per_sec=args.avg_rps,
                peak_to_avg_ratio=args.peak_to_avg,
                avg_input_tokens=args.input_tokens,
                avg_output_tokens=args.output_tokens,
                target_utilization=args.target_utilization,
                min_replicas=args.min_replicas,
                headroom_buffer_ratio=args.headroom_buffer,
                autoscale_efficiency=args.autoscale_efficiency,
            )
            pricing = PricingComparison(
                api_input_usd_per_1m=args.api_input_per_1m,
                api_output_usd_per_1m=args.api_output_per_1m,
                selling_price_usd_per_1m_blended=args.selling_price_per_1m,
            )

        if args.diurnal:
            diurnal_report = simulate_diurnal_24h(
                cluster,
                traffic,
                scale_down_lag_hours=args.scale_down_lag,
            )
            payload = {"mode": "diurnal", "report": diurnal_report.to_dict()}
        elif args.frontier:
            rps_grid = (
                [float(item.strip()) for item in args.sweep.split(",") if item.strip()]
                if args.sweep
                else None
            )
            frontier_report = compute_break_even_frontier(
                cluster, traffic, pricing, rps_grid=rps_grid
            )
            payload = {"mode": "frontier", "report": frontier_report.to_dict()}
        elif args.prefix_cache:
            pc_report = analyze_prefix_cache_sensitivity(
                cluster, traffic, pricing=pricing
            )
            payload = {"mode": "prefix_cache", "report": pc_report.to_dict()}
        elif args.sweep:
            rps_values = [float(item.strip()) for item in args.sweep.split(",") if item.strip()]
            if not rps_values:
                raise ValueError("--sweep must contain at least one numeric RPS value.")
            payload = {
                "mode": "sweep",
                "results": sweep_traffic_levels(cluster, traffic, rps_values, pricing),
            }
        else:
            report = calculate_unit_economics(cluster, traffic, pricing)
            payload = report.to_dict()

        print(json.dumps(payload, indent=2, sort_keys=True))
        return 0
    except ValueError as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
