"""Command-line interface for pii-redaction-gate."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Sequence

from .core import GatePolicy, PiiRedactionGate, PiiType, PseudonymVault
from .extensions import run_benchmark

_DEMO_TEXT = (
    "Contact Alice at alice.chen@example.org or +1 (415) 555-0192. "
    "Tax ID 123-45-6789, card 4532-0151-1283-0366, "
    "and deploy key AKIAIOSFODNN7EXAMPLE (backup email: alice.chen@example.org)."
)


def _parse_types(raw: str | None) -> tuple[PiiType, ...]:
    if not raw:
        return ()
    parsed: list[PiiType] = []
    for part in raw.split(","):
        cleaned = part.strip().upper()
        if not cleaned:
            continue
        try:
            parsed.append(PiiType(cleaned))
        except ValueError as exc:
            valid = ", ".join(t.value for t in PiiType)
            raise argparse.ArgumentTypeError(
                f"unknown PII type {cleaned!r}; valid values: {valid}"
            ) from exc
    return tuple(parsed)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pii-redaction-gate",
        description="Deterministic PII detector and reversible pseudonymizer.",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run a built-in end-to-end redaction and restoration demo.",
    )
    parser.add_argument(
        "--bench",
        action="store_true",
        help="Run a fast deterministic stress benchmark and print JSON receipts.",
    )
    parser.add_argument(
        "--bench-iterations",
        type=int,
        default=100,
        help="Number of synthetic documents for --bench (default: 100).",
    )
    parser.add_argument(
        "--bench-seed",
        type=int,
        default=42,
        help="Deterministic PRNG seed for --bench (default: 42).",
    )

    subparsers = parser.add_subparsers(dest="command")

    redact_parser = subparsers.add_parser(
        "redact",
        help="Detect and redact or pseudonymize PII in input text.",
    )
    redact_parser.add_argument("--text", required=True, help="Input text to process.")
    redact_parser.add_argument(
        "--salt",
        default="pii-redaction-gate-default-salt",
        help="Secret salt for deterministic HMAC pseudonymization.",
    )
    redact_parser.add_argument(
        "--mode",
        choices=("pseudonymize", "mask"),
        default="pseudonymize",
        help="Replacement mode.",
    )
    redact_parser.add_argument(
        "--block-types",
        default="",
        help="Comma-separated PII types that trigger a BLOCKED gate decision.",
    )
    redact_parser.add_argument(
        "--include-vault",
        action="store_true",
        help="Include reversible vault entries in the JSON output.",
    )

    scan_parser = subparsers.add_parser(
        "scan",
        help="Scan text and report detected PII spans without returning raw values.",
    )
    scan_parser.add_argument("--text", required=True, help="Input text to scan.")
    scan_parser.add_argument(
        "--salt",
        default="pii-redaction-gate-default-salt",
        help="Secret salt for deterministic token computation.",
    )

    restore_parser = subparsers.add_parser(
        "restore",
        help="Restore pseudonymized text using a serialized JSON vault.",
    )
    restore_parser.add_argument("--text", required=True, help="Redacted text.")
    restore_parser.add_argument(
        "--vault-json",
        required=True,
        help="JSON string representing the vault dict or token->value map.",
    )
    restore_parser.add_argument(
        "--strict",
        action="store_true",
        help="Fail if any pseudonym token is missing from the vault.",
    )

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint returning an exit code."""
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.bench:
        try:
            receipt = run_benchmark(
                iterations=args.bench_iterations,
                seed=args.bench_seed,
            )
        except ValueError as exc:
            print(json.dumps({"error": str(exc)}), file=sys.stderr)
            return 2
        print(json.dumps(receipt, indent=2, sort_keys=True))
        return 0

    if args.demo or args.command is None:
        gate = PiiRedactionGate(GatePolicy(secret_salt="demo-salt-2026"))
        report, vault = gate.redact(_DEMO_TEXT)
        restored = gate.restore(report.redacted_text, vault, strict=True)
        output = {
            "mode": "demo",
            "report": report.to_dict(),
            "vault_size": len(vault.token_to_value),
            "round_trip_exact_match": restored == _DEMO_TEXT,
        }
        print(json.dumps(output, indent=2, sort_keys=True))
        return 0

    if args.command == "redact":
        try:
            block_types = _parse_types(args.block_types)
            policy = GatePolicy(
                secret_salt=args.salt,
                mode=args.mode,
                block_on_types=block_types,
            )
        except (ValueError, argparse.ArgumentTypeError) as exc:
            print(json.dumps({"error": str(exc)}), file=sys.stderr)
            return 2

        gate = PiiRedactionGate(policy)
        report, vault = gate.redact(args.text)
        payload = report.to_dict()
        if args.include_vault:
            payload["vault"] = vault.to_dict()
        print(json.dumps(payload, indent=2, sort_keys=True))
        return 0

    if args.command == "scan":
        try:
            gate = PiiRedactionGate(GatePolicy(secret_salt=args.salt))
        except ValueError as exc:
            print(json.dumps({"error": str(exc)}), file=sys.stderr)
            return 2

        matches = gate.detect(args.text)
        payload = {
            "match_count": len(matches),
            "matches": [m.to_dict(include_raw=False) for m in matches],
        }
        print(json.dumps(payload, indent=2, sort_keys=True))
        return 0

    if args.command == "restore":
        try:
            vault_data = json.loads(args.vault_json)
            if not isinstance(vault_data, dict):
                raise ValueError("vault-json must decode to a JSON object")
            vault = PseudonymVault.from_dict(vault_data)
            gate = PiiRedactionGate()
            restored = gate.restore(args.text, vault, strict=args.strict)
        except (ValueError, KeyError, json.JSONDecodeError) as exc:
            print(json.dumps({"error": str(exc)}), file=sys.stderr)
            return 2

        print(json.dumps({"restored_text": restored}, indent=2, sort_keys=True))
        return 0

    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
