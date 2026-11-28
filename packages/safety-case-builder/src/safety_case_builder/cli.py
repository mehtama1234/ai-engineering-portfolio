"""Command-line interface for safety-case-builder."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .core import SafetyCase, build_demo_safety_case, validate_safety_case
from .extensions import (
    ISO14971RiskMatrix,
    detect_orphan_claims,
    export_mermaid_gsn,
    run_benchmark,
)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="safety-case-builder",
        description=(
            "Goal-Structuring-Notation (GSN) safety-case validator linking "
            "hazards, mitigations, and verification evidence."
        ),
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Validate the built-in autonomous emergency braking demo safety case.",
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=None,
        help="Path to a JSON safety-case definition to validate.",
    )
    parser.add_argument(
        "--export-demo",
        type=Path,
        default=None,
        help="Write the built-in demo safety case JSON to the specified path.",
    )
    parser.add_argument(
        "--reference-date",
        type=str,
        default=None,
        help="ISO date (YYYY-MM-DD) used to evaluate evidence expiration.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit with code 1 if validation finds any ERROR issues.",
    )
    parser.add_argument(
        "--mermaid",
        action="store_true",
        help="Export the GSN argument tree as a Mermaid flowchart instead of JSON validation output.",
    )
    parser.add_argument(
        "--risk-matrix",
        action="store_true",
        help="Evaluate hazards against the ISO 14971 severity/probability risk matrix.",
    )
    parser.add_argument(
        "--orphan-claims",
        action="store_true",
        help="Report GSN goals lacking complete verified evidence.",
    )
    parser.add_argument(
        "--bench",
        action="store_true",
        help="Run a fast deterministic scale benchmark and print JSON receipts.",
    )
    parser.add_argument(
        "--bench-hazards",
        type=int,
        default=120,
        help="Number of hazards to synthesize when running --bench (default: 120).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.bench:
        receipt = run_benchmark(num_hazards=args.bench_hazards)
        print(json.dumps(receipt, indent=2))
        return 0

    if args.export_demo is not None:
        demo_case = build_demo_safety_case()
        args.export_demo.write_text(
            json.dumps(demo_case.to_dict(), indent=2) + "\n",
            encoding="utf-8",
        )
        print(
            json.dumps(
                {
                    "exported": str(args.export_demo),
                    "case_id": demo_case.case_id,
                },
                indent=2,
            )
        )
        return 0

    if args.input is not None:
        raw = json.loads(args.input.read_text(encoding="utf-8"))
        case = SafetyCase.from_dict(raw)
    elif args.demo:
        case = build_demo_safety_case()
    else:
        # Default to demo mode when invoked with no arguments
        case = build_demo_safety_case()

    if args.mermaid:
        sys.stdout.write(
            export_mermaid_gsn(
                case,
                include_status_classes=True,
                include_hazards=True,
                reference_date=args.reference_date,
            )
        )
        return 0

    if args.risk_matrix:
        risk_report = ISO14971RiskMatrix().evaluate_case(
            case, reference_date=args.reference_date
        )
        print(json.dumps(risk_report.to_dict(), indent=2))
        if args.strict and not risk_report.overall_acceptable:
            return 1
        return 0

    if args.orphan_claims:
        orphan_report = detect_orphan_claims(case, reference_date=args.reference_date)
        print(json.dumps(orphan_report.to_dict(), indent=2))
        if args.strict and orphan_report.orphan_claim_count > 0:
            return 1
        return 0

    report = validate_safety_case(case, reference_date=args.reference_date)
    print(json.dumps(report.to_dict(), indent=2))

    if args.strict and not report.valid:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
