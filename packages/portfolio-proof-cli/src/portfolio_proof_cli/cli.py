"""Command-line interface for portfolio-proof-cli."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from .core import build_demo_packet, packet_from_dict, verify_portfolio_packet


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="portfolio-proof-cli",
        description=(
            "Aggregate test receipts, benchmarks, and architecture summaries into "
            "a verifiable hiring-ready portfolio packet."
        ),
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Emit a deterministic demonstration portfolio packet as JSON.",
    )
    parser.add_argument(
        "--markdown",
        action="store_true",
        help="When used with --demo, emit Markdown instead of JSON.",
    )

    subparsers = parser.add_subparsers(dest="command")

    demo_parser = subparsers.add_parser("demo", help="Generate a deterministic demo packet.")
    demo_parser.add_argument(
        "--format",
        choices=("json", "markdown"),
        default="json",
        help="Output format (default: json).",
    )

    build_parser = subparsers.add_parser(
        "build", help="Build a verifiable portfolio packet from an input JSON file."
    )
    build_parser.add_argument("--input", required=True, help="Path to input evidence JSON file.")
    build_parser.add_argument("--output", help="Optional path to write signed packet JSON.")
    build_parser.add_argument(
        "--markdown-out", help="Optional path to write rendered Markdown summary."
    )

    verify_parser = subparsers.add_parser(
        "verify", help="Verify the Merkle root, digest, and scorecard of a packet JSON file."
    )
    verify_parser.add_argument("--input", required=True, help="Path to packet JSON file.")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.demo or args.command == "demo":
        packet = build_demo_packet()
        want_markdown = args.markdown or (getattr(args, "format", "json") == "markdown")
        if want_markdown:
            print(packet.to_markdown(), end="")
        else:
            print(packet.to_json())
        return 0

    if args.command == "build":
        input_path = Path(args.input)
        try:
            raw_data = json.loads(input_path.read_text(encoding="utf-8"))
            packet = packet_from_dict(raw_data)
        except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
            print(json.dumps({"error": str(exc)}), file=sys.stderr)
            return 1

        if args.output:
            Path(args.output).write_text(packet.to_json() + "\n", encoding="utf-8")
        if args.markdown_out:
            Path(args.markdown_out).write_text(packet.to_markdown(), encoding="utf-8")
        print(packet.to_json())
        return 0

    if args.command == "verify":
        input_path = Path(args.input)
        try:
            packet_data = json.loads(input_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(json.dumps({"valid": False, "issues": [str(exc)]}))
            return 1

        result = verify_portfolio_packet(packet_data)
        print(json.dumps(result.to_dict(), indent=2, sort_keys=True))
        return 0 if result.valid else 1

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
