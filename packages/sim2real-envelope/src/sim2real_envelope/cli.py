"""Command-line interface for sim2real-envelope."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from .core import build_demo_envelope, compare_envelopes, load_envelope_from_dict
from .extensions import run_scale_benchmark


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sim2real-envelope",
        description=(
            "Compare simulated and real operating envelopes across friction, "
            "mass, and latency shifts."
        ),
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--demo",
        action="store_true",
        help="Run comparison on the built-in demonstration operating envelope.",
    )
    source.add_argument(
        "--input",
        type=Path,
        help="Path to a JSON file with 'sim_points' and 'real_points'.",
    )
    source.add_argument(
        "--bench",
        action="store_true",
        help="Run a fast deterministic scale/stress benchmark and print JSON receipts.",
    )
    parser.add_argument(
        "--compact",
        action="store_true",
        help="Emit single-line JSON instead of indented JSON.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    indent = None if args.compact else 2

    if args.bench:
        receipt = run_scale_benchmark()
        print(json.dumps(receipt, indent=indent, sort_keys=True))
        return 0

    try:
        if args.demo:
            sim_points, real_points, nominal, thresholds = build_demo_envelope()
        else:
            raw_text = args.input.read_text(encoding="utf-8")
            payload = json.loads(raw_text)
            sim_points, real_points, nominal, thresholds = load_envelope_from_dict(
                payload
            )

        report = compare_envelopes(
            sim_points,
            real_points,
            nominal=nominal,
            thresholds=thresholds,
        )
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2

    print(json.dumps(report.to_dict(), indent=indent, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
