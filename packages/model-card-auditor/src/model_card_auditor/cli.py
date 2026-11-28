"""Command-line interface for model-card-auditor."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Sequence

from .core import audit_model_card, audit_registry, sample_model_cards


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="model-card-auditor",
        description=(
            "Validate AI model card registrations, intended-use bounds, "
            "owner signoffs, and review expiry dates."
        ),
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run a deterministic demonstration audit on built-in sample model cards.",
    )
    parser.add_argument(
        "--input",
        type=Path,
        help="Path to a JSON file containing a single model card object or a list of model cards.",
    )
    parser.add_argument(
        "--reference-date",
        default=None,
        help="Reference date in YYYY-MM-DD format for expiry evaluation (default: today, or 2026-06-01 in --demo).",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit with code 1 if any audited model card fails validation.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if not args.demo and args.input is None:
        parser.error("Provide either --demo or --input <path-to-json>.")

    if args.demo:
        ref_date = args.reference_date or "2026-06-01"
        summary = audit_registry(sample_model_cards(), reference_date=ref_date)
        print(summary.to_json())
        if args.strict and summary.failed_cards > 0:
            return 1
        return 0

    input_path: Path = args.input
    if not input_path.is_file():
        print(
            json.dumps({"error": f"Input file not found: {input_path}"}),
            file=sys.stderr,
        )
        return 2

    try:
        payload = json.loads(input_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": f"Failed to load JSON: {exc}"}), file=sys.stderr)
        return 2

    try:
        if isinstance(payload, list):
            result = audit_registry(payload, reference_date=args.reference_date)
            print(result.to_json())
            if args.strict and result.failed_cards > 0:
                return 1
            return 0
        if isinstance(payload, dict):
            report = audit_model_card(payload, reference_date=args.reference_date)
            print(report.to_json())
            if args.strict and not report.passed:
                return 1
            return 0
    except ValueError as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2

    print(
        json.dumps({"error": "JSON payload must be an object or a list of objects."}),
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
