"""Command-line interface for dpo-rlhf-sim."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Sequence

from .core import (
    BetaSchedule,
    SimulationConfig,
    compare_schedules,
    generate_preference_dataset,
    simulate_schedule,
)
from .extensions import (
    VALID_LANDSCAPES,
    compare_preference_algorithms,
    generate_reward_landscape,
    run_benchmark,
)


def _default_comparison_specs(
    num_steps: int,
    learning_rate: float,
    target_kl: float,
) -> list[tuple[BetaSchedule, SimulationConfig]]:
    return [
        (
            BetaSchedule(
                name="dpo-constant-low-beta",
                kind="constant",
                beta_start=0.05,
                target_kl=target_kl,
            ),
            SimulationConfig(objective="dpo", num_steps=num_steps, learning_rate=learning_rate),
        ),
        (
            BetaSchedule(
                name="dpo-constant-mid-beta",
                kind="constant",
                beta_start=0.2,
                target_kl=target_kl,
            ),
            SimulationConfig(objective="dpo", num_steps=num_steps, learning_rate=learning_rate),
        ),
        (
            BetaSchedule(
                name="dpo-linear-warmup",
                kind="linear_warmup",
                beta_start=0.05,
                beta_end=0.35,
                target_kl=target_kl,
            ),
            SimulationConfig(objective="dpo", num_steps=num_steps, learning_rate=learning_rate),
        ),
        (
            BetaSchedule(
                name="dpo-cosine-decay",
                kind="cosine_decay",
                beta_start=0.4,
                beta_end=0.1,
                target_kl=target_kl,
            ),
            SimulationConfig(objective="dpo", num_steps=num_steps, learning_rate=learning_rate),
        ),
        (
            BetaSchedule(
                name="dpo-kl-adaptive",
                kind="kl_adaptive",
                beta_start=0.15,
                target_kl=target_kl,
                adapt_rate=0.4,
            ),
            SimulationConfig(objective="dpo", num_steps=num_steps, learning_rate=learning_rate),
        ),
        (
            BetaSchedule(
                name="cdpo-smoothed-baseline",
                kind="constant",
                beta_start=0.2,
                target_kl=target_kl,
            ),
            SimulationConfig(
                objective="cdpo",
                num_steps=num_steps,
                learning_rate=learning_rate,
                label_smoothing=0.1,
            ),
        ),
        (
            BetaSchedule(
                name="ipo-baseline",
                kind="constant",
                beta_start=0.2,
                target_kl=target_kl,
            ),
            SimulationConfig(objective="ipo", num_steps=num_steps, learning_rate=learning_rate),
        ),
        (
            BetaSchedule(
                name="sft-no-kl-baseline",
                kind="constant",
                beta_start=0.2,
                target_kl=target_kl,
            ),
            SimulationConfig(
                objective="sft_baseline",
                num_steps=num_steps,
                learning_rate=learning_rate,
            ),
        ),
    ]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dpo-rlhf-sim",
        description="Simulate DPO beta schedules and side-by-side DPO/IPO/SimPO/ORPO dynamics.",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run the built-in multi-schedule comparison demo and print JSON.",
    )
    parser.add_argument(
        "--compare-algorithms",
        action="store_true",
        help="Compare DPO vs IPO vs SimPO vs ORPO on a synthetic reward landscape and print JSON.",
    )
    parser.add_argument(
        "--bench",
        action="store_true",
        help="Run a fast deterministic stress benchmark across all 4 algorithms and 4 landscapes.",
    )
    parser.add_argument(
        "--landscape",
        choices=VALID_LANDSCAPES,
        default="adversarial_overopt",
        help="Synthetic reward landscape for --compare-algorithms (default: adversarial_overopt).",
    )
    parser.add_argument(
        "--schedule",
        choices=("constant", "linear_warmup", "cosine_decay", "kl_adaptive"),
        default=None,
        help="Run a single schedule trajectory instead of the multi-schedule comparison.",
    )
    parser.add_argument(
        "--objective",
        choices=("dpo", "cdpo", "ipo", "sft_baseline"),
        default="dpo",
        help="Optimization objective when running a single schedule (default: dpo).",
    )
    parser.add_argument("--beta-start", type=float, default=0.15, help="Initial beta value.")
    parser.add_argument("--beta-end", type=float, default=0.35, help="Final beta value for warmup/decay.")
    parser.add_argument("--target-kl", type=float, default=0.15, help="Target KL divergence.")
    parser.add_argument("--simpo-gamma", type=float, default=0.5, help="SimPO target reward margin gamma.")
    parser.add_argument("--orpo-lambda", type=float, default=0.2, help="ORPO odds-ratio penalty weight.")
    parser.add_argument(
        "--kl-collapse-threshold",
        type=float,
        default=2.5,
        help="Mean KL k3 threshold for KL collapse detection.",
    )
    parser.add_argument("--steps", type=int, default=25, help="Number of optimization steps.")
    parser.add_argument("--lr", type=float, default=0.35, help="Learning rate.")
    parser.add_argument("--pairs", type=int, default=24, help="Number of synthetic preference pairs.")
    parser.add_argument("--noise-rate", type=float, default=0.1, help="Noisy preference label fraction.")
    parser.add_argument("--label-smoothing", type=float, default=0.1, help="Label smoothing for cDPO.")
    parser.add_argument("--seed", type=int, default=42, help="Deterministic RNG seed.")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.bench:
        payload = run_benchmark(
            num_pairs=max(args.pairs, 48) if args.pairs == 24 else args.pairs,
            num_steps=args.steps,
            seed=args.seed,
        )
        print(json.dumps(payload, indent=2))
        return 0

    if args.compare_algorithms:
        landscape_pairs = generate_reward_landscape(
            landscape=args.landscape,
            num_pairs=args.pairs,
            seed=args.seed,
        )
        algo_report = compare_preference_algorithms(
            landscape_pairs,
            landscape=args.landscape,
            num_steps=args.steps,
            learning_rate=args.lr,
            beta=args.beta_start,
            simpo_gamma=args.simpo_gamma,
            orpo_lambda=args.orpo_lambda,
            kl_collapse_threshold=args.kl_collapse_threshold,
        )
        print(json.dumps(algo_report.to_dict(), indent=2))
        return 0

    pairs = generate_preference_dataset(
        num_pairs=args.pairs,
        noise_rate=args.noise_rate,
        seed=args.seed,
    )

    if args.schedule is not None and not args.demo:
        schedule = BetaSchedule(
            name=f"{args.objective}-{args.schedule}",
            kind=args.schedule,
            beta_start=args.beta_start,
            beta_end=args.beta_end,
            target_kl=args.target_kl,
        )
        cfg = SimulationConfig(
            objective=args.objective,
            num_steps=args.steps,
            learning_rate=args.lr,
            label_smoothing=args.label_smoothing if args.objective == "cdpo" else 0.0,
        )
        result = simulate_schedule(pairs, schedule=schedule, config=cfg)
        payload = result.to_dict()
    else:
        specs = _default_comparison_specs(
            num_steps=args.steps,
            learning_rate=args.lr,
            target_kl=args.target_kl,
        )
        report = compare_schedules(pairs, specs)
        payload = report.to_dict()

    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
