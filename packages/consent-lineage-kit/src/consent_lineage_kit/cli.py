"""Command-line interface for consent-lineage-kit."""

from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys
from typing import Sequence

from .core import build_demo_ledger, load_ledger_from_dict
from .extensions import run_rtbf_benchmark


def _load_json_file(path_str: str) -> dict:
    path = Path(path_str)
    if not path.is_file():
        raise FileNotFoundError(f"Ledger file not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="consent-lineage-kit",
        description="Verify purpose limitation, retention windows, and consent revocation propagation.",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run the built-in clinical-AI consent lineage audit demo and print JSON.",
    )
    parser.add_argument(
        "--bench",
        action="store_true",
        help="Run a deterministic cascading RTBF propagation benchmark and print JSON receipts.",
    )
    parser.add_argument(
        "--input",
        type=str,
        help="Path to a JSON ledger definition file.",
    )
    parser.add_argument(
        "--as-of",
        type=str,
        default="2026-02-10T12:00:00Z",
        help="ISO-8601 UTC audit timestamp (default: 2026-02-10T12:00:00Z).",
    )
    parser.add_argument(
        "--sla-hours",
        type=int,
        default=72,
        help="Revocation propagation SLA in hours (default: 72).",
    )
    parser.add_argument(
        "--plan-patient",
        type=str,
        help="If set with --input or --demo, print only the revocation plan for this patient_id.",
    )
    parser.add_argument(
        "--fail-on-violation",
        action="store_true",
        help="Exit with code 2 when audit detects one or more compliance violations.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.bench:
        receipt = run_rtbf_benchmark()
        print(json.dumps(receipt, indent=2, sort_keys=True))
        return 0

    if not args.demo and not args.input:
        args.demo = True

    try:
        if args.demo:
            ledger, default_as_of = build_demo_ledger()
            as_of = args.as_of if args.input else default_as_of
        else:
            data = _load_json_file(args.input)
            ledger = load_ledger_from_dict(data)
            as_of = args.as_of

        if args.plan_patient:
            plan = ledger.plan_revocation(
                patient_id=args.plan_patient,
                as_of=as_of,
                sla_hours=args.sla_hours,
            )
            payload = {
                "as_of": as_of,
                "patient_id": args.plan_patient,
                "sla_hours": args.sla_hours,
                "steps": [asdict(item) for item in plan],
            }
            print(json.dumps(payload, indent=2, sort_keys=True))
            return 0

        report = ledger.audit(as_of=as_of, revocation_sla_hours=args.sla_hours)
        print(report.to_json(indent=2))
        if args.fail_on_violation and not report.compliant:
            return 2
        return 0
    except (FileNotFoundError, KeyError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
