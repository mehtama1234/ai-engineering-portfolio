"""Command-line interface for policy-as-tests CI release gates."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from .core import (
    PolicyEngine,
    build_demo_payload,
    build_demo_suite,
    load_suite_from_json,
    load_waivers_from_dict,
)
from .extensions import export_sarif_json, run_benchmark


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="policy-as-tests",
        description="Declarative governance rule engine turning compliance policies into CI release checks.",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run the built-in AI release governance demo and print a JSON report.",
    )
    parser.add_argument(
        "--bench",
        action="store_true",
        help="Run a deterministic scale/stress benchmark and print JSON receipts.",
    )
    parser.add_argument(
        "--failing",
        action="store_true",
        help="With --demo, evaluate a failing release evidence payload.",
    )
    parser.add_argument(
        "--sarif",
        action="store_true",
        help="With --demo, emit GitHub Actions SARIF 2.1.0 JSON instead of the default report.",
    )
    parser.add_argument(
        "--release-id",
        default="rel-demo-001",
        help="Release identifier included in the gate report (default: rel-demo-001).",
    )
    parser.add_argument(
        "--evaluated-at",
        default=None,
        help="Optional ISO-8601 UTC timestamp for deterministic evaluation.",
    )

    subparsers = parser.add_subparsers(dest="command")
    eval_parser = subparsers.add_parser(
        "evaluate",
        help="Evaluate a JSON release evidence payload against a JSON policy suite.",
    )
    eval_parser.add_argument(
        "--policy",
        required=True,
        help="Path to the policy suite JSON file.",
    )
    eval_parser.add_argument(
        "--input",
        required=True,
        help="Path to the release evidence JSON file.",
    )
    eval_parser.add_argument(
        "--waivers",
        default=None,
        help="Optional path to a JSON list of time-bounded waivers.",
    )
    eval_parser.add_argument(
        "--release-id",
        default="unassigned",
        help="Release identifier included in the gate report.",
    )
    eval_parser.add_argument(
        "--evaluated-at",
        default=None,
        help="Optional ISO-8601 UTC timestamp for deterministic waiver checks.",
    )
    eval_parser.add_argument(
        "--sarif",
        action="store_true",
        help="Emit GitHub Actions SARIF 2.1.0 JSON instead of the default gate report.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.bench:
            receipts = run_benchmark()
            print(json.dumps(receipts, indent=2))
            return 0

        if args.demo:
            suite = build_demo_suite()
            payload = build_demo_payload(failing=args.failing)
            engine = PolicyEngine(suite)
            report = engine.evaluate(
                payload,
                release_id=args.release_id,
                evaluated_at=args.evaluated_at or "2026-11-28T00:00:00Z",
            )
            if args.sarif:
                print(export_sarif_json(report))
            else:
                print(report.to_json())
            return report.exit_code

        if args.command == "evaluate":
            suite = load_suite_from_json(args.policy)
            payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
            if not isinstance(payload, dict):
                raise ValueError("Release evidence JSON root must be an object.")
            waivers = ()
            if args.waivers:
                raw_waivers = json.loads(Path(args.waivers).read_text(encoding="utf-8"))
                if not isinstance(raw_waivers, list):
                    raise ValueError("Waivers JSON root must be a list.")
                waivers = load_waivers_from_dict(raw_waivers)
            engine = PolicyEngine(suite)
            report = engine.evaluate(
                payload,
                release_id=args.release_id,
                waivers=waivers,
                evaluated_at=args.evaluated_at,
            )
            if args.sarif:
                print(export_sarif_json(report, artifact_uri=str(args.input)))
            else:
                print(report.to_json())
            return report.exit_code

        parser.print_help()
        return 0
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": str(exc)}, indent=2), file=sys.stderr)
        return 2


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
