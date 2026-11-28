"""Command-line interface for context-budgeter."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Sequence

from .core import (
    BudgetConfig,
    BudgetError,
    ContextItem,
    SectionQuota,
    allocate_budget,
)
from .extensions import pack_with_eviction, run_benchmark


def _demo_payload(window_limit: int = 240, reserve_output: int = 64) -> tuple[BudgetConfig, list[ContextItem]]:
    config = BudgetConfig(
        window_limit=window_limit,
        reserve_output=reserve_output,
        framing_overhead=8,
        per_item_overhead=4,
        quotas={
            "system": SectionQuota(min_tokens=20, max_tokens=80),
            "retrieval": SectionQuota(min_tokens=20, max_tokens=90, max_items=3),
            "history": SectionQuota(min_tokens=16, max_tokens=70),
        },
        deduplicate=True,
        history_order="chronological",
    )
    items = [
        ContextItem(
            item_id="sys-core",
            section="system",
            content="You are a concise engineering assistant. Cite verified sources only.",
            priority=10.0,
            required=True,
        ),
        ContextItem(
            item_id="sys-style",
            section="system",
            content="Prefer concrete numbers and explicit edge cases over vague summaries.",
            priority=4.0,
        ),
        ContextItem(
            item_id="doc-latency",
            section="retrieval",
            content="Service p99 latency rose from 42ms to 188ms after connection pool resize.",
            priority=9.0,
            truncatable=True,
            min_tokens=8,
        ),
        ContextItem(
            item_id="doc-latency-dup",
            section="retrieval",
            content="Service p99 latency rose from 42ms to 188ms after connection pool resize.",
            priority=5.0,
        ),
        ContextItem(
            item_id="doc-rollback",
            section="retrieval",
            content=(
                "Rollback runbook: revert pool_size to 64, drain canary pods, verify "
                "error rate stays below 0.1 percent for 10 minutes before resuming rollout."
            ),
            priority=7.5,
            truncatable=True,
            min_tokens=10,
        ),
        ContextItem(
            item_id="doc-archive",
            section="retrieval",
            content="Legacy 2022 migration notes for deprecated batch worker queues.",
            priority=1.5,
        ),
        ContextItem(
            item_id="turn-1",
            section="history",
            content="User: Why did alerts fire after the Tuesday deploy?",
            priority=2.0,
            recency=1.0,
        ),
        ContextItem(
            item_id="turn-2",
            section="history",
            content="Assistant: Checking latency metrics and pool configuration changes.",
            priority=2.5,
            recency=2.0,
        ),
        ContextItem(
            item_id="turn-3",
            section="history",
            content="User: Give me the exact rollback steps right now.",
            priority=6.0,
            recency=3.0,
            required=True,
        ),
    ]
    return config, items


def _load_json_payload(path: Path) -> tuple[BudgetConfig, list[ContextItem]]:
    raw: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    cfg_raw = raw.get("config")
    items_raw = raw.get("items")
    if not isinstance(cfg_raw, dict) or not isinstance(items_raw, list):
        raise BudgetError("input JSON must contain object 'config' and list 'items'")

    quotas: dict[str, SectionQuota] = {}
    for sec, q_raw in cfg_raw.get("quotas", {}).items():
        quotas[sec] = SectionQuota(
            min_tokens=int(q_raw.get("min_tokens", 0)),
            max_tokens=q_raw.get("max_tokens"),
            max_items=q_raw.get("max_items"),
        )

    config = BudgetConfig(
        window_limit=int(cfg_raw["window_limit"]),
        reserve_output=int(cfg_raw.get("reserve_output", 256)),
        framing_overhead=int(cfg_raw.get("framing_overhead", 0)),
        per_item_overhead=int(cfg_raw.get("per_item_overhead", 4)),
        quotas=quotas,
        deduplicate=bool(cfg_raw.get("deduplicate", True)),
        history_order=cfg_raw.get("history_order", "chronological"),
        strict_required=bool(cfg_raw.get("strict_required", True)),
    )

    items = [
        ContextItem(
            item_id=str(entry["item_id"]),
            section=entry["section"],
            content=str(entry["content"]),
            tokens=entry.get("tokens"),
            priority=float(entry.get("priority", 1.0)),
            required=bool(entry.get("required", False)),
            recency=float(entry.get("recency", 0.0)),
            truncatable=bool(entry.get("truncatable", False)),
            min_tokens=int(entry.get("min_tokens", 0)),
            dedup_key=entry.get("dedup_key"),
            metadata=dict(entry.get("metadata", {})),
        )
        for entry in items_raw
    ]
    return config, items


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="context-budgeter",
        description="Pack system rules, retrieved chunks, and history under strict token limits.",
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--demo",
        action="store_true",
        help="Run a built-in incident-response packing scenario.",
    )
    source.add_argument(
        "--input",
        type=Path,
        help="Path to a JSON file with 'config' and 'items'.",
    )
    source.add_argument(
        "--bench",
        action="store_true",
        help="Run a deterministic priority-queue eviction & prefix-cache benchmark and emit JSON receipts.",
    )
    parser.add_argument(
        "--pq",
        action="store_true",
        help="Use priority-queue eviction with prefix-cache preservation and overflow telemetry.",
    )
    parser.add_argument(
        "--window",
        type=int,
        default=None,
        help="Override window_limit in tokens.",
    )
    parser.add_argument(
        "--reserve-output",
        type=int,
        default=None,
        help="Override reserve_output in tokens.",
    )
    parser.add_argument(
        "--format",
        choices=("json", "prompt"),
        default="json",
        help="Output structured JSON report (default) or rendered prompt text.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.bench:
            receipt = run_benchmark(
                window_limit=args.window if args.window is not None else 1600,
            )
            print(json.dumps(receipt, indent=2))
            return 0

        if args.demo:
            config, items = _demo_payload()
        else:
            config, items = _load_json_payload(args.input)

        if args.window is not None or args.reserve_output is not None:
            config = BudgetConfig(
                window_limit=args.window if args.window is not None else config.window_limit,
                reserve_output=(
                    args.reserve_output if args.reserve_output is not None else config.reserve_output
                ),
                framing_overhead=config.framing_overhead,
                per_item_overhead=config.per_item_overhead,
                quotas=config.quotas,
                deduplicate=config.deduplicate,
                history_order=config.history_order,
                strict_required=config.strict_required,
            )

        if args.pq:
            plan = pack_with_eviction(items, config)
            if args.format == "prompt":
                print(plan.report.render_prompt())
            else:
                print(json.dumps(plan.to_dict(), indent=2))
            return 0

        report = allocate_budget(items, config)
    except (BudgetError, OSError, KeyError, ValueError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2

    if args.format == "prompt":
        print(report.render_prompt())
    else:
        print(json.dumps(report.to_dict(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
