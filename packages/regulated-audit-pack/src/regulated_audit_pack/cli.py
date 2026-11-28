"""Command-line interface for regulated-audit-pack."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Sequence

from .core import AuditError, AuditLedger, build_demo_pack, verify_pack
from .extensions import run_benchmark


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="regulated-audit-pack",
        description="Assemble and verify immutable hash-chained audit packs for regulated AI systems.",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run the deterministic demo audit pack assembly and verification.",
    )
    parser.add_argument(
        "--bench",
        action="store_true",
        help="Run the deterministic SQLite + Merkle + 21 CFR Part 11 benchmark and print JSON receipts.",
    )
    subparsers = parser.add_subparsers(dest="command")

    subparsers.add_parser(
        "demo",
        help="Generate and verify a deterministic demo audit pack.",
    )

    bench_parser = subparsers.add_parser(
        "bench",
        help="Run the deterministic scale/tamper-detection benchmark and print JSON receipts.",
    )
    bench_parser.add_argument(
        "--entries",
        type=int,
        default=64,
        help="Number of audit entries to append and verify (default: 64).",
    )

    verify_parser = subparsers.add_parser(
        "verify",
        help="Verify a sealed JSON audit pack file.",
    )
    verify_parser.add_argument("path", help="Path to the sealed audit pack JSON file.")

    assemble_parser = subparsers.add_parser(
        "assemble",
        help="Assemble and seal an audit pack from a JSON array of events.",
    )
    assemble_parser.add_argument("events_path", help="Path to JSON file containing a list of event objects.")
    assemble_parser.add_argument("--pack-id", required=True, help="Unique identifier for the sealed pack.")
    assemble_parser.add_argument("--jurisdiction", required=True, help="Regulatory jurisdiction (e.g., US-Federal, EU).")
    assemble_parser.add_argument("--regulation", required=True, help="Applicable regulation (e.g., EU AI Act, SR 11-7).")
    assemble_parser.add_argument("--sealed-at", required=True, help="ISO-8601 UTC seal timestamp.")
    assemble_parser.add_argument(
        "--non-strict",
        action="store_true",
        help="Disable strict lineage checks for model registration and override targets.",
    )
    assemble_parser.add_argument(
        "--output",
        help="Optional path to write the sealed JSON audit pack.",
    )

    return parser


def _print_json(payload: object) -> None:
    print(json.dumps(payload, indent=2, sort_keys=False))


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.bench or args.command == "bench":
        num_entries = getattr(args, "entries", 64)
        try:
            receipt = run_benchmark(num_entries=num_entries)
        except AuditError as exc:
            _print_json({"status": "failed", "error": str(exc)})
            return 1
        _print_json(receipt)
        return 0 if receipt.get("status") == "ok" else 1

    if args.demo or args.command == "demo":
        pack = build_demo_pack()
        report = verify_pack(pack)
        _print_json({"pack": pack.to_dict(), "verification": report.to_dict()})
        return 0 if report.valid else 1

    if args.command == "verify":
        target = Path(args.path)
        try:
            raw = json.loads(target.read_text(encoding="utf-8"))
            report = verify_pack(raw)
        except (OSError, json.JSONDecodeError, AuditError) as exc:
            _print_json({"valid": False, "error": str(exc)})
            return 1
        _print_json(report.to_dict())
        return 0 if report.valid else 1

    if args.command == "assemble":
        source = Path(args.events_path)
        try:
            events = json.loads(source.read_text(encoding="utf-8"))
            if not isinstance(events, list):
                raise AuditError("events file must contain a JSON array")
            ledger = AuditLedger(strict_lineage=not args.non_strict)
            for event in events:
                if not isinstance(event, dict):
                    raise AuditError("each event must be a JSON object")
                ledger.ingest_event(event)
            pack = ledger.seal_pack(
                pack_id=args.pack_id,
                jurisdiction=args.jurisdiction,
                regulation=args.regulation,
                sealed_at=args.sealed_at,
            )
        except (OSError, json.JSONDecodeError, AuditError) as exc:
            _print_json({"error": str(exc)})
            return 1

        pack_dict = pack.to_dict()
        if args.output:
            Path(args.output).write_text(json.dumps(pack_dict, indent=2) + "\n", encoding="utf-8")
        _print_json(pack_dict)
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
