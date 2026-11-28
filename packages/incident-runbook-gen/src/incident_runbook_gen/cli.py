"""Command-line interface for incident-runbook-gen."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from .core import (
    FailureMode,
    IncidentSignal,
    generate_incident_packet,
    incident_from_dict,
)


def _demo_signal() -> IncidentSignal:
    return IncidentSignal(
        incident_id="INC-2026-0419",
        title="Support copilot leaking customer email addresses in RAG summaries",
        model_id="support-copilot-v4.2",
        environment="production",
        failure_mode=FailureMode.PII_LEAK,
        affected_user_pct=12.5,
        error_rate_pct=4.0,
        p99_latency_ms=1450.0,
        data_exposure=True,
        regulatory_scope=("GDPR", "SOC2"),
        safety_policy_breach=True,
        previous_stable_model_id="support-copilot-v4.1",
        detected_at="2026-04-19T14:22:00Z",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="incident-runbook-gen",
        description="Classify AI incidents and generate structured rollback and escalation packets.",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run with a built-in production PII leak scenario and emit the response packet.",
    )
    parser.add_argument(
        "--input",
        type=Path,
        help="Path to a JSON file containing an IncidentSignal payload.",
    )
    parser.add_argument(
        "--format",
        choices=("json", "markdown"),
        default="json",
        help="Output format (default: json).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.demo and args.input:
        parser.error("Specify either --demo or --input, not both.")
    if not args.demo and not args.input:
        parser.error("Specify --demo or --input <path-to-incident.json>.")

    try:
        if args.demo:
            signal = _demo_signal()
        else:
            raw = json.loads(args.input.read_text(encoding="utf-8"))
            signal = incident_from_dict(raw)
        packet = generate_incident_packet(signal)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1

    if args.format == "markdown":
        print(packet.to_markdown())
    else:
        print(packet.to_json())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
