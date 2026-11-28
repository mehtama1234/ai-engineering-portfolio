"""Command-line interface for llm-judge-calib."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Sequence

from .core import CalibrationConfig, RubricJudgment, calibrate_judge
from .extensions import run_benchmark


def _demo_judgments() -> list[RubricJudgment]:
    """Deterministic sample dataset demonstrating kappa, bias, and anchor drift."""
    return [
        RubricJudgment("item-01", 1, 1, group="concise", response_length=120, position="A", is_anchor=True),
        RubricJudgment("item-02", 2, 2, group="concise", response_length=140, position="B", is_anchor=True),
        RubricJudgment("item-03", 3, 3, group="concise", response_length=180, position="A", is_anchor=True),
        RubricJudgment("item-04", 4, 4, group="concise", response_length=210, position="B", is_anchor=True),
        RubricJudgment("item-05", 5, 5, group="concise", response_length=230, position="A", is_anchor=True),
        RubricJudgment("item-06", 2, 3, group="verbose", response_length=520, position="A"),
        RubricJudgment("item-07", 3, 4, group="verbose", response_length=610, position="B"),
        RubricJudgment("item-08", 4, 4, group="verbose", response_length=490, position="A"),
        RubricJudgment("item-09", 3, 3, group="concise", response_length=165, position="B"),
        RubricJudgment("item-10", 5, 5, group="verbose", response_length=580, position="A"),
        RubricJudgment("item-11", 1, 2, group="verbose", response_length=540, position="B"),
        RubricJudgment("item-12", 4, 4, group="concise", response_length=195, position="A"),
    ]


def _load_judgments(path: Path) -> list[RubricJudgment]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, list):
        raise ValueError("Input JSON must be a list of judgment objects.")
    judgments: list[RubricJudgment] = []
    for raw in payload:
        if not isinstance(raw, dict):
            raise ValueError("Each judgment entry must be a JSON object.")
        judgments.append(
            RubricJudgment(
                item_id=str(raw["item_id"]),
                human_score=int(raw["human_score"]),
                judge_score=int(raw["judge_score"]),
                group=str(raw.get("group", "default")),
                response_length=(
                    int(raw["response_length"])
                    if raw.get("response_length") is not None
                    else None
                ),
                position=(
                    str(raw["position"]) if raw.get("position") is not None else None
                ),
                is_anchor=bool(raw.get("is_anchor", False)),
                expected_anchor_score=(
                    int(raw["expected_anchor_score"])
                    if raw.get("expected_anchor_score") is not None
                    else None
                ),
            )
        )
    return judgments


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="llm-judge-calib",
        description="Calibrate automated rubric graders against human labels.",
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--demo",
        action="store_true",
        help="Run calibration on a built-in deterministic demo dataset.",
    )
    source.add_argument(
        "--input",
        type=Path,
        help="Path to a JSON file containing a list of paired judgment objects.",
    )
    source.add_argument(
        "--bench",
        action="store_true",
        help="Run a fast deterministic scale benchmark and print JSON receipts.",
    )
    parser.add_argument("--scale-min", type=int, default=1, help="Minimum rubric score.")
    parser.add_argument("--scale-max", type=int, default=5, help="Maximum rubric score.")
    parser.add_argument("--min-kappa", type=float, default=0.60, help="Minimum Cohen's kappa.")
    parser.add_argument(
        "--min-qwk",
        type=float,
        default=0.70,
        help="Minimum quadratic weighted kappa.",
    )
    parser.add_argument(
        "--max-mean-bias",
        type=float,
        default=0.25,
        help="Maximum absolute mean residual (judge - human).",
    )
    parser.add_argument(
        "--max-anchor-drift",
        type=float,
        default=0.20,
        help="Maximum allowed anchor shift or MAE.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.bench:
        receipt = run_benchmark()
        print(json.dumps(receipt, indent=2, sort_keys=True))
        return 0

    config = CalibrationConfig(
        scale_min=args.scale_min,
        scale_max=args.scale_max,
        min_kappa=args.min_kappa,
        min_weighted_kappa=args.min_qwk,
        max_mean_bias=args.max_mean_bias,
        max_anchor_drift=args.max_anchor_drift,
    )

    try:
        judgments = _demo_judgments() if args.demo else _load_judgments(args.input)
        report = calibrate_judge(judgments, config=config)
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": str(exc)}, indent=2), file=sys.stderr)
        return 2

    print(json.dumps(report.to_dict(), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
