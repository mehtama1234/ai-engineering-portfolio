"""Command-line interface for tool-contract-lint."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Sequence

from .core import LintConfig, lint_contracts, load_contracts_from_json
from .extensions import run_benchmark

DEMO_CONTRACTS: list[dict[str, Any]] = [
    {
        "name": "search_tickets",
        "description": "Search support tickets by keyword with bounded pagination.",
        "side_effects": {"categories": ["read"], "idempotent": True},
        "parameters": {
            "type": "object",
            "additionalProperties": False,
            "required": ["query"],
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Search query string.",
                    "minLength": 1,
                    "maxLength": 200,
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of tickets to return.",
                    "minimum": 1,
                    "maximum": 50,
                    "default": 10,
                },
            },
        },
    },
    {
        "name": "delete_records",
        "description": "Delete database records matching a filter.",
        "side_effects": ["write", "none"],
        "parameters": {
            "type": "object",
            "required": ["table", "missing_field"],
            "properties": {
                "table": {
                    "type": "string",
                    "description": "Target table name.",
                },
                "batch_size": {
                    "type": "integer",
                    "description": "Rows deleted per batch.",
                    "minimum": 100,
                    "maximum": 10,
                },
            },
        },
    },
]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tool-contract-lint",
        description="Static validator for JSON tool schemas checking required fields, bounds, and side-effect declarations.",
    )
    parser.add_argument(
        "file",
        nargs="?",
        help="Path to a JSON file containing a tool contract, list of contracts, or {'tools': [...]}.",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run the linter on built-in sample contracts and emit structured JSON.",
    )
    parser.add_argument(
        "--bench",
        action="store_true",
        help="Run a fast deterministic scale benchmark and print JSON receipts.",
    )
    parser.add_argument(
        "--bench-tools",
        type=int,
        default=100,
        help="Number of synthetic tools to evaluate during --bench (default: 100).",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Treat warnings as failures.",
    )
    parser.add_argument(
        "--allow-missing-side-effects",
        action="store_true",
        help="Do not error when 'side_effects' is omitted.",
    )
    parser.add_argument(
        "--max-depth",
        type=int,
        default=6,
        help="Maximum allowed schema nesting depth (default: 6).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.bench:
        receipt = run_benchmark(num_tools=args.bench_tools)
        print(json.dumps(receipt.to_dict(), indent=2, sort_keys=True))
        return 0

    if not args.demo and not args.file:
        parser.error("Provide a JSON contract file path, --demo, or --bench.")

    config = LintConfig(
        require_side_effects=not args.allow_missing_side_effects,
        max_nesting_depth=args.max_depth,
        strict_warnings=args.strict,
    )

    if args.demo:
        contracts: list[Any] = DEMO_CONTRACTS
    else:
        path = Path(args.file)
        try:
            raw = path.read_text(encoding="utf-8")
            contracts = load_contracts_from_json(raw)
        except (OSError, json.JSONDecodeError) as exc:
            error_payload = {"error": str(exc), "file": str(path)}
            print(json.dumps(error_payload, indent=2, sort_keys=True), file=sys.stderr)
            return 2

    report = lint_contracts(contracts, config=config)
    print(json.dumps(report.to_dict(), indent=2, sort_keys=True))

    if args.demo:
        return 0
    return 0 if report.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
