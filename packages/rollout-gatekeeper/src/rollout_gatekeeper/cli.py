"""Command-line interface for rollout-gatekeeper."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from .core import RolloutGatekeeper, RolloutStage, TelemetryWindow
from .extensions import run_sprt_benchmark


def _build_demo_windows() -> list[TelemetryWindow]:
    return [
        TelemetryWindow(
            stage=RolloutStage.SHADOW,
            sample_count=400,
            quality_passes=380,
            override_count=20,
            critical_error_count=0,
            latency_p95_ms=520.0,
            baseline_quality=0.94,
            shadow_agreement_count=376,
        ),
        TelemetryWindow(
            stage=RolloutStage.CANARY,
            sample_count=500,
            quality_passes=482,
            override_count=18,
            critical_error_count=1,
            latency_p95_ms=540.0,
            baseline_quality=0.95,
        ),
        TelemetryWindow(
            stage=RolloutStage.PHASED_25,
            sample_count=600,
            quality_passes=548,
            override_count=54,
            critical_error_count=1,
            latency_p95_ms=590.0,
            baseline_quality=0.95,
        ),
    ]


def _load_window_from_json(path: Path) -> TelemetryWindow:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return TelemetryWindow(
        stage=RolloutStage(payload["stage"]),
        sample_count=int(payload["sample_count"]),
        quality_passes=int(payload["quality_passes"]),
        override_count=int(payload["override_count"]),
        critical_error_count=int(payload["critical_error_count"]),
        latency_p95_ms=float(payload["latency_p95_ms"]),
        baseline_quality=float(payload["baseline_quality"]),
        shadow_agreement_count=(
            int(payload["shadow_agreement_count"])
            if payload.get("shadow_agreement_count") is not None
            else None
        ),
        window_minutes=int(payload.get("window_minutes", 60)),
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="rollout-gatekeeper",
        description=(
            "Evaluate shadow, canary, and phased rollout telemetry against "
            "quality, override, and latency guardrails."
        ),
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run a built-in 3-window rollout trajectory and emit JSON.",
    )
    parser.add_argument(
        "--bench",
        action="store_true",
        help="Run a fast deterministic SPRT canary scale/stress benchmark and emit JSON receipts.",
    )
    parser.add_argument(
        "--input-json",
        type=Path,
        help="Path to a JSON file describing a single TelemetryWindow.",
    )
    parser.add_argument(
        "--stage",
        choices=[stage.value for stage in RolloutStage],
        help="Current rollout stage for inline evaluation.",
    )
    parser.add_argument("--samples", type=int, help="Total decisions in window.")
    parser.add_argument(
        "--quality-passes", type=int, help="Decisions meeting the quality bar."
    )
    parser.add_argument(
        "--overrides", type=int, help="Decisions overridden by human reviewers."
    )
    parser.add_argument(
        "--critical-errors",
        type=int,
        default=0,
        help="Severe error count in window (default: 0).",
    )
    parser.add_argument(
        "--latency-p95",
        type=float,
        help="Observed p95 latency in milliseconds.",
    )
    parser.add_argument(
        "--baseline-quality",
        type=float,
        help="Baseline incumbent quality score in [0.0, 1.0].",
    )
    parser.add_argument(
        "--shadow-agreements",
        type=int,
        default=None,
        help="Decisions agreeing with incumbent during shadow mode.",
    )
    parser.add_argument(
        "--window-minutes",
        type=int,
        default=60,
        help="Evaluation window duration in minutes (default: 60).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    gatekeeper = RolloutGatekeeper()

    if args.bench:
        receipts = run_sprt_benchmark()
        print(json.dumps(receipts, indent=2))
        return 0

    if args.demo:
        result = gatekeeper.evaluate_sequence(_build_demo_windows())
        print(json.dumps(result, indent=2))
        return 0

    if args.input_json is not None:
        window = _load_window_from_json(args.input_json)
        decision = gatekeeper.evaluate(window)
        print(json.dumps(decision.to_dict(), indent=2))
        return 0

    required_inline = (
        args.stage,
        args.samples,
        args.quality_passes,
        args.overrides,
        args.latency_p95,
        args.baseline_quality,
    )
    if all(value is not None for value in required_inline):
        window = TelemetryWindow(
            stage=RolloutStage(args.stage),
            sample_count=args.samples,
            quality_passes=args.quality_passes,
            override_count=args.overrides,
            critical_error_count=args.critical_errors,
            latency_p95_ms=args.latency_p95,
            baseline_quality=args.baseline_quality,
            shadow_agreement_count=args.shadow_agreements,
            window_minutes=args.window_minutes,
        )
        decision = gatekeeper.evaluate(window)
        print(json.dumps(decision.to_dict(), indent=2))
        return 0

    parser.print_help(sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
