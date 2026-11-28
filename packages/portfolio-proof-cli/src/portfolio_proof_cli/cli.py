"""Command-line interface for portfolio-proof-cli."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from .core import build_demo_packet, packet_from_dict, verify_portfolio_packet
from .extensions import (
    export_recruiter_dossier_html,
    generate_proof_bundle_manifest,
    run_proof_benchmark,
    verify_proof_bundle_manifest,
)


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
    parser.add_argument(
        "--bench",
        action="store_true",
        help="Run a fast deterministic proof-bundle scale benchmark and emit JSON receipts.",
    )

    subparsers = parser.add_subparsers(dest="command")

    demo_parser = subparsers.add_parser("demo", help="Generate a deterministic demo packet.")
    demo_parser.add_argument(
        "--format",
        choices=("json", "markdown", "html"),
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
    build_parser.add_argument(
        "--html-out", help="Optional path to write static HTML recruiter dossier."
    )

    verify_parser = subparsers.add_parser(
        "verify", help="Verify the Merkle root, digest, and scorecard of a packet JSON file."
    )
    verify_parser.add_argument("--input", required=True, help="Path to packet JSON file.")

    bundle_parser = subparsers.add_parser(
        "bundle", help="Generate an HMAC-SHA256 signed proof-bundle manifest for a packet."
    )
    bundle_parser.add_argument("--input", required=True, help="Path to packet or evidence JSON file.")
    bundle_parser.add_argument("--signing-key", required=True, help="Signing key for HMAC-SHA256.")
    bundle_parser.add_argument("--signer-id", default="portfolio-proof-cli", help="Signer identifier.")
    bundle_parser.add_argument("--output", help="Optional path to write signed manifest JSON.")
    bundle_parser.add_argument(
        "--html-out", help="Optional path to write static HTML recruiter dossier with manifest provenance."
    )
    bundle_parser.add_argument(
        "--include-html",
        action="store_true",
        help="Include dossier.html as a hashed artifact inside the signed manifest.",
    )

    verify_bundle_parser = subparsers.add_parser(
        "verify-bundle", help="Independently verify a signed proof-bundle manifest JSON file."
    )
    verify_bundle_parser.add_argument("--input", required=True, help="Path to signed manifest JSON file.")
    verify_bundle_parser.add_argument("--signing-key", required=True, help="Signing key for HMAC-SHA256.")
    verify_bundle_parser.add_argument(
        "--expected-packet-digest",
        help="Optional expected packet_digest to bind manifest verification to a specific packet.",
    )

    dossier_parser = subparsers.add_parser(
        "dossier", help="Export a self-contained static HTML recruiter dossier from a packet JSON file."
    )
    dossier_parser.add_argument("--input", required=True, help="Path to packet or evidence JSON file.")
    dossier_parser.add_argument("--output", help="Optional path to write HTML file (defaults to stdout).")

    bench_parser = subparsers.add_parser(
        "bench", help="Run a fast deterministic scale benchmark and print JSON receipts."
    )
    bench_parser.add_argument(
        "--packets",
        type=int,
        default=25,
        help="Number of packets to build, sign, export, and verify (default: 25).",
    )

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.bench or args.command == "bench":
        num_packets = getattr(args, "packets", 25)
        try:
            receipt = run_proof_benchmark(num_packets=num_packets)
        except ValueError as exc:
            print(json.dumps({"error": str(exc)}), file=sys.stderr)
            return 1
        print(json.dumps(receipt, indent=2, sort_keys=True))
        return 0 if (receipt["all_packets_valid"] and receipt["all_manifests_valid"]) else 1

    if args.demo or args.command == "demo":
        packet = build_demo_packet()
        fmt = getattr(args, "format", "json")
        if args.markdown or fmt == "markdown":
            print(packet.to_markdown(), end="")
        elif fmt == "html":
            print(export_recruiter_dossier_html(packet), end="")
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
        if args.html_out:
            Path(args.html_out).write_text(export_recruiter_dossier_html(packet), encoding="utf-8")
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

    if args.command == "bundle":
        input_path = Path(args.input)
        try:
            raw_data = json.loads(input_path.read_text(encoding="utf-8"))
            packet = packet_from_dict(raw_data)
            manifest = generate_proof_bundle_manifest(
                packet,
                signing_key=args.signing_key,
                signer_id=args.signer_id,
                include_html_dossier=args.include_html,
            )
        except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
            print(json.dumps({"error": str(exc)}), file=sys.stderr)
            return 1

        if args.output:
            Path(args.output).write_text(manifest.to_json() + "\n", encoding="utf-8")
        if args.html_out:
            Path(args.html_out).write_text(
                export_recruiter_dossier_html(packet, manifest=manifest),
                encoding="utf-8",
            )
        print(manifest.to_json())
        return 0

    if args.command == "verify-bundle":
        input_path = Path(args.input)
        try:
            manifest_data = json.loads(input_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(json.dumps({"valid": False, "issues": [str(exc)]}))
            return 1

        result = verify_proof_bundle_manifest(
            manifest_data,
            signing_key=args.signing_key,
            expected_packet_digest=args.expected_packet_digest,
        )
        print(json.dumps(result.to_dict(), indent=2, sort_keys=True))
        return 0 if result.valid else 1

    if args.command == "dossier":
        input_path = Path(args.input)
        try:
            raw_data = json.loads(input_path.read_text(encoding="utf-8"))
            packet = packet_from_dict(raw_data)
            rendered = export_recruiter_dossier_html(packet)
        except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
            print(json.dumps({"error": str(exc)}), file=sys.stderr)
            return 1

        if args.output:
            Path(args.output).write_text(rendered, encoding="utf-8")
        else:
            print(rendered, end="")
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
