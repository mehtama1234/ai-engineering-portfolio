#!/usr/bin/env python3
"""Head-to-Head Model & Defense Arena CLI Runner.

Evaluates the 4 defense/cost profiles plus verified signed receipts under
experiments/runs/*.json, computes the Pareto frontier and head-to-head diffs,
and emits a canonical SHA-256 signed experiments/results/arena_report.json.

Zero external dependencies (Python 3.10+ stdlib only).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
for p in (str(REPO_ROOT), str(SRC_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from ai_jobs.arena import (
    DEFAULT_REPORT_PATH,
    DEFAULT_RUNS_DIR,
    run_arena,
    verify_arena_report,
)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Head-to-Head Model & Defense Arena Runner.")
    ap.add_argument(
        "--runs-dir",
        default=str(DEFAULT_RUNS_DIR),
        help="Directory containing signed experiments/runs/*.json receipts.",
    )
    ap.add_argument(
        "--out",
        default=str(DEFAULT_REPORT_PATH),
        help="Output path for the SHA-256 signed arena_report.json.",
    )
    ap.add_argument(
        "--verify-receipt",
        default="",
        help="Verify an existing signed arena_report.json file and exit 0/1.",
    )
    ap.add_argument(
        "--json",
        action="store_true",
        dest="emit_json",
        help="Print the full arena report JSON to stdout.",
    )
    args = ap.parse_args(argv)

    if args.verify_receipt:
        path = Path(args.verify_receipt)
        if not path.exists():
            print(f"Arena Receipt Verify FAIL: file not found: {path}", file=sys.stderr)
            return 1
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"Arena Receipt Verify FAIL: invalid JSON ({exc})", file=sys.stderr)
            return 1
        ok = verify_arena_report(data)
        sha = str(data.get("receipt_sha256", ""))[:16] if isinstance(data, dict) else ""
        print(f"Arena Receipt Verify {'PASS' if ok else 'FAIL'}: {path.name} sha256={sha}")
        return 0 if ok else 1

    runs_dir = Path(args.runs_dir)
    out_path = Path(args.out)
    report = run_arena(runs_dir=runs_dir, out_path=out_path)
    ok = verify_arena_report(report)

    if args.emit_json:
        print(json.dumps(report, indent=2))
        return 0 if ok else 1

    summary = report["summary"]
    frontier_str = ", ".join(report["pareto_frontier_ids"])
    print(
        f"Arena {'PASS' if ok else 'FAIL'}: "
        f"{summary['entries_total']} entries "
        f"({summary['defense_profiles']} profiles + {summary['ingested_receipts']} receipts) | "
        f"Pareto frontier=[{frontier_str}] | "
        f"receipt={report['receipt_sha256'][:16]}"
    )
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
