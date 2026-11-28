"""Command-line interface for lineage-guard."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Sequence

from . import __version__
from .core import build_demo_scenarios, load_validation_bundle, validate_slice


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="lineage-guard",
        description=(
            "Validate dataset schema, freshness, and upstream provenance "
            "before training or retrieval indexing."
        ),
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run built-in deterministic validation scenarios and print JSON output.",
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=None,
        help="Path to a JSON validation bundle containing slice, contract, and policy.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Return exit code 2 when an --input slice is blocked.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"lineage-guard {__version__}",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.input is not None:
        raw = json.loads(args.input.read_text(encoding="utf-8"))
        dataset_slice, contract, policy, evaluated_at = load_validation_bundle(raw)
        report = validate_slice(
            dataset_slice, contract, policy, evaluated_at=evaluated_at
        )
        print(json.dumps(report.to_dict(), indent=2, sort_keys=True))
        if args.strict and not report.allowed:
            return 2
        return 0

    result = build_demo_scenarios()
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
