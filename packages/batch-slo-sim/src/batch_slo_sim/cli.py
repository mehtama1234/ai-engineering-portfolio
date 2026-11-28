"""Command-line interface for batch-slo-sim."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Sequence

from batch_slo_sim.core import (
    BatchEngineConfig,
    SLOTargets,
    generate_poisson_workload,
    run_load_sweep,
    simulate_continuous_batching,
)
from batch_slo_sim.extensions import (
    DisaggregatedEngineConfig,
    compute_slo_attainment_curve,
    generate_bursty_poisson_workload,
    run_benchmark,
    simulate_disaggregated_serving,
)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="batch-slo-sim",
        description="Discrete-event continuous-batching simulator for LLM serving SLOs.",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run a deterministic multi-rate load sweep demo and print JSON.",
    )
    parser.add_argument(
        "--bench",
        action="store_true",
        help="Run a fast deterministic scale/stress benchmark (bursty, chunked, disaggregated, SLO curves) and print JSON.",
    )
    parser.add_argument(
        "--disaggregated",
        action="store_true",
        help="Simulate a prefill/decode disaggregated cluster instead of a colocated engine.",
    )
    parser.add_argument(
        "--bursty",
        action="store_true",
        help="Use a two-state MMPP bursty Poisson arrival generator.",
    )
    parser.add_argument(
        "--attainment-curve",
        action="store_true",
        help="Output p50/p95/p99 TTFT & TPOT SLO-attainment curve across arrival rates.",
    )
    parser.add_argument("--requests", type=int, default=80, help="Number of requests to simulate.")
    parser.add_argument("--rps", type=float, default=6.0, help="Poisson arrival rate (requests/sec).")
    parser.add_argument(
        "--sweep",
        type=str,
        default=None,
        help="Comma-separated list of arrival rates (e.g. '2,6,12,20') for a load sweep.",
    )
    parser.add_argument("--max-batch-size", type=int, default=16, help="Max concurrent sequences.")
    parser.add_argument("--max-tokens-per-step", type=int, default=1024, help="Token budget per step.")
    parser.add_argument("--kv-capacity", type=int, default=32768, help="KV cache capacity in tokens.")
    parser.add_argument(
        "--no-chunked-prefill",
        action="store_true",
        help="Disable chunked prefill (require whole prompt in one step).",
    )
    parser.add_argument(
        "--policy",
        choices=("fcfs", "priority", "sjf"),
        default="fcfs",
        help="Admission scheduling policy.",
    )
    parser.add_argument("--ttft-p95-slo", type=float, default=250.0, help="TTFT p95 target in ms.")
    parser.add_argument("--tpot-p95-slo", type=float, default=35.0, help="TPOT p95 target in ms.")
    parser.add_argument("--e2e-p95-slo", type=float, default=3000.0, help="E2E p95 target in ms.")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for workload generation.")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.bench:
        payload = run_benchmark(seed=args.seed)
        print(json.dumps(payload, indent=2))
        return 0

    config = BatchEngineConfig(
        max_batch_size=args.max_batch_size,
        max_tokens_per_step=args.max_tokens_per_step,
        kv_cache_capacity_tokens=args.kv_capacity,
        chunked_prefill=not args.no_chunked_prefill,
        scheduling_policy=args.policy,
    )
    slo = SLOTargets(
        ttft_p95_ms=args.ttft_p95_slo,
        tpot_p95_ms=args.tpot_p95_slo,
        e2e_p95_ms=args.e2e_p95_slo,
    )

    if args.attainment_curve:
        rates = (
            [float(x.strip()) for x in args.sweep.split(",") if x.strip()]
            if args.sweep
            else [2.0, 6.0, 12.0, 20.0]
        )
        curve = compute_slo_attainment_curve(
            arrival_rates_rps=rates,
            ttft_slo_ms=args.ttft_p95_slo,
            tpot_slo_ms=args.tpot_p95_slo,
            num_requests=args.requests,
            mode="disaggregated" if args.disaggregated else "colocated",
            engine_config=config,
            bursty=args.bursty,
            seed=args.seed,
        )
        payload = {
            "mode": "slo_attainment_curve",
            "bursty": args.bursty,
            "curve": curve.to_dict(),
        }
    elif args.demo or args.sweep:
        rates = (
            [2.0, 6.0, 12.0, 20.0]
            if args.demo and not args.sweep
            else [float(x.strip()) for x in args.sweep.split(",") if x.strip()]
        )
        points = run_load_sweep(
            arrival_rates_rps=rates,
            num_requests=args.requests,
            config=config,
            slo=slo,
            seed=args.seed,
        )
        max_passing_rps = max(
            (p.arrival_rate_rps for p in points if p.slo_passed),
            default=0.0,
        )
        payload = {
            "mode": "load_sweep",
            "policy": config.scheduling_policy,
            "chunked_prefill": config.chunked_prefill,
            "max_slo_compliant_rps": max_passing_rps,
            "points": [p.to_dict() for p in points],
        }
    else:
        workload = (
            generate_bursty_poisson_workload(
                num_requests=args.requests,
                base_rate_rps=args.rps,
                seed=args.seed,
            )
            if args.bursty
            else generate_poisson_workload(
                num_requests=args.requests,
                arrival_rate_rps=args.rps,
                seed=args.seed,
            )
        )
        if args.disaggregated:
            disagg_result = simulate_disaggregated_serving(
                workload,
                config=DisaggregatedEngineConfig(),
                slo=slo,
            )
            payload = {
                "mode": "disaggregated_run",
                "arrival_rate_rps": args.rps,
                "bursty": args.bursty,
                "summary": disagg_result.to_dict(include_requests=False),
            }
        else:
            result = simulate_continuous_batching(workload, config=config, slo=slo)
            payload = {
                "mode": "single_run",
                "arrival_rate_rps": args.rps,
                "bursty": args.bursty,
                "policy": config.scheduling_policy,
                "chunked_prefill": config.chunked_prefill,
                "summary": result.to_dict(include_requests=False),
            }

    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
