"""Command-line interface for ai-prd-scorer."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Sequence

from .core import PRDSpec, get_demo_specs, lint_prd, parse_markdown_prd


def _load_spec_from_path(path: Path) -> PRDSpec:
    if not path.exists():
        raise FileNotFoundError(f"Input file not found: {path}")
    raw = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        payload = json.loads(raw)
        return PRDSpec.from_dict(payload)
    return parse_markdown_prd(raw)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ai-prd-scorer",
        description=(
            "Lint AI product specifications for named user, non-AI baseline, "
            "failure cost, and exit criteria."
        ),
    )
    source_group = parser.add_mutually_exclusive_group(required=True)
    source_group.add_argument(
        "--demo",
        action="store_true",
        help="Run the linter against built-in strong and weak demo PRDs.",
    )
    source_group.add_argument(
        "--input",
        type=Path,
        help="Path to a .json or .md PRD file to lint.",
    )
    parser.add_argument(
        "--pass-threshold",
        type=float,
        default=70.0,
        help="Minimum dimension and overall score required to pass (default: 70.0).",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit with code 1 if a linted --input PRD does not achieve status='pass'.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.demo:
            demos = get_demo_specs()
            output = {
                name: lint_prd(spec, pass_threshold=args.pass_threshold).to_dict()
                for name, spec in demos.items()
            }
            print(json.dumps(output, indent=2, sort_keys=True))
            return 0

        spec = _load_spec_from_path(args.input)
        report = lint_prd(spec, pass_threshold=args.pass_threshold)
        print(json.dumps(report.to_dict(), indent=2, sort_keys=True))
        if args.strict and report.status != "pass":
            return 1
        return 0
    except (FileNotFoundError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": str(exc)}, sort_keys=True), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
