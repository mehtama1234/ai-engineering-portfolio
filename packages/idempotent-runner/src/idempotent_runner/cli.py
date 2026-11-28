"""Command-line interface for idempotent-runner."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any, Sequence

from .core import (
    IdempotencyConflictError,
    IdempotentRunner,
    RetryPolicy,
    TransientToolError,
    VirtualClock,
    compute_idempotency_key,
)
from .extensions import run_benchmark


def run_demo() -> dict[str, Any]:
    """Run a deterministic end-to-end demonstration of retries, deduplication, and replay logs."""
    clock = VirtualClock(initial_ms=1000, step_ms=5)
    policy = RetryPolicy(
        max_attempts=4,
        base_delay_ms=100,
        max_delay_ms=1000,
        backoff_factor=2.0,
        jitter_ratio=0.1,
    )
    runner = IdempotentRunner(policy=policy, clock=clock, namespace="demo")

    call_counts: dict[str, int] = {"charge_invoice": 0}

    def flaky_charge(payload: dict[str, Any]) -> dict[str, Any]:
        call_counts["charge_invoice"] += 1
        if call_counts["charge_invoice"] <= 2:
            raise TransientToolError(f"gateway timeout on attempt {call_counts['charge_invoice']}")
        return {
            "receipt_id": f"rcpt_{payload['invoice_id']}",
            "charged_cents": payload["amount_cents"],
            "currency": payload["currency"],
        }

    payload = {"invoice_id": "inv_2026_001", "amount_cents": 4900, "currency": "USD"}

    first = runner.execute("charge_invoice", flaky_charge, payload)
    replayed = runner.execute("charge_invoice", flaky_charge, payload)

    conflict_caught = False
    try:
        runner.execute(
            "charge_invoice",
            flaky_charge,
            {"invoice_id": "inv_2026_001", "amount_cents": 9900, "currency": "USD"},
            idempotency_key=first.idempotency_key,
        )
    except IdempotencyConflictError:
        conflict_caught = True

    return {
        "first_execution": first.to_dict(),
        "replayed_execution": replayed.to_dict(),
        "underlying_tool_invocations": call_counts["charge_invoice"],
        "conflict_detected": conflict_caught,
        "replay_digest": runner.replay_log.compute_digest(),
        "replay_events": runner.replay_log.to_list(),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="idempotent-runner",
        description="Retry-safe tool executor with idempotency keys, exponential backoff, and deterministic replay logs.",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run a deterministic demonstration showing transient retries, cache replay, and conflict detection.",
    )
    parser.add_argument(
        "--bench",
        action="store_true",
        help="Run a deterministic SQLite WAL, circuit breaker, and DLQ benchmark and emit JSON receipts.",
    )
    parser.add_argument(
        "--bench-ops",
        type=int,
        default=200,
        help="Number of operations to execute when --bench is passed (default: 200).",
    )
    subparsers = parser.add_subparsers(dest="command")

    key_parser = subparsers.add_parser(
        "key",
        help="Compute a deterministic idempotency key for a tool name and JSON payload.",
    )
    key_parser.add_argument("--tool", required=True, help="Tool name")
    key_parser.add_argument("--payload", required=True, help="JSON-encoded payload")
    key_parser.add_argument("--namespace", default="default", help="Key namespace")

    backoff_parser = subparsers.add_parser(
        "backoff",
        help="Preview deterministic exponential backoff delays for a retry policy.",
    )
    backoff_parser.add_argument("--attempts", type=int, default=4, help="Number of failed attempts to preview")
    backoff_parser.add_argument("--base-ms", type=int, default=100, help="Base delay in milliseconds")
    backoff_parser.add_argument("--max-ms", type=int, default=5000, help="Maximum delay in milliseconds")
    backoff_parser.add_argument("--factor", type=float, default=2.0, help="Exponential backoff multiplier")
    backoff_parser.add_argument("--jitter", type=float, default=0.0, help="Deterministic jitter ratio in [0.0, 1.0]")
    backoff_parser.add_argument("--seed", default="demo", help="Seed key for deterministic jitter")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.bench:
        output = run_benchmark(operations=args.bench_ops)
        print(json.dumps(output, indent=2, sort_keys=True))
        return 0

    if args.demo or args.command is None:
        output = run_demo()
        print(json.dumps(output, indent=2, sort_keys=True))
        return 0

    if args.command == "key":
        try:
            parsed_payload = json.loads(args.payload)
        except json.JSONDecodeError as exc:
            print(json.dumps({"error": f"Invalid JSON payload: {exc}"}), file=sys.stderr)
            return 2
        key = compute_idempotency_key(args.tool, parsed_payload, namespace=args.namespace)
        print(
            json.dumps(
                {
                    "tool": args.tool,
                    "namespace": args.namespace,
                    "idempotency_key": key,
                },
                indent=2,
                sort_keys=True,
            )
        )
        return 0

    if args.command == "backoff":
        policy = RetryPolicy(
            max_attempts=max(1, args.attempts + 1),
            base_delay_ms=args.base_ms,
            max_delay_ms=args.max_ms,
            backoff_factor=args.factor,
            jitter_ratio=args.jitter,
        )
        schedule = [
            {
                "attempt": i,
                "delay_ms": policy.compute_delay_ms(i, seed_key=args.seed),
            }
            for i in range(1, max(1, args.attempts) + 1)
        ]
        print(
            json.dumps(
                {
                    "policy": policy.to_dict(),
                    "seed": args.seed,
                    "schedule": schedule,
                },
                indent=2,
                sort_keys=True,
            )
        )
        return 0

    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
