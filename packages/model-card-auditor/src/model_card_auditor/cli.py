"""Command-line interface for model-card-auditor."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Sequence

from .core import audit_model_card, audit_registry, sample_model_cards
from .extensions import (
    build_signed_attestation,
    evaluate_regulatory_controls,
    generate_staleness_digest,
    run_benchmark,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="model-card-auditor",
        description=(
            "Validate AI model card registrations, intended-use bounds, "
            "owner signoffs, review expiry dates, and regulatory controls."
        ),
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run a deterministic demonstration audit on built-in sample model cards.",
    )
    parser.add_argument(
        "--bench",
        action="store_true",
        help="Run a fast deterministic scale/stress benchmark and print JSON receipts.",
    )
    parser.add_argument(
        "--bench-cards",
        type=int,
        default=100,
        help="Number of synthetic model cards to process in --bench mode (default: 100).",
    )
    parser.add_argument(
        "--input",
        type=Path,
        help="Path to a JSON file containing a single model card object or a list of model cards.",
    )
    parser.add_argument(
        "--reference-date",
        default=None,
        help="Reference date in YYYY-MM-DD format for expiry evaluation (default: today, or 2026-06-01 in --demo/--bench).",
    )
    parser.add_argument(
        "--controls",
        action="store_true",
        help="Include EU AI Act and NIST AI RMF control-mapping results in the output.",
    )
    parser.add_argument(
        "--alerts",
        action="store_true",
        help="Include automated staleness and expiry alerts in the output.",
    )
    parser.add_argument(
        "--attest-key",
        default=None,
        help="HMAC signing key used to emit signed JSON-LD compliance attestation(s).",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit with code 1 if any audited model card fails validation.",
    )
    return parser


def _emit_cards_output(
    cards: list[dict],
    *,
    is_single: bool,
    args: argparse.Namespace,
    ref_date: str | None,
) -> int:
    if not (args.controls or args.alerts or args.attest_key):
        if is_single:
            report = audit_model_card(cards[0], reference_date=ref_date)
            print(report.to_json())
            return 1 if (args.strict and not report.passed) else 0
        summary = audit_registry(cards, reference_date=ref_date)
        print(summary.to_json())
        return 1 if (args.strict and summary.failed_cards > 0) else 0

    if is_single:
        report = audit_model_card(cards[0], reference_date=ref_date)
        output: dict = report.to_dict()
        if args.controls:
            output["regulatory_controls"] = evaluate_regulatory_controls(
                cards[0], audit_report=report, reference_date=ref_date
            ).to_dict()
        if args.alerts:
            output["staleness_digest"] = generate_staleness_digest(
                cards, reference_date=ref_date
            ).to_dict()
        if args.attest_key:
            output["attestation"] = build_signed_attestation(
                cards[0], signing_key=args.attest_key, reference_date=ref_date
            )
        print(json.dumps(output, indent=2))
        return 1 if (args.strict and not report.passed) else 0

    summary = audit_registry(cards, reference_date=ref_date)
    output = summary.to_dict()
    if args.controls:
        output["regulatory_controls"] = [
            evaluate_regulatory_controls(
                card, audit_report=rep, reference_date=ref_date
            ).to_dict()
            for card, rep in zip(cards, summary.reports)
        ]
    if args.alerts:
        output["staleness_digest"] = generate_staleness_digest(
            cards, reference_date=ref_date
        ).to_dict()
    if args.attest_key:
        output["attestations"] = [
            build_signed_attestation(
                card, signing_key=args.attest_key, reference_date=ref_date
            )
            for card in cards
        ]
    print(json.dumps(output, indent=2))
    return 1 if (args.strict and summary.failed_cards > 0) else 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.bench:
        ref_date = args.reference_date or "2026-06-01"
        try:
            receipts = run_benchmark(
                card_count=args.bench_cards, reference_date=ref_date
            )
        except ValueError as exc:
            print(json.dumps({"error": str(exc)}), file=sys.stderr)
            return 2
        print(json.dumps(receipts, indent=2))
        return 0

    if not args.demo and args.input is None:
        parser.error("Provide --demo, --bench, or --input <path-to-json>.")

    if args.demo:
        ref_date = args.reference_date or "2026-06-01"
        return _emit_cards_output(
            sample_model_cards(), is_single=False, args=args, ref_date=ref_date
        )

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
            return _emit_cards_output(
                payload, is_single=False, args=args, ref_date=args.reference_date
            )
        if isinstance(payload, dict):
            return _emit_cards_output(
                [payload], is_single=True, args=args, ref_date=args.reference_date
            )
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
