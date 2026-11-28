"""Command-line interface for tco-build-vs-buy."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Sequence

from .core import (
    FinetunedOpenConfig,
    HostedApiConfig,
    SelfHostedGpuConfig,
    WorkloadProfile,
    compare_tco,
    default_configs,
    default_workload,
)
from .extensions import (
    Extended36mConfig,
    compare_36m_tco,
    default_36m_workload,
    run_benchmark,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tco-build-vs-buy",
        description=(
            "Compare 12-month or 36-month total cost of ownership across hosted APIs, "
            "fine-tuned open models, and self-hosted GPUs."
        ),
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run the built-in mid-scale enterprise scenario and print JSON output.",
    )
    parser.add_argument(
        "--mode-36m",
        action="store_true",
        help=(
            "Run the 36-month staffing + GPU depreciation + data-labeling + "
            "eval-maintenance TCO engine with crossover-volume finder."
        ),
    )
    parser.add_argument(
        "--bench",
        action="store_true",
        help="Run a fast deterministic 36-month TCO & crossover scale benchmark and print JSON receipts.",
    )
    parser.add_argument(
        "--monthly-requests",
        type=int,
        default=4_000_000,
        help="Month-1 request volume (default: 4000000).",
    )
    parser.add_argument(
        "--avg-input-tokens",
        type=int,
        default=1_200,
        help="Average input tokens per request (default: 1200).",
    )
    parser.add_argument(
        "--avg-output-tokens",
        type=int,
        default=350,
        help="Average output tokens per request (default: 350).",
    )
    parser.add_argument(
        "--monthly-growth-rate",
        type=float,
        default=0.07,
        help="Compound monthly traffic growth rate as decimal (default: 0.07).",
    )
    parser.add_argument(
        "--peak-to-average-ratio",
        type=float,
        default=2.5,
        help="Peak-to-average throughput multiplier for GPU sizing (default: 2.5).",
    )
    parser.add_argument(
        "--horizon-months",
        type=int,
        default=12,
        help="Evaluation horizon in months (default: 12; 36 when --mode-36m is set with --demo).",
    )
    parser.add_argument(
        "--api-input-rate",
        type=float,
        default=2.50,
        help="Hosted API input price per 1M tokens in USD (default: 2.50).",
    )
    parser.add_argument(
        "--api-output-rate",
        type=float,
        default=10.00,
        help="Hosted API output price per 1M tokens in USD (default: 10.00).",
    )
    parser.add_argument(
        "--gpu-hourly-rate",
        type=float,
        default=3.20,
        help="Self-hosted cloud GPU hourly rate in USD (default: 3.20).",
    )
    parser.add_argument(
        "--compact",
        action="store_true",
        help="Omit per-month breakdown arrays for a shorter JSON summary.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.bench:
            receipt = run_benchmark()
            print(json.dumps(receipt, indent=2))
            return 0

        if args.mode_36m:
            if args.demo:
                workload = default_36m_workload()
                cfg = Extended36mConfig()
            else:
                horizon = args.horizon_months if args.horizon_months != 12 else 36
                workload = WorkloadProfile(
                    monthly_requests=args.monthly_requests,
                    avg_input_tokens=args.avg_input_tokens,
                    avg_output_tokens=args.avg_output_tokens,
                    monthly_growth_rate=args.monthly_growth_rate,
                    peak_to_average_ratio=args.peak_to_average_ratio,
                    horizon_months=horizon,
                )
                cfg = Extended36mConfig(
                    hosted_api=HostedApiConfig(
                        input_cost_per_million=args.api_input_rate,
                        output_cost_per_million=args.api_output_rate,
                    ),
                    self_hosted_gpu=SelfHostedGpuConfig(gpu_hourly_rate=args.gpu_hourly_rate),
                )
            ext_report = compare_36m_tco(workload=workload, config=cfg)
            payload = ext_report.to_dict()
            if args.compact:
                for opt in payload["options"]:
                    opt.pop("monthly_breakdown", None)
            print(json.dumps(payload, indent=2))
            return 0

        if args.demo:
            workload = default_workload()
            hosted, finetuned, self_hosted = default_configs()
        else:
            workload = WorkloadProfile(
                monthly_requests=args.monthly_requests,
                avg_input_tokens=args.avg_input_tokens,
                avg_output_tokens=args.avg_output_tokens,
                monthly_growth_rate=args.monthly_growth_rate,
                peak_to_average_ratio=args.peak_to_average_ratio,
                horizon_months=args.horizon_months,
            )
            hosted = HostedApiConfig(
                input_cost_per_million=args.api_input_rate,
                output_cost_per_million=args.api_output_rate,
            )
            finetuned = FinetunedOpenConfig()
            self_hosted = SelfHostedGpuConfig(gpu_hourly_rate=args.gpu_hourly_rate)

        report = compare_tco(
            workload=workload,
            hosted=hosted,
            finetuned=finetuned,
            self_hosted=self_hosted,
        )
    except ValueError as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2

    payload = report.to_dict()
    if args.compact:
        for opt in payload["options"]:
            opt.pop("monthly_breakdown", None)

    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
